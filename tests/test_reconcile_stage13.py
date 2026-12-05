import math
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from test_stage13_bundle import release_chain as release_chain

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))


def test_paired_sdr_keeps_negative_and_missing_interior_draws():
    from stage13_independent import paired_sdr

    full = [2, *([3] * 80)]
    recent = [1, *([2] * 80)]
    recent[37] = -2
    differences, missing, se = paired_sdr(full, recent)
    assert differences[37] == 5
    assert missing == []
    assert se == pytest.approx(math.sqrt(4 / 80 * 16))
    recent[37] = None
    assert paired_sdr(full, recent)[1:] == ([37], None)
    assert paired_sdr([None] * 81, [None] * 81) == ([None] * 81, list(range(1, 81)), None)


def test_annual_shortfall_boundary_and_exact_zero():
    from stage13_independent import shortfalls

    rule = dict(kind='relative_se', limit=0.3, positive_se=True)
    row = dict(denominator_mass=0, denominator_n_unweighted=2, n_unweighted=31, value=1, se=0.3)
    assert shortfalls(row, rule) == ['zero_eligible_denominator']
    row.update(denominator_mass=Decimal('0.01'), se=None)
    assert shortfalls(row, rule) == ['missing_required_se']
    row.update(se=0.30000000001)
    assert shortfalls(row, rule) == ['outside_adopted_precision']
    rule = dict(kind='minimum_count', minimum=32)
    assert shortfalls(row, rule) == ['below_adopted_count']
    row.update(n_unweighted=32)
    assert shortfalls(row, rule) == []


def test_same_size_roster_swap_reports_both_directions():
    from reconcile_stage13 import Counts, compare_rows

    def key(row):
        return (row['unit'],)

    expected = [{'unit': 'a', 'reasons': ['short']}, {'unit': 'b', 'reasons': ['short']}]
    actual = [{'unit': 'a', 'reasons': ['short']}, {'unit': 'c', 'reasons': ['short']}]
    checks = Counts()
    compare_rows(expected, actual, key, checks, 'selection')
    assert checks.failures == {'selection_missing': 1, 'selection_unexpected': 1}
    assert checks.matched['selection'] == 1
    assert checks.expected['selection'] == 2


def test_numeric_tolerance_preserves_counts_and_decimal_weights():
    from reconcile_stage13 import equivalent

    assert equivalent(0.4, 0.4 + 1e-9)
    assert not equivalent(0.4, 0.40001)
    assert equivalent('100.00', '100', 'cell_weight_sum_exact')
    assert not equivalent('100.00000000001', '100', 'cell_weight_sum_exact')
    assert not equivalent([1, 37], [1, 38])
    assert not equivalent(False, 0)
    assert not equivalent(float('nan'), float('nan'))


@pytest.fixture(scope='module')
def publication(request):
    from embedding_data import stage13_bundle as bundle

    root, selector, controls, pin = request.getfixturevalue('release_chain')
    info = bundle.build(root, 'independent_fixture', selector, controls, controls_sha256=pin)
    return root, root / bundle.ROOT / 'independent_fixture', info['outputs_sha256']


def test_full_publication_matches_annual_scope_and_every_draw(publication, tmp_path):
    import reconcile_stage13 as audit

    root, directory, pin = publication
    result = audit.reconcile(root, directory.name, pin, tmp_path / 'control')
    assert result['discrepancies'] == {}
    assert result['matched']['selection'] == result['expected']['paired_se'] == 9
    assert result['matched']['replicate_full_estimate'] == 720
    assert result['matched']['replicate_recent_estimate'] == 720
    import polars as pl

    undefined = pl.read_parquet(directory / 'five_year_comparison.parquet').filter(
        pl.col('full').struct.field('estimate').is_null(),
        pl.col('recent').struct.field('estimate').is_null(),
    )
    assert undefined.height == 2
    assert all(
        ids == list(range(1, 81)) for ids in undefined['undefined_paired_replicates'].to_list()
    )


@pytest.mark.parametrize(
    ('fault', 'category'),
    [
        ('roster', 'selection_missing'),
        ('denominator', 'full_denominator_weight_sum_exact'),
        ('component', 'recent_components'),
        ('interior', 'replicate_full_estimate'),
        ('paired', 'paired_se'),
    ],
)
def test_repinned_comparator_fault(publication, tmp_path, fault, category, monkeypatch):
    import json
    import shutil

    import polars as pl
    import reconcile_stage13 as audit

    from embedding_data import target_io

    root, original, _ = publication
    dest = original.with_name('fault_' + fault)
    shutil.copytree(original, dest)
    inputs = json.loads((dest / 'inputs.json').read_bytes())
    inputs['run_id'] = dest.name
    names = (
        ('selection', 'five_year_comparison', 'five_year_replicates')
        if fault == 'roster'
        else ('five_year_replicates' if fault == 'interior' else 'five_year_comparison',)
    )
    identity = None
    for name in names:
        path = dest / (name + '.parquet')
        frame = pl.read_parquet(path)
        records = frame.to_dicts()
        if fault == 'roster':
            identity = identity or audit.key(records[0])
            for row in records:
                if audit.key(row) == identity:
                    row['unit_b'] += ':swapped'
        if fault == 'denominator':
            records[0]['full']['denominator_weight_sum_exact'] = '987.25'
        if fault == 'component':
            records[0]['recent']['components'][0]['n_unweighted'] += 1
        if fault == 'interior':
            next(r for r in records if r['replicate'] == 37)['full']['estimate'] = 1.2345
        if fault == 'paired':
            records[0]['paired_se'] = 7.0
        pl.DataFrame(records, schema=frame.schema).write_parquet(path)
    controls = json.loads(inputs['controls'])
    ledger = (dest / 'selection.parquet').read_bytes()
    controls['selection.parquet'] = dict(size=len(ledger), sha256=audit.digest(ledger))
    inputs['controls'] = json.dumps(controls, sort_keys=True)
    inputs['controls_sha256'] = audit.digest(inputs['controls'].encode())
    target_io.write_json(dest / 'inputs.json', inputs)
    target_io.write_json(dest / 'outputs.json', target_io.inventory(dest, sorted(audit.MEMBERS)))
    if fault == 'roster':
        monkeypatch.setattr(
            audit.independent, 'aligned', lambda *args: pytest.fail('opened observations')
        )
    pin = audit.digest((dest / 'outputs.json').read_bytes())
    monkeypatch.setattr(
        sys,
        'argv',
        [
            'reconcile_stage13.py',
            dest.name,
            '--data-dir',
            str(root),
            '--outputs-sha256',
            pin,
            '--control-dir',
            str(tmp_path / 'control'),
        ],
    )
    assert audit.main() == 1
    result = json.loads((tmp_path / 'control' / 'result.json').read_bytes())
    assert result['discrepancies'][category] == 1
    assert any(item['check'] == category and item['key'] for item in result['examples'])
    if fault == 'roster':
        assert result['discrepancies']['selection_unexpected'] == 1


def test_empty_annual_and_stored_domains_skip_observations(tmp_path, monkeypatch):
    import polars as pl
    import reconcile_stage13 as audit

    for name, schema in audit.OUTPUT_SCHEMAS.items():
        pl.DataFrame(schema=schema).write_parquet(tmp_path / name)
    monkeypatch.setattr(
        audit.independent, 'aligned', lambda *args: pytest.fail('opened observations')
    )
    counts = audit.Counts()
    audit.check_panels(
        tmp_path,
        None,
        {},
        None,
        pl.scan_parquet(tmp_path / 'selection.parquet'),
        tmp_path,
        {},
        counts,
    )
    assert counts.matched == {'comparison_count': 1, 'replicate_count': 1}


def test_signed_tied_profile_quantile_and_population(tmp_path):
    import polars as pl
    import stage13_independent as audit

    unit = 'feature:acs_occupation_category:occ'
    row = dict(
        unit_a_type='acs_occupation_category',
        unit_b_type='acs_uhrswork',
        unit_a=unit,
        unit_b='feature:acs_uhrswork:distribution',
        universe='civilian_employed:strict',
        view=None,
        measure='quantile_50',
    )
    lookup = tmp_path / 'lookup.parquet'
    pl.DataFrame(
        {'code_lookup_id': ['occ'], 'system': ['soc'], 'mapping_status': ['mapped']}
    ).write_parquet(lookup)
    weights = [1, 1, 2, 1, 100]
    src = pl.LazyFrame(
        dict(
            occupation_code_lookup_id=['occ'] * 5,
            OCCSOC=['111021'] * 5,
            EMPSTATD=[10] * 5,
            QEMPSTAT=[0] * 5,
            QOCC=[0] * 5,
            QUHRSWOR=[0, 0, 0, 0, 4],
            MULTYEAR=[2021, 2023, 2024, 2024, 2024],
            UHRSWORK=[20, 20, 40, 60, 90],
            PERWT=weights,
            **{f'REPWTP{i}': ([-2, 1, 2, 0, 100] if i == 3 else weights) for i in range(1, 81)},
        )
    )
    cats = {k: {'0': 'Not allocated', '4': 'Allocated'} for k in ('QUHRSWOR', 'QEMPSTAT', 'QOCC')}
    cats['UHRSWORK'] = {}
    facts = audit.profile_facts(
        src, row, cats, {'registry_paths': {'acs_code_lookup': lookup}}, [unit], tmp_path
    )
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(':memory:')) as db:
        slot = audit.FactIndex(db, facts, profile=True, allocated=False).slot(row)
        support, draws = audit.summarize(row, range(2020, 2025), slot, {}, profile=True)
    assert support['estimate'] == 40
    assert support['denominator_n_unweighted'] == 4
    assert support['denominator_mass'] == 5
    assert draws[3]['estimate'] == 40 and draws[3]['denominator_mass'] == 1
    assert 'nonmonotone_signed_cdf' in support['flags']
    assert draws[3]['cell_weight_sum_exact'] is None


@pytest.mark.parametrize(
    ('view', 'origin', 'factor'),
    [
        ('allocated_county', 'geography:2025:county:01001', 0.25),
        ('allocated_msa', 'geography:2023:cbsa:10000', 0.75),
    ],
)
def test_workplace_county_metro_uses_all_origin_destinations(tmp_path, view, origin, factor):
    import polars as pl
    import stage13_independent as audit
    from acs_target_fixtures import membership_frame, projection_case

    fixture = projection_case()
    paths = {}
    for key, name in [('puma_county_factors', 'factors'), ('county_reference', 'counties')]:
        paths[key] = tmp_path / (key + '.parquet')
        fixture[name].write_parquet(paths[key])
    workplace = fixture['factors'].filter(state_fips='01')['factor_key'][0]
    records = [
        dict(
            source_row=i,
            workplace_factor_key=workplace,
            industry_code_lookup_id=code,
            PERWT=Decimal(w),
            acs_component_year=y,
        )
        for i, (code, w, y) in enumerate([('a', '4', 2020), ('b', '6', 2023), ('a', '2', 2024)])
    ]
    src = membership_frame(records).with_columns(
        MULTYEAR=pl.col('acs_component_year'), acs_sample_id=pl.lit('us2024c')
    )
    product = next(
        p
        for p in audit.annual.products()
        if p['view'] == view
        and p['dimension'] == 'industry'
        and p['evidence_policy'] == 'sensitivity'
    )
    cats = {'EMPSTATD': {'10': 'At work'}, 'CLASSWKRD': {'22': 'Private'}}
    row = dict(
        unit_a=origin,
        unit_b='feature:acs_industry_category:a',
        unit_b_type='acs_industry_category',
        view=view,
        measure='forward_share',
    )
    facts = audit.native_facts(src, product, cats, {'registry_paths': paths}, [origin], tmp_path)
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(':memory:')) as db:
        slot = audit.FactIndex(db, facts, profile=False, allocated=True).slot(row)
        support, _ = audit.summarize(row, range(2020, 2025), slot, {})
    assert support['denominator_mass'] == pytest.approx(12 * factor)
    assert support['denominator_fractional_support_mass'] == pytest.approx(3 * factor)
    assert support['fractional_support_mass'] == pytest.approx(2 * factor)
    assert support['n_unweighted'] == 2 and support['denominator_n_unweighted'] == 3
    assert support['estimate'] == 0.5


def test_checker_has_no_producer_import_closure():
    import subprocess

    code = (
        "import sys; sys.path.insert(0, 'scripts'); import reconcile_stage13; "
        "assert not {'embedding_data.stage13_selection','embedding_data.stage13_acs_panels',"
        "'embedding_data.stage13_bundle'} & sys.modules.keys()"
    )
    subprocess.run(
        [sys.executable, '-c', code], cwd=Path(__file__).resolve().parents[1], check=True
    )


def test_parent_replacement_after_open_fails_before_observations(
    publication, tmp_path, monkeypatch
):
    import os

    import reconcile_stage13 as audit

    root, directory, pin = publication
    old = audit.pins.open_run
    swapped = []

    def substitute(*args, **kwargs):
        run = old(*args, **kwargs)
        if run.key == 'acs_r5' and not swapped:
            path = run.members['target_support.parquet']
            saved = tmp_path / 'original'
            os.rename(path, saved)
            swapped.append((saved, path))
            path.write_bytes(saved.read_bytes())
        return run

    monkeypatch.setattr(audit.pins, 'open_run', substitute)
    monkeypatch.setattr(
        audit.independent, 'aligned', lambda *args: pytest.fail('opened observations')
    )
    try:
        result = audit.reconcile(root, directory.name, pin, tmp_path / 'control')
        assert result['discrepancies'] == {'invalid_input_or_structure': 1}
        assert 'selected file changed' in result['examples'][0]['key']
    finally:
        for saved, path in swapped:
            saved.replace(path)


def test_profile_annual_support_only_quantile_and_share_sentinel(tmp_path):
    from types import SimpleNamespace

    import polars as pl
    import stage13_independent as audit

    unit = 'feature:acs_industry_category:unit'
    endpoint = 'feature:acs_uhrswork:distribution'
    scope = dict(
        source='acs',
        family='worker_profile',
        frame='native',
        sample_set='annual-core',
        vintage='fixture',
        universe='civilian_employed:strict',
        unit_a_type='acs_industry_category',
        unit_b_type='acs_uhrswork',
    )
    support = {
        **scope,
        'unit_a': unit,
        'unit_b': endpoint,
        'component': 'pool',
        'record_kind': 'cell',
        'denominator_n_unweighted': 0,
        'n_unweighted': 0,
        'pool_divisor': 2,
        'cell_weight_sum_exact': '0',
        'denominator_weight_sum_exact': '0',
        'denominator_mass': 0.0,
        'cell_mass': 0.0,
        'point_status': 'undefined',
        'se_status': 'undefined',
        'point_reason': 'zero_denominator',
        'se_reason': 'undefined_point',
    }
    rows = [{**support, 'measure': m} for m in ('quantile_50', 'share')]
    members = {}

    def table(name, frame):
        path = tmp_path / (name + '.parquet')
        frame.write_parquet(path)
        members[path.name] = path

    table('support', pl.DataFrame(rows))
    table(
        'targets',
        pl.DataFrame(
            schema={
                **dict.fromkeys(audit.STAT, pl.String),
                'value': pl.Float64,
                'se': pl.Float64,
                'flags': pl.List(pl.String),
            }
        ),
    )
    table(
        'units',
        pl.DataFrame(
            {
                'unit_type': [scope['unit_a_type'], scope['unit_b_type']],
                'unit': [unit, endpoint],
                'kind': ['observed_code', 'profile_feature'],
            }
        ),
    )
    table(
        'features',
        pl.DataFrame(
            {
                'feature': ['acs_uhrswork'],
                'availability': ['documented'],
                'source_field': ['UHRSWORK'],
                'applicable_flags': [['QUHRSWOR']],
            }
        ),
    )
    run = SimpleNamespace(key='acs_profiles', run_id='profile', pin='b' * 64, members=members)
    decision = dict(
        run_id='profile',
        sha256=run.pin,
        decision_id='adopted-profile',
        disposition='adopted',
        rule=dict(kind='relative_se', positive_se=True, limit=0.30),
    )
    decisions = {'scopes': [{**decision, **scope, 'measure': r['measure']} for r in rows]}
    fields = [
        *audit.annual.WEIGHTS,
        'MULTYEAR',
        'EMPSTATD',
        'IND',
        'INDNAICS',
        'UHRSWORK',
        'QEMPSTAT',
        'QIND',
        'QUHRSWOR',
    ]
    metadata = {'ddi': {'variables': [{'name': f} for f in fields]}}
    registry = {(scope['unit_a_type'], unit, ''): ['leaf']}
    chosen = list(audit.selected_rows(run, decisions, metadata, registry))
    assert len(chosen) == 1 and chosen[0]['measure'] == 'quantile_50'
    assert chosen[0]['value'] is None and chosen[0]['flags'] == []
    assert chosen[0]['reasons'] == ['zero_eligible_denominator', 'missing_required_se']
    assert chosen[0]['unit_a_candidates'] == ['leaf']
    assert list(audit.selected_rows(run, decisions, {'ddi': {'variables': []}}, registry)) == []


def test_wrong_puma_role_and_empty_allocation_residual(tmp_path):
    import polars as pl
    import stage13_independent as audit
    from acs_target_fixtures import projection_case

    row = dict(
        unit_a_type='work_migration_puma',
        unit_a='place',
        unit_b_type='residence_puma',
        unit_b='home',
        family='migration_flow',
    )
    units = {
        ('work_migration_puma', 'place'): 'native_area',
        ('residence_puma', 'home'): 'native_area',
    }
    registry = {
        ('work_migration_puma', 'place', 'workplace'): [],
        ('residence_puma', 'home', 'residence'): [],
    }
    assert audit.endpoints(row, units, registry) is None
    fixture = projection_case()
    paths = {k: tmp_path / (k + '.parquet') for k in ('county_reference', 'puma_county_factors')}
    fixture['counties'].write_parquet(paths['county_reference'])
    links = fixture['factors']
    county = (
        links.filter(pl.col('factor').is_between(0, 1, closed='none'))
        .join(fixture['counties'], left_on='county_node_id', right_on='county_id')
        .filter((pl.col('cbsa_type') != 'metropolitan').fill_null(True))
        .item(0, 'county_node_id')
    )
    links.filter(pl.col('county_node_id') != county).write_parquet(paths['puma_county_factors'])
    with pytest.raises(ValueError, match='metro and residual factor closure'):
        audit.workplace_links(paths)


def test_fractional_wage_signed_quantiles_preserve_released_dollars(tmp_path):
    import sqlite3
    from contextlib import closing

    import polars as pl
    import stage13_independent as audit

    origin = 'feature:acs_occupation_category:occ'
    feature = 'acs_incwage_cpiu_2010'
    row = dict(
        unit_a_type='acs_occupation_category',
        unit_a=origin,
        unit_b_type=feature,
        unit_b=f'feature:{feature}:distribution',
        universe='civilian_employed:strict',
        view=None,
        measure='quantile_50',
    )
    lookup = tmp_path / 'codes.parquet'
    pl.DataFrame(
        dict(code_lookup_id=['occ'], system=['soc'], mapping_status=['mapped'])
    ).write_parquet(lookup)
    point = [2, 1, 1, 100, 100]
    source = pl.LazyFrame(
        dict(
            occupation_code_lookup_id=['occ'] * 5,
            OCCSOC=['111021'] * 5,
            EMPSTATD=[10] * 5,
            QEMPSTAT=[0] * 5,
            QOCC=[0] * 5,
            QINCWAGE=[0] * 5,
            INCWAGE=[10, 10, 15, 999999, 999998],
            INCWAGE_CPIU_2010=[9.25, 9.75, 15.5, 3.5, 2.5],
            MULTYEAR=[2021, 2023, 2024, 2020, 2024],
            PERWT=point,
            **{f'REPWTP{i}': ([-1, 2, 1, 100, 100] if i == 17 else point) for i in range(1, 81)},
        )
    )
    categories = {k: {'0': 'Not allocated'} for k in ('QEMPSTAT', 'QOCC', 'QINCWAGE')}
    categories['INCWAGE_CPIU_2010'] = {}
    facts = audit.profile_facts(
        source,
        row,
        categories,
        {'registry_paths': {'acs_code_lookup': lookup}},
        [origin],
        tmp_path,
    )
    with closing(sqlite3.connect(':memory:')) as db:
        slot = audit.FactIndex(db, facts, profile=True, allocated=False).slot(row)
        full, a = audit.summarize(row, range(2020, 2025), slot, {}, profile=True)
        recent, b = audit.summarize(row, range(2023, 2025), slot, {}, profile=True)
    assert (full['estimate'], recent['estimate']) == (9.25, 9.75)
    assert (full['denominator_n_unweighted'], full['denominator_mass']) == (3, 4.0)
    assert a[17]['estimate'] == b[17]['estimate'] == 9.75
    assert 'nonmonotone_signed_cdf' in full['flags']
    diffs, missing, se = audit.paired_sdr([v['estimate'] for v in a], [v['estimate'] for v in b])
    assert (diffs[0], diffs[17], missing) == (-0.5, 0.0, [])
    assert se == pytest.approx(math.sqrt(0.25 / 20))


@pytest.mark.parametrize(
    ('table', 'fault'),
    [
        ('selection', 'extra'),
        ('five_year_comparison', 'extra'),
        ('five_year_replicates', 'extra'),
        ('selection', 'reorder_empty'),
        ('five_year_comparison', 'nested_empty'),
        ('five_year_replicates', 'nested_empty'),
    ],
)
def test_repinned_physical_schema_fault(publication, tmp_path, monkeypatch, table, fault):
    import json
    import shutil

    import polars as pl
    import reconcile_stage13 as audit

    from embedding_data import target_io

    root, original, _ = publication
    dest = original.with_name('schema_' + table + '_' + fault)
    shutil.copytree(original, dest)
    inputs = json.loads((dest / 'inputs.json').read_bytes())
    inputs['run_id'] = dest.name
    if fault.endswith('empty'):
        for name in ('selection', 'five_year_comparison', 'five_year_replicates'):
            path = dest / (name + '.parquet')
            pl.read_parquet(path).clear().write_parquet(path)
    path = dest / (table + '.parquet')
    frame = pl.read_parquet(path)
    if fault == 'extra':
        frame = frame.with_columns(pl.lit(1).alias('unexpected'))
    elif fault == 'reorder_empty':
        frame = frame.select(frame.columns[::-1])
    else:
        nested = frame.schema['full'].to_schema()
        nested['estimate'] = pl.Float32
        frame = frame.with_columns(pl.col('full').cast(pl.Struct(nested)))
    frame.write_parquet(path)
    ledger = (dest / 'selection.parquet').read_bytes()
    controls = json.loads(inputs['controls'])
    controls['selection.parquet'] = {'size': len(ledger), 'sha256': audit.digest(ledger)}
    inputs['controls'] = json.dumps(controls, sort_keys=True)
    inputs['controls_sha256'] = audit.digest(inputs['controls'].encode())
    target_io.write_json(dest / 'inputs.json', inputs)
    target_io.write_json(dest / 'outputs.json', target_io.inventory(dest, sorted(audit.MEMBERS)))

    def unexpected(*args, **kwargs):
        pytest.fail('malformed release reached annual evidence or observation reads')

    monkeypatch.setattr(audit, 'official_decisions', unexpected)
    result = audit.reconcile(
        root, dest.name, audit.digest((dest / 'outputs.json').read_bytes()), tmp_path / 'control'
    )
    assert result['discrepancies'] == {'invalid_input_or_structure': 1}
    assert (
        table + '.parquet' in result['examples'][0]['key']
        and 'schema' in result['examples'][0]['key']
    )
