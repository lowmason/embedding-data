'''Reaggregate authenticated national ACS and CPS staffing on the shared sector/major frame.'''

import json
import math
from collections import defaultdict
from contextlib import closing
from dataclasses import asdict, dataclass
from decimal import Decimal, InvalidOperation, localcontext
from itertools import groupby, islice
from operator import itemgetter
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from embedding_data import acs_target_contract as r5
from embedding_data import cps_flow_units as cps_units
from embedding_data import worker_profile_estimation as fragments
from embedding_data.acs_target_estimation import replicate_se
from embedding_data.acs_target_units import observed_unit
from embedding_data.classification_tables import NAICS_LEVELS, SOC_LEVELS
from embedding_data.cps_flow_estimation import bootstrap_se
from embedding_data.cps_worker_profiles import PAIR_SCHEMA
from embedding_data.worker_profile_inputs import APPROVED_RUNS, SelectedInputs

POLICIES = ('sensitivity', 'strict')
PAIR = ['unit_a_type', 'unit_a', 'unit_b_type', 'unit_b']
MEASURES = ('annual_average_total', 'forward_share')
DESIGNS = {'acs': (80, 2, 'annual-core-2023-2024', MEASURES[0]),
           'cps': (200, 20, 'monthly-2025-01-through-2026-09', 'monthly_average_total')}
AXES = {'industry': ('naics', 2022, tuple(NAICS_LEVELS.values()), 'naics_sector'),
        'occupation': ('soc', 2018, SOC_LEVELS, 'soc_major')}
S, U, F = pl.String, pl.UInt64, pl.Float64
MAPPING_SCHEMA = {
    **dict.fromkeys(('source', 'unit_type', 'unit', 'native_code', 'vintage', 'native_status'), S),
    'candidates': pl.List(S), 'candidate_paths': pl.List(pl.List(S)),
    'reference_ids': pl.List(S), 'reference_locators': pl.List(S),
    'disposition': S, 'frame_unit_type': S, 'frame_unit': S,
}
SIDE = {'present': pl.Boolean, 'n_unweighted': U, 'denominator_n_unweighted': U,
        'cell_weight_sum_exact': S, 'denominator_weight_sum_exact': S, 'total': F,
        'denominator': F, 'share': F, 'total_se': F, 'share_se': F}
COMPARISON_SCHEMA = {'policy': S, **dict.fromkeys(PAIR, S), **{
    f'{source}_{name}': kind for source in DESIGNS for name, kind in SIDE.items()}, 'delta_pp': F}
COMPARABILITY = {
    'period': 'ACS pools 2023 and 2024. CPS averages 20 months from January 2025 through '
              'September 2026. October 2025 is absent.',
    'age': 'CPS requires age 16 or older. ACS uses the Stage 9 current civilian employment '
           'universe without a separate age cutoff.',
    'coverage': 'ACS samples housing units and group quarters. Monthly basic CPS covers the '
                'civilian noninstitutional population. Staffing uses eligible workers across '
                'rotations with the final person weight.',
    'native_codes': 'ACS uses observed industry and occupation lookup categories. CPS uses '
                    'Census 2022 industry and 2018 occupation categories. Each entire candidate '
                    'set must have one NAICS 2022 sector or SOC 2018 major group.',
    'evidence_rules': 'Each survey applies its own current employment and code flags in strict. '
                      'Sensitivity retains the same substantive universe and allows flagged '
                      'evidence. CPS native military specials are excluded on the shared frame.',
}


def _require(condition, reason):
    if not condition:
        raise ValueError(reason)


def _money(text):
    try:
        value = Decimal(text)
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError('invalid native exact weight') from None
    _require(isinstance(text, str) and value.is_finite()
             and -38 <= value.as_tuple().exponent <= 0 and value.adjusted() < 58,
             'invalid native exact weight')
    return value


def _index(rows, keys):
    result = {}
    for row in rows:
        key = itemgetter(*keys)(row)
        _require(key not in result, 'duplicate selected registry key')
        result[key] = row
    return result


class Registry:
    '''Cache typed projections of observed units and preserve their source evidence.'''

    def __init__(self, members):
        nodes = pl.concat([pl.read_parquet(members[s + '_nodes']) for s in ('naics', 'soc')])
        self.nodes = _index(nodes.iter_rows(named=True), ['node_id'])
        paths = pl.read_parquet(members['code_paths'])
        indexed = _index(paths.iter_rows(named=True), ['node_id'])
        self.paths = {k: v['path'] for k, v in indexed.items()}
        acs = pl.scan_parquet(members['target_units']).filter(kind='observed_code').collect()
        cps = pl.read_parquet(members['cps_category_units'])
        self.native = {'acs': _index(acs.iter_rows(named=True), ['unit_type', 'unit']),
                       'cps': _index(cps.iter_rows(named=True), ['unit_type', 'unit'])}
        self.mapping = {}
        self.units = {}

    def _path(self, system, version, levels, code, leaf):
        path = self.paths.get(leaf)
        _require(path and len(path) == len(levels) and path[-1] == leaf,
                 'missing or incomplete selected path')
        for depth, (node_id, level) in enumerate(zip(path, levels, strict=True)):
            n = self.nodes.get(node_id)
            _require(n and (n['system'], n['vintage'], n['level']) == (system, version, level)
                     and node_id == f'{system}:{version}:{level}:{n["code"]}'
                     and self.paths.get(node_id) == path[:depth + 1], 'invalid selected path')
        _require(self.nodes[leaf]['code'] == code, 'misaligned selected candidate leaf')
        return path

    def project(self, source, axis, key):
        _require(key[0] == f'{source}_{axis}_category', 'wrong native staffing axis')
        cache_key = source, *key
        if cache_key in self.mapping:
            return self.mapping[cache_key]
        system, version, levels, group_type = AXES[axis]
        row = self.native[source].get(key)
        _require(row is not None, 'missing typed native staffing unit')
        if source == 'acs':
            code = row['code_source_token']
            vintage = row['code_source_scheme']
            status = row['code_mapping_status']
            codes = row['code_canonical_finest_candidates']
            claims = row['code_canonical_candidate_paths']
            references, locators = row['code_reference_ids'], row['code_reference_locators']
            _require(key == observed_unit(system, row['code_code_lookup_id'])
                     and row['code_system'] == system and row['code_canonical_vintage'] == version
                     and vintage == f'{system}{version}' and row['code_native_vintage'] == version,
                     'unexpected selected ACS native identity')
            _require(claims is not None and all(claims), 'invalid claimed ACS path')
            ids = [path[-1] for path in claims]
            documented = (system == 'soc' and code == '559830'
                          and row['code_paired_census_code'] == '9830')
            _require(documented == (status == 'documented_special'),
                     'contradictory ACS special classification')
            native = row['code_native_finest_candidates']
            if documented:
                scalar_fields = ('code_native_node_id', 'code_canonical_common_node_id',
                                 'code_canonical_scalar_node_id', 'code_canonical_scalar_code')
                _require(row['code_special_reason'] and native == [] and codes == []
                         and claims == [] and all(row[k] is None for k in scalar_fields),
                         'contradictory ACS special evidence')
            elif status == 'mapped':
                _require(native and all(native), 'mapped ACS unit lacks native candidates')
                # Both sides of these selected core mappings use the same vintage.
                if codes:
                    _require(set(native) == set(codes),
                             'native ACS candidates differ from same-vintage canonical claims')
            self.units[key] = {name: row.get(name) for name in fragments.UNIT_SCHEMA} | {
                'label': code}
        else:
            code, vintage, status = row['code'], row['vintage'], row['status']
            kind = cps_units.UNIT_TYPES[axis]
            _require(key == (kind, f'feature:{kind}:{code}')
                     and vintage == cps_units.VINTAGES[axis],
                     'unexpected selected CPS native identity')
            _require((code == cps_units.SPECIALS[axis]) == (status == 'special_military'),
                     'contradictory military classification')
            codes, ids, claims = row['candidates'], row['candidate_node_ids'], None
            references = [row['reference_id']]
            locators = [v for v in (row['list_locator'], row['pums_locator']) if v]
            documented = (status == f'no_{system}_equivalent'
                          or (status == 'special_military' and code == cps_units.SPECIALS[axis]
                              and row['evidence_monthly'] == 'settled'))
        _require(references and all(references) and locators and all(locators),
                 'missing native mapping references')
        _require(codes is not None and ids is not None and len(codes) == len(ids)
                 and codes == sorted(set(codes)), 'misaligned native candidate claims')
        _require((bool(codes) and status == 'mapped') or (codes == [] and documented),
                 'undocumented native mapping status')
        paths = [self._path(system, version, levels, c, leaf)
                 for c, leaf in zip(codes, ids, strict=True)]
        _require(claims is None or claims == paths, 'claimed path differs from selected path')
        groups = {p[0] for p in paths}
        group = next(iter(groups)) if len(groups) == 1 else None
        disposition = 'assigned' if group else ('cross_group' if groups else status)
        if group:
            self.units[group_type, group] = {'unit_type': group_type, 'unit': group,
                'kind': 'selected_node', 'label': self.nodes[group]['title']}
        data = dict(source=source, unit_type=key[0], unit=key[1], native_code=code,
            vintage=vintage, native_status=status, candidates=codes, candidate_paths=paths,
            reference_ids=references,
            reference_locators=locators, disposition=disposition,
            frame_unit_type=group_type if group else None, frame_unit=group)
        self.mapping[cache_key] = data
        return data


def _products(report):
    result = {}
    for policy in POLICIES:
        product, = [p for p in r5.PRODUCTS if p.view == 'observed'
                    and p.family == 'staffing_pattern' and p.base_universe == 'civilian_employed'
                    and p.evidence_policy == policy]
        expected = {**asdict(product), 'years': list(product.years)}
        matches = [e for e in report['products'] if all(e['product'].get(k) == expected[k]
                   for k in ('family', 'dimension', 'view', 'base_universe', 'evidence_policy',
                             'years', 'sample_set', 'pool_divisor'))]
        _require(len(matches) == 1 and matches[0]['product'] == expected,
                 'missing or ambiguous observed ACS staffing report product')
        result[policy] = matches[0]
    return result


def _rows(frame):
    for batch in frame.collect_batches(chunk_size=fragments.IO_ROWS, engine='streaming',
                                      maintain_order=True, lazy=True):
        yield from batch.iter_rows(named=True)


def _groups(rows, keys, limit):
    previous = None
    for key, group in groupby(rows, itemgetter(*keys)):
        _require(all(isinstance(v, str) for v in key) and (previous is None or previous < key),
                 'duplicate or out-of-order native staffing cell')
        batch = list(islice(group, limit + 1))
        _require(len(batch) <= limit, 'duplicate native staffing observation')
        yield key, batch
        previous = key


def _r5_table(selected, product, table, fields, limit):
    identity = dict(source='acs', family=product['family'], sample_set=product['sample_set'],
                    vintage=product['vintage'],
                    universe=product['base_universe'] + ':' + product['evidence_policy'])
    frame = pl.scan_parquet(selected.members[table])
    if table == 'targets_observed':
        frame = frame.filter(**identity)
    else:
        frame = frame.filter(product_id=product['product_id'])
        if table == 'target_support':
            frame = frame.filter(component_year=0, record_kind='cell')
        identity.update(view='observed', pool_divisor=2)
    frame = frame.select(*PAIR, 'measure', *fields,
        pl.all_horizontal(pl.col(k).eq(pl.lit(v))
                          for k, v in identity.items()).alias('valid'))
    return _groups(_rows(frame), PAIR, limit)


@dataclass
class Cell:
    n: int
    masses: list[Decimal]

    def add(self, other):
        self.n += other.n
        self.masses = [a + b for a, b in zip(self.masses, other.masses, strict=True)]


def _empty(reps):
    return Cell(0, [Decimal(0)] * (reps + 1))


def _native_acs_cell(support, replicates, targets):
    _require([r['measure'] for r in support] == list(MEASURES)
             and all(r['valid'] for r in (*support, *targets)), 'invalid native ACS statistic key')
    total, share = support
    n, dn = total['n_unweighted'], total['denominator_n_unweighted']
    m, d = _money(total['cell_weight_sum_exact']), _money(total['denominator_weight_sum_exact'])
    fields = ('n_unweighted', 'denominator_n_unweighted', 'cell_weight_sum_exact',
              'denominator_weight_sum_exact', 'cell_mass', 'denominator_mass')
    _require(n and dn >= n and 0 <= m <= d and total['cell_mass'] == float(m) / 2
             and total['denominator_mass'] == float(d) / 2
             and all(total[k] == share[k] for k in fields), 'inconsistent native ACS support')
    points = [float(m) / 2, (float(m) / 2) / (float(d) / 2) if d else None]
    defined = []
    for row, point in zip(support, points, strict=True):
        status = ('nonpositive_denominator' if point is None else
                  'defined' if m else 'no_positive_cell_mass')
        _require(row['point_status'] == status, 'inconsistent native ACS point status')
        if status == 'defined':
            defined.append((row['measure'], point))
    _require(len(targets) == len(defined), 'missing or extra native ACS target')
    for row, (measure, point) in zip(targets, defined, strict=True):
        _require(row['measure'] == measure and row['value'] == point and row['n_unweighted'] == n
                 and row['n_weighted'] == total['cell_mass'], 'inconsistent native ACS target')
    _require(len(replicates) == 160, 'incomplete native ACS replicates')
    nums, dens = [m], [d]
    for r, (a, b) in enumerate(zip(replicates[:80], replicates[80:], strict=True), 1):
        _require((a['measure'], b['measure']) == MEASURES and a['valid'] and b['valid']
                 and a['replicate'] == b['replicate'] == r, 'invalid native ACS replicate key')
        num, den = _money(a['numerator_sum_exact']), _money(a['denominator_sum_exact'])
        _require(a['numerator_sum_exact'] == b['numerator_sum_exact']
                 and a['denominator_sum_exact'] == b['denominator_sum_exact']
                 and a['estimate'] == float(num) / 2
                 and b['estimate'] == ((float(num) / 2) / (float(den) / 2) if den else None),
                 'inconsistent native ACS replicate estimates')
        nums.append(num)
        dens.append(den)
    return Cell(n, nums), Cell(dn, dens)


def _acs_cells(selected, report, entry):
    product = entry['product']
    support = _r5_table(selected, product, 'target_support',
        ['n_unweighted', 'denominator_n_unweighted', 'cell_weight_sum_exact',
         'denominator_weight_sum_exact', 'cell_mass', 'denominator_mass', 'point_status'], 2)
    rep_fields = ['replicate', 'numerator_sum_exact', 'denominator_sum_exact', 'estimate']
    reps = _r5_table(selected, product, 'replicate_estimates', rep_fields, 160)
    targets = _r5_table(selected, product, 'targets_observed', ['n_unweighted', 'n_weighted',
                                                                 'value'], 2)
    target = next(targets, None)
    statistics = target_count = positions = 0
    mass = Decimal(0)
    for _, industry in groupby(support, lambda x: x[0][:2]):
        summed, expected = _empty(80), None
        for key, pair_support in industry:
            rs = next(reps, None)
            _require(rs and rs[0] == key, 'missing or extra native ACS replicate cell')
            points = []
            if target is not None and target[0] == key:
                points = target[1]
                target = next(targets, None)
            cell, denominator = _native_acs_cell(pair_support, rs[1], points)
            _require(expected is None or expected == denominator,
                     'conflicting native ACS denominator')
            expected = denominator
            summed.add(cell)
            statistics += len(pair_support)
            target_count += len(points)
            yield key, cell
        _require(summed == expected, 'native ACS cells do not reconcile to industry denominator')
        positions += summed.n
        mass += summed.masses[0]
    _require(target is None and next(reps, None) is None, 'extra native ACS statistic')
    _require((statistics, target_count) == (entry['supported_statistics'], entry['target_rows']),
             'ACS report product row counts differ')
    eligible = [r for r in report['diagnostic_partitions']
                if r['product_id'] == product['product_id']
                and r['partition_kind'] == 'first_exclusion' and r['reason'] == 'eligible']
    _require(positions == sum(r['n_unweighted'] for r in eligible)
             and math.isclose(float(mass / 2), math.fsum(r['weighted_mass'] for r in eligible),
                              rel_tol=1e-12, abs_tol=0), 'ACS report eligible support differs')
    if selected.selection['acs_staffing']['id'] == APPROVED_RUNS['acs_staffing'][0]:
        pairs = {'strict': 48345, 'sensitivity': 50635}[product['evidence_policy']]
        _require(statistics == target_count == 2 * pairs, 'selected r5 staffing counts differ')


def _cps_cells(path):
    _require(list(pl.read_parquet_schema(path).items()) == list(PAIR_SCHEMA.items()),
             'invalid native monthly pair schema')
    for key, rows in _groups(_rows(pl.scan_parquet(path)), ['policy', *PAIR], 201):
        n = rows[0]['n_unweighted']
        _require(key[0] in POLICIES and n and len(rows) == 201,
                 'incomplete native CPS monthly staffing pair')
        masses = []
        for r, row in enumerate(rows):
            _require(row['replicate'] == r and row['pool_divisor'] == 20
                     and row['n_unweighted'] == n,
                     'inconsistent native CPS monthly series')
            mass = _money(row['weight_sum_exact'])
            _require(mass >= 0 and (r or mass > 0), 'invalid monthly staffing mass')
            masses.append(mass)
        yield key[0], key[1:], Cell(n, masses)


class Rollup:
    '''Accumulate at most the shared frame and one fixed series per cell.'''

    def __init__(self, source, policy):
        self.source, self.policy = source, policy
        self.reps, self.divisor, self.period, self.total = DESIGNS[source]
        self.cells = defaultdict(lambda: _empty(self.reps))
        self.losses = defaultdict(lambda: [0, Decimal(0), set()])
        self.scopes = {'all', 'unassignable_industry'}

    def add(self, key, cell, registry):
        industry = registry.project(self.source, 'industry', key[:2])
        occ = registry.project(self.source, 'occupation', key[2:])
        sector, major = industry['frame_unit'], occ['frame_unit']
        if self.source == 'cps':
            special = sum(r['disposition'] == 'special_military' for r in (industry, occ))
            _require(not special or (self.policy == 'sensitivity' and special == 1
                     and (occ if industry['disposition'] == 'special_military' else industry)
                     ['native_status'] == 'mapped'), 'invalid CPS military staffing pair')
        refs = set(industry['reference_locators'] + occ['reference_locators'])
        reason = ('industry_' + industry['disposition'] if sector is None else
                  'occupation_' + occ['disposition'] if major is None else 'retained')
        scope = sector or 'unassignable_industry'
        self.scopes.add(scope)
        for region in ('all', scope):
            for label in (['pre_rollup', 'retained'] if reason == 'retained' else
                          ['pre_rollup', 'excluded', reason]):
                record = self.losses[region, label]
                record[0] += cell.n
                record[1] += cell.masses[0]
                record[2].update(refs)
        if sector and major:
            self.cells[sector, major].add(cell)

    def diagnostics(self, out):
        for scope in self.scopes:
            for reason in ('pre_rollup', 'retained', 'excluded'):
                self.losses[scope, reason]
        for (scope, reason), (count, mass, refs) in sorted(self.losses.items()):
            summary = reason in ('pre_rollup', 'retained', 'excluded')
            out.add('diagnostics', dict(source=self.source, family='staffing_pattern',
                component='pool', axis='industry_occupation', base_universe='civilian_employed',
                policy=self.policy, feature='sector_major', unit_a=scope,
                partition_kind='rollup_summary' if summary else 'rollup_loss', reason=reason,
                n_unweighted=count, weight_sum_exact=str(mass),
                weighted_mass=float(mass / self.divisor),
                reference_locators=sorted(refs)))

    def estimates(self, out):
        denominators = defaultdict(lambda: _empty(self.reps))
        for (sector, _), cell in self.cells.items():
            denominators[sector].add(cell)
        result = {}
        for (sector, major), cell in sorted(self.cells.items()):
            denominator = denominators[sector]
            stat = dict(frame='sector_major', source=self.source, family='staffing_pattern',
                unit_a_type='naics_sector', unit_a=sector, unit_b_type='soc_major', unit_b=major,
                sample_set=self.period, vintage='naics2022-soc2018',
                universe='civilian_employed:' + self.policy)
            numerator, den = cell.masses[0], denominator.masses[0]
            side = dict(present=True, n_unweighted=cell.n, denominator_n_unweighted=denominator.n,
                        cell_weight_sum_exact=str(numerator),
                        denominator_weight_sum_exact=str(den),
                        denominator=float(den / self.divisor))
            for measure in (self.total, 'forward_share'):
                total = measure == self.total
                series = [float(n / self.divisor) if total else float(n / d) if d else None
                          for n, d in zip(cell.masses, denominator.masses, strict=True)]
                point, replicates = series[0], series[1:]
                undefined = [i for i, v in enumerate(replicates, 1) if v is None]
                se = (None if point is None else replicate_se(point, tuple(replicates))
                      if self.source == 'acs' else bootstrap_se(replicates))
                label = 'total' if total else 'share'
                side[label], side[label + '_se'] = point, se
                key = {**stat, 'measure': measure}
                out.add_replicates(key, (dict(replicate=r, pool_divisor=self.divisor,
                    numerator_sum_exact=str(cell.masses[r]),
                    denominator_sum_exact=str(denominator.masses[r]),
                    estimate=value, status='defined' if value is not None else 'undefined',
                    reason=None if value is not None else 'zero_denominator')
                    for r, value in enumerate(replicates, 1)))
                reason = ('nonpositive_denominator' if point is None else
                          'no_positive_cell_mass' if not numerator else None)
                out.add('support', {**key, 'record_kind': 'pool', 'component': 'pool',
                    'pool_divisor': self.divisor, 'n_unweighted': cell.n,
                    'denominator_n_unweighted': denominator.n,
                    'cell_weight_sum_exact': str(numerator),
                    'denominator_weight_sum_exact': str(den),
                    'cell_mass': float(numerator / self.divisor),
                    'denominator_mass': side['denominator'],
                    'point_status': 'undefined' if reason else 'defined',
                    'point_reason': reason,
                    'se_status': 'defined' if se is not None else 'undefined',
                    'se_reason': ('undefined_point' if point is None else
                                  ','.join(f'{i}:zero_denominator' for i in undefined) or None),
                    'undefined_replicates': undefined})
            if numerator > 0:
                result[sector, major] = side
        return result


def _pair(policy, sides, rows, coverage):
    totals = {s: {'source': s, 'policy': policy, 'cells': 0, 'n_unweighted': 0,
                  'mass': Decimal(0)} for s in DESIGNS}
    for sector, major in sorted(sides['acs'].keys() | sides['cps'].keys()):
        key = sector, major
        row = dict(policy=policy, unit_a_type='naics_sector', unit_a=sector,
                   unit_b_type='soc_major', unit_b=major)
        for source in DESIGNS:
            values = sides[source].get(key, {'present': False})
            row.update({source + '_' + k: v for k, v in values.items()})
        if row['acs_present'] and row['cps_present']:
            row['delta_pp'] = 100 * (row['cps_share'] - row['acs_share'])
        else:
            source = 'acs' if row['acs_present'] else 'cps'
            total = totals[source]
            total['cells'] += 1
            total['n_unweighted'] += row[source + '_n_unweighted']
            total['mass'] += Decimal(row[source + '_cell_weight_sum_exact'])
        rows.append(row)
    for source, total in totals.items():
        mass = total.pop('mass')
        coverage.append(dict(**total, weight_sum_exact=str(mass),
                             total=float(mass / DESIGNS[source][1])))


def write_staffing_comparison(selected: SelectedInputs, monthly: dict[str, Path],
                              scratch: Path) -> dict[str, Path]:
    '''Return aggregate fragments for the publisher. No source positions enter the comparison.'''
    _require(selected.bundle == 'cps', 'CPS bundle selection required')
    selected.verify()
    report = json.loads(selected.members['acs_staffing_report'].read_text())
    products = _products(report)
    registry = Registry(selected.members)
    rolls = {(s, p): Rollup(s, p) for s in DESIGNS for p in POLICIES}
    scratch.mkdir(parents=True, exist_ok=True)
    with localcontext() as context, TemporaryDirectory(dir=scratch) as tmp, closing(
            fragments.disk_store(Path(tmp) / 'staffing.sqlite')) as db:
        # A native aggregate can sum UInt64 positions with 38-digit weights. Keep room
        # for their differing decimal scales and the second aggregation on the shared frame.
        context.prec = 120
        for policy, product in products.items():
            for key, cell in _acs_cells(selected, report, product):
                rolls['acs', policy].add(key, cell, registry)
        for policy, key, cell in _cps_cells(monthly['native_pair_masses']):
            rolls['cps', policy].add(key, cell, registry)
        out = fragments.Fragments(db, ('units', 'diagnostics', 'support', 'replicates'))
        for row in registry.units.values():
            out.add('units', row)
        rows, coverage = [], []
        for policy in POLICIES:
            sides = {}
            for source in DESIGNS:
                roll = rolls[source, policy]
                roll.diagnostics(out)
                sides[source] = roll.estimates(out)
            _pair(policy, sides, rows, coverage)
        paths = out.finish(scratch)
        for name, schema, records in [('staffing_mapping', MAPPING_SCHEMA, [
                registry.mapping[k] for k in sorted(registry.mapping)]),
                ('staffing_comparison', COMPARISON_SCHEMA, rows)]:
            paths[name] = scratch / (name + '.parquet')
            pl.DataFrame(records, schema=schema).write_parquet(paths[name])
        paths['staffing_design'] = scratch / 'staffing_design.json'
        ids = {p: entry['product']['product_id'] for p, entry in products.items()}
        design = dict(acs_product_ids=ids, comparability=COMPARABILITY, one_sided=coverage,
                      interpretation=('Descriptive cross-period comparison with no '
                                      'agreement threshold.'))
        paths['staffing_design'].write_text(json.dumps(design, indent=2, allow_nan=False) + '\n')
        return paths
