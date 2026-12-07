'''Account for published employment support at each native national industry grain.'''

from collections import Counter, defaultdict
from itertools import combinations
from typing import Literal

import polars as pl

from embedding_data.oews_staffing_cells import DISPOSITIONS, INDUSTRY_KEY, LEVEL, SOC_KEY
from embedding_data.published_target_contract import validate_published_targets
from embedding_data.target_contract import TARGET_KEY_COLUMNS, TARGET_SCHEMA

def _registrations(entries, evidence, scope_only=()):
    exclusions = DISPOSITIONS - {
        'exact', 'total', 'industry_total', 'occupation_total', 'broad_soc'
    }
    for entry in scope_only:
        if (
            not entry.get('code')
            or entry['disposition'] not in exclusions
            or any(k in entry for k in (*INDUSTRY_KEY, *SOC_KEY))
        ):
            raise ValueError('invalid canonical scope-only decision')
    by_code = defaultdict(list)
    for entry in [*entries, *scope_only]:
        if not entry.get('reason') or entry.get('evidence') not in evidence:
            raise ValueError('missing scope evidence')
        by_code[entry.get('code')].append(entry)
    return by_code


def _category(entries, industry, observed):
    statuses = {e['disposition'] for e in entries}
    if 'out_of_scope' in statuses:
        if 'exact' in statuses:
            raise ValueError('conflicting canonical scope registrations')
        return 'out_of_scope'
    if 'exact' in statuses:
        if industry and not observed:
            return 'missing_published_group'
        return 'eligible'
    if not industry:
        return 'uncertain'
    for reason in ('unresolved_ownership', 'narrow_ownership'):
        if reason in statuses:
            return reason
    return 'mapping_loss' if statuses else 'missing_published_group'


def _scope(nodes, registrations, level, observed, industry):
    report = {}
    for code, node in (
        nodes.filter(pl.col('level') == level)
        .select('code', 'node_id')
        .sort('node_id')
        .iter_rows()
    ):
        entries = registrations[code]
        report[node] = {
            'code': code,
            'category': _category(entries, industry, node in observed),
            'observed_exact_group': node in observed if industry else None,
            'registration_gap': None if entries else 'No registered source identity.',
            'registrations': [
                {
                    k: e[k]
                    for k in (
                        *(INDUSTRY_KEY if industry else SOC_KEY),
                        'disposition',
                        'reason',
                        'evidence',
                    )
                    if k in e
                }
                for e in entries
            ],
        }
    return report


TOTAL_IDENTITY = (*INDUSTRY_KEY, *SOC_KEY)


def _comparison_index(layout, grain):
    decisions = {}
    for entry in layout.get('total_comparisons', []):
        if entry['grain'] != grain:
            continue
        key = tuple(entry[k] for k in TOTAL_IDENTITY)
        if (
            key in decisions
            or not entry.get('reason')
            or entry.get('evidence') not in layout['evidence']
        ):
            raise ValueError('duplicate or undocumented total comparison')
        decisions[key] = entry
    return decisions


def _totals(rows, decisions, node_col):
    totals = defaultdict(list)
    for row in rows.iter_rows(named=True):
        key = tuple(row[k] for k in TOTAL_IDENTITY)
        entry = decisions.get(key, {'reason': 'No registered total comparison.', 'evidence': None})
        totals[row[node_col]].append((row, entry))
    return totals


def _mass(jobs, totals):
    result = dict(
        released_jobs=jobs,
        published_total=None,
        mass_ratio=None,
        released_minus_total=None,
        mass_reason='absent_total',
        total_locators=[],
    )
    if not totals:
        return result
    result['total_locators'] = [
        dict(
            native_identity={k: r[k] for k in TOTAL_IDENTITY},
            member=r['member'],
            sheet=r['sheet'],
            excel_row=r['excel_row'],
            employment_status=r['employment_status'],
            jobs=r['employment'],
            reason=e['reason'],
            evidence=e['evidence'],
            comparison=e.get('comparison', {}),
        )
        for r, e in totals
    ]
    comparable = []
    for row, entry in totals:
        comparison = entry.get('comparison', {})
        for dim in ('universe', 'period', 'ownership'):
            status = comparison.get(dim, 'unknown')
            if status not in ('match', 'mismatch', 'unknown'):
                raise ValueError('invalid total comparison')
            if status != 'match':
                result['mass_reason'] = f'{dim}_{status}'
                break
        else:
            comparable.append(row)
    if len(comparable) != 1:
        if comparable:
            result['mass_reason'] = 'ambiguous_total'
        return result
    row = comparable[0]
    value = row['employment']
    result['published_total'] = value
    if value is None:
        result['mass_reason'] = row['employment_status']
    elif value == 0:
        result['mass_reason'] = 'nonpositive_total'
    else:
        result.update(mass_ratio=jobs / value, released_minus_total=jobs - value, mass_reason=None)
    return result


def _support(grid, industries, occupations):
    masks = dict.fromkeys(occupations, 0)
    bits = {node: 1 << i for i, node in enumerate(industries)}
    counts = Counter()
    jobs = Counter()
    numeric = grid.filter(pl.col('employment_status') == 'numeric')
    for industry, occupation, value in numeric.select(
        'naics_node_id', 'soc_node_id', 'employment'
    ).iter_rows():
        masks[occupation] |= bits[industry]
        counts.update((industry, occupation))
        jobs[industry] += value
        jobs[occupation] += value
    bins = Counter((a & b).bit_count() for a, b in combinations(masks.values(), 2))
    bins.setdefault(0, 0)
    pairs = len(occupations) * (len(occupations) - 1) // 2
    if sum(bins.values()) != pairs:
        raise ValueError('pair histogram failed to reconcile')
    rse = numeric['employment_rse_pct'].drop_nulls()
    precision = dict(
        with_rse=len(rse),
        without_rse=numeric.height - len(rse),
        rse_pct_frequency=dict(sorted(Counter(rse).items())),
    )
    return counts, jobs, dict(sorted(bins.items())), pairs, precision


def profile_grain(
    cells: pl.DataFrame,
    naics_nodes: pl.DataFrame,
    soc_nodes: pl.DataFrame,
    layout: dict,
    grain: Literal[3, 4],
) -> tuple[pl.DataFrame, dict]:
    native = cells.filter(pl.col('grain') == grain)
    industries = [e for e in layout['industries'] if e.get('grain') == grain]
    industry_scope = _scope(
        naics_nodes.filter(pl.col('system') == 'naics', pl.col('vintage') == 2022),
        _registrations(
            industries,
            layout['evidence'],
            [e for e in layout.get('industry_scope', []) if e['grain'] == grain],
        ),
        LEVEL[grain],
        set(native.filter(pl.col('industry_disposition') == 'exact')['naics_node_id']),
        True,
    )
    soc_scope = _scope(
        soc_nodes.filter(pl.col('system') == 'soc', pl.col('vintage') == 2018),
        _registrations(
            layout['occupations'], layout['evidence'], layout.get('occupation_scope', [])
        ),
        'detailed',
        set(),
        False,
    )
    eligible = [k for k, v in industry_scope.items() if v['category'] == 'eligible']
    in_scope = [k for k, v in soc_scope.items() if v['category'] != 'out_of_scope']
    grid = (
        pl.DataFrame({'naics_node_id': eligible}, schema={'naics_node_id': pl.String})
        .join(
            pl.DataFrame(
                {
                    'soc_node_id': in_scope,
                    'uncertain_publication_scope': [
                        soc_scope[k]['category'] == 'uncertain' for k in in_scope
                    ],
                },
                schema={'soc_node_id': pl.String, 'uncertain_publication_scope': pl.Boolean},
            ),
            how='cross',
        )
        .join(
            native.filter(pl.col('disposition') == 'eligible'),
            on=['naics_node_id', 'soc_node_id'],
            how='left',
            validate='1:1',
        )
        .with_columns(
            pl.lit(grain, dtype=pl.Int64).alias('grain'),
            pl.col('employment_status', 'rse_status').fill_null('absent'),
            pl.col('employment_rse_pct').is_null().alias('precision_unavailable'),
        )
        .sort('naics_node_id', 'soc_node_id')
    )
    counts, jobs, bins, pairs, precision = _support(grid, eligible, in_scope)
    comparisons = _comparison_index(layout, grain)
    occupation_totals = _totals(
        cells.filter(
            pl.col('industry_disposition') == 'occupation_total',
            pl.col('soc_disposition') == 'exact',
            pl.col('grain').is_null() | (pl.col('grain') == grain),
        ),
        comparisons,
        'soc_node_id',
    )
    industry_totals = _totals(
        native.filter(
            pl.col('industry_disposition') == 'exact',
            pl.col('soc_disposition') == 'industry_total',
        ),
        comparisons,
        'naics_node_id',
    )
    statuses = dict(Counter(grid['employment_status']))
    if sum(statuses.values()) != len(eligible) * len(in_scope):
        raise ValueError('grid status counts failed to reconcile')
    return grid, dict(
        grain=grain,
        industry_scope=industry_scope,
        soc_scope=soc_scope,
        evidence=layout['evidence'],
        industry_categories=dict(Counter(x['category'] for x in industry_scope.values())),
        canonical_industries=len(industry_scope),
        canonical_occupations=len(soc_scope),
        occupation_categories=dict(Counter(x['category'] for x in soc_scope.values())),
        in_scope_occupations=len(in_scope),
        eligible_industries=len(eligible),
        source_rows=native.height,
        source_dispositions=dict(Counter(native['disposition'])),
        unassigned_source_dispositions=dict(
            Counter(cells.filter(pl.col('grain').is_null())['disposition'])
        ),
        grid_cells=grid.height,
        employment_status_counts=statuses,
        rse_status_counts=dict(Counter(grid['rse_status'])),
        precision=precision,
        occupations={
            k: dict(numeric_cells=counts[k], **_mass(jobs[k], occupation_totals[k]))
            for k in in_scope
        },
        industries={
            k: dict(numeric_cells=counts[k], **_mass(jobs[k], industry_totals[k]))
            for k in eligible
        },
        pair_count=pairs,
        pair_support=bins,
        numerator='Sum of numeric jobs in eligible cells at this published grain.',
        denominator='Positive same-archive total matching universe, period and ownership '
        'for the occupation across industries or the industry across occupations.',
    )


def published_targets(inventory: pl.DataFrame, grain: Literal[3, 4]) -> pl.DataFrame:
    numeric = inventory.filter(pl.col('grain') == grain, pl.col('employment_status') == 'numeric')
    constants = dict(
        source='oews',
        family='oews_soc_staffing',
        unit_a_type='soc_detailed',
        unit_b_type='industry',
        measure='employment_jobs',
        se=None,
        se_method='none',
        n_unweighted=None,
        n_weighted=None,
        sample_set='may2025_national_industry',
        vintage='naics2022_soc2018',
        universe='oews_default_national_industry',
        flags=['count_not_published', 'published_aggregate', 'se_not_published'],
    )
    frame = (
        numeric.with_columns(
            *[
                pl.lit(value, dtype=TARGET_SCHEMA[key]).alias(key)
                for key, value in constants.items()
            ],
            pl.col('soc_node_id').alias('unit_a'),
            pl.concat_str(pl.lit('feature:industry:'), 'naics_node_id').alias('unit_b'),
            pl.col('employment').cast(pl.Float64).alias('value'),
        )
        .select(list(TARGET_SCHEMA))
        .sort(TARGET_KEY_COLUMNS)
    )
    validate_published_targets(frame)
    return frame
