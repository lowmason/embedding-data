import math
from unittest.mock import Mock

import polars as pl
import pytest

from embedding_data import stage13_acs_panels as panels
from embedding_data.stage13_selection import LEDGER

def test_empty_selection_has_stable_public_schema(tmp_path):
    paths = panels.estimate_panels(
        pl.LazyFrame(), pl.LazyFrame(schema=LEDGER), {'sample_id': 'us2024c'}, tmp_path
    )
    for name in ('five_year_comparison', 'five_year_replicates'):
        result = pl.read_parquet(paths[name])
        assert result.is_empty()
        assert set(panels.KEY) <= set(result.columns)
    assert result.schema['replicate'] == pl.UInt16


def test_paired_uncertainty_uses_common_signed_replicates():
    full = [5 / 9, 1.0, *([5 / 9] * 79)]
    recent = [3 / 4, 1.0, *([3 / 4] * 79)]
    differences, se, missing = panels._paired(full, recent)
    assert differences[0] == pytest.approx(-7 / 36)
    assert se == pytest.approx(math.sqrt(4 / 80) * 7 / 36)
    assert missing == []
    recent[-1] = None
    differences, se, missing = panels._paired(full, recent)
    assert se is None and differences[-1] is None and missing == [80]


@pytest.mark.parametrize('zero_last', [False, True])
def test_profile_domain_and_signed_pair(tmp_path, zero_last, monkeypatch):
    lookup = tmp_path / 'codes.parquet'
    pl.DataFrame(
        {'system': ['naics'], 'code_lookup_id': ['x'], 'mapping_status': ['native']}
    ).write_parquet(lookup)
    unit = 'feature:acs_industry_category:x'
    weights = [2, 1, 2, 3, 1]
    source = pl.LazyFrame(
        {
            'MULTYEAR': list(panels.YEARS),
            'YEAR': [2024] * 5,
            'SAMPLE': [202403] * 5,
            'industry_code_lookup_id': ['x'] * 5,
            'INDNAICS': ['431'] * 5,
            'EMPSTATD': [10] * 5,
            'flag_source_industry_recoded': [True] * 3 + [False] * 2,
            'QEMPSTAT': [0] * 5,
            'QIND': [0] * 5,
            'QSEX': [0] * 5,
            'SEX': [2, 2, 1, 1, 2],
            'PERWT': weights,
            **{f'REPWTP{i}': weights if i != 1 else [-1, 1, 2, 4, 0] for i in panels.IDS},
        }
    )
    if zero_last:
        source = source.with_columns(
            REPWTP80=pl.when(pl.col('MULTYEAR') >= 2023).then(0).otherwise(pl.col('PERWT'))
        )
    key = dict(
        annual_run_id='annual',
        family='worker_profile',
        frame='native',
        value=0.234,
        source='acs',
        unit_a_type='acs_industry_category',
        unit_a=unit,
        unit_b_type='acs_sex',
        unit_b='feature:acs_sex:1',
        measure='share',
        universe='civilian_employed:sensitivity',
    )
    rules = {
        'fields': {
            'SEX': {
                'applicability_field': 'SEX',
                'flags': ['QSEX'],
                'categories': {'1': 'A', '2': 'B'},
                'sentinels': {},
            }
        },
        'flags': {f: {'statuses': {'0': 'nonallocation'}} for f in ('QSEX', 'QEMPSTAT', 'QIND')},
    }
    ledger = pl.DataFrame(
        [
            key,
            {**key, 'universe': 'civilian_employed:strict'},
            {**key, 'unit_b': 'feature:acs_sex:3'},
            {**key, 'unit_a': 'absent'},
            *[{**key, 'unit_b': f'feature:acs_sex:extra-{i}'} for i in range(128)],
        ],
        schema=LEDGER,
    )
    counted = Mock(wraps=panels.profiles._membership)
    monkeypatch.setattr(panels.profiles, '_membership', counted)
    paths = panels.estimate_panels(
        source,
        ledger.lazy(),
        dict(sample_id='us2024c', registry_paths={'acs_code_lookup': lookup}, profile_rules=rules),
        tmp_path,
    )
    result = pl.read_parquet(paths['five_year_comparison'])
    sel = result.filter(unit_a=unit, unit_b=key['unit_b'], universe=key['universe']).row(
        0, named=True
    )
    assert sel['full']['estimate'] == pytest.approx(5 / 9)
    assert sel['recent']['estimate'] == pytest.approx(3 / 4)
    if zero_last:
        assert sel['paired_se'] is None and sel['undefined_paired_replicates'] == [80]
        last = (
            pl.read_parquet(paths['five_year_replicates'])
            .filter(unit_a=unit, unit_b=key['unit_b'], universe=key['universe'], replicate=80)
            .row(0, named=True)
        )
        assert last['full']['estimate'] == pytest.approx(2 / 5)
        assert last['recent']['estimate'] is None
        assert last['paired_reason'] == 'recent:zero_denominator'
    else:
        assert sel['paired_se'] == pytest.approx(math.sqrt(0.05) * 7 / 36)
    assert sel['value'] == 0.234 and sel['full']['denominator_weight_sum_exact'] == '9'
    assert 'flag_source_industry_recoded' in sel['full']['flags']
    strict = result.filter(universe='civilian_employed:strict').row(0, named=True)
    assert strict['full']['component_years'] == [2023, 2024]
    assert strict['no_additional_component_support']
    assert result.filter(unit_b='feature:acs_sex:3')['full'][0]['estimate'] == 0
    assert result.filter(unit_a='absent')['full'][0]['estimate'] is None
    assert pl.read_parquet(paths['five_year_replicates']).height == ledger.height * 80
    assert counted.call_count == 4  # two policies, two panels, regardless of output chunking


@pytest.mark.parametrize('canonical', [False, True])
def test_stage9_parity_with_annual_members_and_unselected_category(
    tmp_path, canonical, monkeypatch
):
    from acs_target_fixtures import membership_frame, membership_rules, membership_units

    from embedding_data.acs_target_contract import PRODUCTS
    from embedding_data.acs_target_estimation import aggregate_native, estimate
    from embedding_data.acs_target_membership import family_rows

    prod = next(
        p
        for p in PRODUCTS
        if p.family == 'staffing_pattern'
        and p.view == 'observed'
        and p.evidence_policy == 'sensitivity'
        and p.base_universe == 'civilian_employed'
        and p.years == (2023, 2024)
    )
    records = [
        {
            'source_row': i,
            'occupation_code_lookup_id': 'occupation-' + b,
            'QOCC': '4' if b == 'b' else '0',
            'occupation_flag_partial': b == 'a',
            'acs_component_year': year,
            'acs_sample_id': f'us{year}a',
        }
        for i, (year, b) in enumerate([(2023, 'a'), (2023, 'b'), (2024, 'b')])
    ]
    annual = membership_frame(records).with_columns(
        YEAR=pl.col('acs_component_year').cast(pl.Int64)
    )
    units = membership_units()
    second = units.filter(unit_type='acs_occupation_category').with_columns(
        pl.lit('occupation-b').alias('code_code_lookup_id'),
        pl.lit('feature:acs_occupation_category:occupation-b').alias('unit'),
    )
    units = pl.concat([units, second])
    annual = annual.with_columns(
        occupation_canonical_scalar_node_id=pl.when(pl.col('source_row') == 2)
        .then(pl.lit('unsupported'))
        .otherwise(pl.col('occupation_code_lookup_id'))
    )
    annual = annual.with_columns(
        REPWTP7=pl.when(pl.col('source_row') == 0)
        .then(pl.col('PERWT') * 2)
        .otherwise(pl.col('PERWT'))
    )
    historical_rows = family_rows(annual, prod, membership_rules(), units)
    nodes = {}
    if canonical:
        from embedding_data.acs_target_projection import canonical_rows

        systems = {
            'naics': (2022, 'national_industry', ['node:industry-a']),
            'soc': (2018, 'detailed', ['occupation-a', 'occupation-b']),
        }
        tables = {}
        for system, (vintage, level, ids) in systems.items():
            tables[system] = pl.DataFrame({'node_id': ids}).with_columns(
                system=pl.lit(system), vintage=pl.lit(vintage), level=pl.lit(level)
            )
            nodes[system] = tmp_path / (system + '.parquet')
            tables[system].write_parquet(nodes[system])
        historical_rows = canonical_rows(historical_rows, tables)
        prod = historical_rows.product
    historical = estimate(aggregate_native(historical_rows))
    selected = (
        historical['targets']
        .filter(pl.col('unit_b').str.ends_with('occupation-a'), measure='forward_share')
        .collect()
        .row(0, named=True)
    )
    row = {**selected, 'product_id': prod.product_id, 'view': prod.view, 'annual_run_id': 'stage9'}
    codes = tmp_path / 'codes.parquet'
    pl.DataFrame(
        {
            'system': ['naics', 'soc', 'soc'],
            'mapping_status': ['mapped'] * 3,
            'code_lookup_id': ['industry-a', 'occupation-a', 'occupation-b'],
        }
    ).write_parquet(codes)
    areas = tmp_path / 'areas.parquet'
    pl.DataFrame(
        schema={
            'area_type': pl.String,
            'area_code': pl.String,
            'state_fips': pl.String,
            'factor_key': pl.String,
            'area_status': pl.String,
            'sample_id': pl.String,
        }
    ).write_parquet(areas)
    five = annual.with_columns(
        MULTYEAR=pl.col('YEAR'),
        YEAR=pl.lit(2024),
        SAMPLE=pl.lit(202403),
        SEX=pl.when(pl.col('source_row') == 0).then(1).otherwise(2),
        QSEX=pl.lit('0'),
        acs_sample_id=pl.lit('us2024c'),
    )
    counted = Mock(wraps=panels._native_members)
    monkeypatch.setattr(panels, '_native_members', counted)
    slots = [row, *[{**row, 'unit_b': row['unit_b'] + f'-extra-{i}'} for i in range(128)]]
    profile = {
        **row,
        'product_id': None,
        'family': 'worker_profile',
        'frame': 'native',
        'view': None,
        'unit_a_type': 'acs_industry_category',
        'unit_a': 'feature:acs_industry_category:industry-a',
        'unit_b_type': 'acs_sex',
        'unit_b': 'feature:acs_sex:1',
        'measure': 'share',
    }
    slots.append({**row, 'measure': 'annual_average_total'})
    slots.extend(
        [profile, {**row, 'unit_a': '00-missing-origin'}, {**row, 'unit_b': '00-missing-endpoint'}]
    )
    profile_rules = {
        'fields': {
            'SEX': {
                'applicability_field': 'SEX',
                'flags': ['QSEX'],
                'categories': {'1': 'one', '2': 'two'},
                'sentinels': {},
            }
        },
        'flags': {f: {'statuses': {'0': 'nonallocation'}} for f in ('QSEX', 'QEMPSTAT', 'QIND')},
    }
    paths = panels.estimate_panels(
        five,
        pl.DataFrame(slots, schema=LEDGER).lazy(),
        {
            'sample_id': 'us2024c',
            'flag_rules': membership_rules(),
            'node_paths': nodes,
            'annual_average_weights': {
                prod.product_id: dict.fromkeys(
                    ('reference', 'annual_core', 'all_components', 'recent_components'),
                    'synthetic delivered-weight interpretation',
                )
            },
            'profile_rules': profile_rules,
            'registry_paths': {'acs_code_lookup': codes, 'acs_area_lookup': areas},
        },
        tmp_path,
    )
    table = pl.read_parquet(paths['five_year_comparison'])
    assert table.filter(family='worker_profile')['full'][0]['estimate'] == pytest.approx(1 / 3)
    assert table.filter(unit_a='00-missing-origin')['full'][0]['estimate'] is None
    actual = table.filter(
        family='staffing_pattern',
        unit_a=row['unit_a'],
        unit_b=row['unit_b'],
        measure='forward_share',
    ).row(0, named=True)
    absent = table.filter(
        (pl.col('family') == 'staffing_pattern') & (pl.col('unit_b') != row['unit_b'])
    )
    total = table.filter(measure='annual_average_total').row(0, named=True)
    assert 'occupation_flag_partial' in selected['flags']
    assert 'source_evidence_QOCC_allocated' not in selected['flags']
    for panel in ('full', 'recent'):
        assert actual[panel]['flags'] == selected['flags']
        assert total[panel]['estimate'] == actual[panel]['cell_mass']
        assert total[panel]['flags'] == selected['flags']
        assert all(
            f == ['size_gate_pending'] for f in absent[panel].struct.field('flags').to_list()
        )
    assert absent.height == 129
    assert absent['full'].struct.field('estimate').unique().to_list() == [0.0]
    assert (
        actual['full']['estimate']
        == selected['value']
        == pytest.approx(1 / 2 if canonical else 1 / 3)
    )
    assert actual['full']['se'] == selected['se']
    assert actual['full']['denominator_n_unweighted'] == (2 if canonical else 3)
    if canonical:
        assert actual['full']['native_coverage_n'] == 3
        assert actual['full']['components'][-1]['native_coverage_n'] == 1
    assert actual['recent']['se'] == actual['full']['se'] > 0
    assert actual['paired_se'] == 0
    assert counted.call_count == 2


@pytest.mark.parametrize(
    ('view', 'origin', 'factor'),
    [
        ('allocated_county', 'geography:2025:county:01001', 0.25),
        ('allocated_msa', 'geography:2023:cbsa:10000', 0.75),
    ],
)
@pytest.mark.parametrize('empty', [False, True])
def test_fractional_workplace_denominator(tmp_path, view, origin, factor, empty):
    from decimal import Decimal

    from acs_target_fixtures import membership_frame, membership_rules, projection_case

    case = projection_case()
    prod = case['county_product' if view == 'allocated_county' else 'msa_product']
    factors, counties = tmp_path / 'factors.parquet', tmp_path / 'counties.parquet'
    case['factors'].write_parquet(factors)
    case['counties'].write_parquet(counties)
    codes, areas = tmp_path / 'codes.parquet', tmp_path / 'areas.parquet'
    pl.DataFrame(
        {
            'system': ['naics', 'naics', 'soc'],
            'code_lookup_id': ['industry-a', 'industry-b', 'occupation-a'],
        }
    ).write_parquet(codes)
    area = case['factors'].select('area_type', 'state_fips', 'area_code', 'factor_key').unique()
    area.with_columns(sample_id=pl.lit('us2024c'), area_status=pl.lit('applicable')).write_parquet(
        areas
    )
    key = area.filter(state_fips='01')['factor_key'][0]
    source = membership_frame(
        [
            {
                'source_row': i,
                'industry_code_lookup_id': 'industry-' + code,
                'industry_flag_partial': code == 'b',
                'workplace_factor_key': key,
                'PERWT': Decimal(mass),
                'acs_component_year': year,
            }
            for i, (code, mass, year) in enumerate(
                [('a', '4', 2020), ('b', '6', 2023), ('a', '2', 2024)]
            )
        ]
    )
    source = source.with_columns(
        YEAR=pl.lit(2024), SAMPLE=pl.lit(202403), MULTYEAR=pl.col('acs_component_year')
    )
    row = dict(
        annual_run_id='historical',
        family='area_mix',
        source='acs',
        product_id=prod.product_id,
        view=view,
        unit_a_type='county' if view == 'allocated_county' else 'cbsa',
        unit_a=origin,
        unit_b_type='acs_industry_category',
        unit_b='feature:acs_industry_category:industry-a',
        universe=prod.base_universe + ':' + prod.evidence_policy,
        measure='forward_share',
    )
    if empty:
        source = source.limit(0)
    paths = panels.estimate_panels(
        source,
        pl.DataFrame([row], schema=LEDGER).lazy(),
        dict(
            sample_id='us2024c',
            flag_rules=membership_rules(),
            registry_paths={
                'acs_code_lookup': codes,
                'acs_area_lookup': areas,
                'puma_county_factors': factors,
                'county_reference': counties,
            },
        ),
        tmp_path,
    )
    actual = pl.read_parquet(paths['five_year_comparison']).row(0, named=True)
    if empty:
        assert actual['full']['estimate'] is None
        assert actual['paired_reason'] == 'full:zero_denominator,recent:zero_denominator'
        assert actual['undefined_paired_replicates'] == list(panels.IDS)
        return
    assert 'industry_flag_partial' not in actual['full']['flags']
    assert 'size_gate_pending' in actual['full']['flags']
    assert actual['full']['fractional_support_mass'] == 2 * factor
    assert actual['full']['denominator_fractional_support_mass'] == 3 * factor
    assert actual['full']['denominator_mass'] == 12 * factor
    assert actual['full']['cell_mass'] == 6 * factor
    assert actual['full']['estimate'] == 0.5
    assert actual['recent']['estimate'] == 0.25
    assert actual['full']['denominator_n_unweighted'] == 3
    assert actual['full']['cell_weight_sum_exact'] is None
    assert 'flag_fractional_split' in actual['full']['flags']


def test_signed_tied_quantile_matches_legacy_estimator(tmp_path, monkeypatch):
    from embedding_data import worker_profile_estimation as historical

    monkeypatch.setattr(historical, 'SOURCE_BATCH', 2)
    lookup = tmp_path / 'codes.parquet'
    pl.DataFrame(
        {'system': ['soc'], 'code_lookup_id': ['o'], 'mapping_status': ['mapped']}
    ).write_parquet(lookup)
    weights = [1] * 4
    unit = 'feature:acs_occupation_category:o'
    source = pl.LazyFrame(
        {
            'MULTYEAR': [2020, 2020, 2023, 2024],
            'YEAR': [2024] * 4,
            'SAMPLE': [202403] * 4,
            'occupation_code_lookup_id': ['o'] * 4,
            'OCCSOC': ['11'] * 4,
            'EMPSTATD': [10] * 4,
            'QEMPSTAT': [0] * 4,
            'QOCC': [0] * 4,
            'QUHRSWOR': [0] * 4,
            'UHRSWORK': [10, 10, 20, 30],
            'PERWT': weights,
            **{f'REPWTP{i}': [5, -4, 2, 1] if i == 1 else weights for i in panels.IDS},
        }
    )
    row = dict(
        annual_run_id='annual',
        source='acs',
        family='worker_profile',
        frame='native',
        unit_a_type='acs_occupation_category',
        unit_a=unit,
        unit_b_type='acs_uhrswork',
        unit_b='feature:acs_uhrswork:distribution',
        measure='quantile_50',
        universe='civilian_employed:strict',
    )
    rules = {
        'fields': {
            'UHRSWORK': {
                'applicability_field': 'UHRSWORK',
                'flags': ['QUHRSWOR'],
                'categories': {},
                'sentinels': {},
            }
        },
        'flags': {
            f: {'statuses': {'0': 'nonallocation'}} for f in ('QEMPSTAT', 'QOCC', 'QUHRSWOR')
        },
    }
    paths = panels.estimate_panels(
        source,
        pl.DataFrame([row], schema=LEDGER).lazy(),
        dict(sample_id='us2024c', registry_paths={'acs_code_lookup': lookup}, profile_rules=rules),
        tmp_path,
    )
    actual = pl.read_parquet(paths['five_year_comparison']).row(0, named=True)
    assert actual['full']['estimate'] == 10
    assert actual['recent']['estimate'] == 20
    assert actual['paired_se'] == pytest.approx(math.sqrt(5))
    assert actual['full']['components'][0]['n_unweighted'] == 2
    reps = pl.read_parquet(paths['five_year_replicates'])
    assert reps['full'][0]['estimate'] == reps['recent'][0]['estimate'] == 20
    assert reps['full'][0]['cell_weight_sum_exact'] is None
    meta = dict(
        unit_a_type=row['unit_a_type'],
        axis='occupation',
        base_universe='civilian_employed',
        policy='strict',
        feature='acs_uhrswork',
        kind='quantile',
    )
    eligible = source.filter(pl.col('MULTYEAR') >= 2023).select(
        *[pl.lit(v).alias(k) for k, v in meta.items()],
        pl.lit(unit).alias('unit_a'),
        pl.col('MULTYEAR').cast(pl.String).alias('component'),
        pl.col('UHRSWORK').alias('value'),
        pl.col('PERWT').alias('point'),
        *[pl.col(f'REPWTP{i}').alias(f'rep_{i}') for i in panels.IDS],
    )
    legacy = historical.write_distributions(eligible, design='acs', scratch=tmp_path / 'legacy')
    target = pl.read_parquet(legacy['targets']).filter(measure='quantile_50').row(0, named=True)
    assert actual['recent']['estimate'] == target['value']
    assert actual['recent']['se'] == target['se']


@pytest.mark.parametrize(
    ('family', 'dimension'),
    [
        ('staffing_pattern', 'industry_occupation'),
        ('area_mix', 'industry'),
        ('area_mix', 'occupation'),
        ('commuting_flow', 'flow'),
        ('migration_flow', 'flow'),
    ],
)
@pytest.mark.parametrize('policy', ['strict', 'sensitivity'])
def test_recode_gates_use_only_selected_roles_and_retain_legacy_membership(
    family, dimension, policy
):
    from acs_target_fixtures import membership_frame, membership_rules, membership_units

    from embedding_data.acs_target_contract import PRODUCTS
    from embedding_data.acs_target_membership import FAMILY_INPUTS, family_rows

    prod = next(
        p
        for p in PRODUCTS
        if (p.family, p.dimension, p.view, p.evidence_policy)
        == (family, dimension, 'observed', policy)
    )
    year = prod.years[-1]
    edits = [
        {},
        {'flag_source_industry_recoded': True},
        {'workplace_flag_source_geography_recoded': True},
        {'migration_flag_source_geography_recoded': True},
        {'residence_flag_source_geography_recoded': True},
        {'TRANWORK': 80},
        {'MIGRATE1': 1},
        {'EMPSTATD': 12},
        {'CLASSWKRD': 14},
        {'QOCC': '4'},
        {'INDNAICS': None},
        {'workplace_area_status': 'territory'},
    ]
    source = membership_frame([{'source_row': i, **edit} for i, edit in enumerate(edits)])
    rules, units = membership_rules(), membership_units()
    annual = family_rows(source, prod, rules, units).members.collect()
    dims, roles = FAMILY_INPUTS[family, dimension]
    reject = (['flag_source_industry_recoded'] if 'industry' in dims else []) + [
        r + '_flag_source_geography_recoded' for r in roles
    ]
    expected = (
        annual.filter(~pl.any_horizontal(pl.col(k) for k in reject))
        if policy == 'strict'
        else annual
    )
    five = source.with_columns(MULTYEAR=pl.lit(year), acs_sample_id=pl.lit('us2024c'))
    actual = panels._native_members(five, prod, rules, units).collect()
    cols = ['source_row', 'unit_a_type', 'unit_a', 'unit_b_type', 'unit_b', 'flags']
    assert actual.select(cols).rows() == expected.select(cols).rows()


@pytest.fixture
def lookup_people(tmp_path):
    from acs_target_fixtures import membership_frame

    records = [
        {'source_row': i, 'industry_code_lookup_id': code, 'workplace_factor_key': area}
        for i, (code, area) in enumerate(
            [
                ('industry-a', 'work_migration:01100'),
                ('unknown', None),
                (None, 'unknown'),
                ('industry-a', 'work_migration:01100'),
            ]
        )
    ]
    path = tmp_path / 'people.parquet'
    membership_frame(records).with_columns(MULTYEAR=pl.lit(2023)).sink_parquet(path)
    return pl.scan_parquet(path)


def _assert_streaming_lookups(frame, count):
    plan = frame.show_graph(plan_stage='physical', engine='streaming', raw_output=True, show=False)
    assert 'in-memory-join' not in plan
    assert plan.count('equi-join') >= count


def test_evidence_registry_joins_stream_and_preserve_typed_rows(lookup_people):
    from acs_target_fixtures import membership_rules, membership_units

    rules, units = membership_rules(), membership_units()
    expected = panels.membership._evidence(
        panels.membership._attach_units(lookup_people, units),
        rules,
        lookup_people.collect_schema(),
        panels._usable_codes(),
    ).collect()
    frame = panels._with_evidence(lookup_people, rules, units)
    result = frame.collect(engine='streaming')
    assert result.schema == expected.schema and result.equals(expected)
    assert result['source_row'].to_list() == [0, 1, 2, 3]
    assert result['workplace_unit'].to_list()[1:3] == [None, None]
    _assert_streaming_lookups(frame, 5)


def test_evidence_rejects_duplicate_area_registry(lookup_people):
    from acs_target_fixtures import membership_rules, membership_units

    units = membership_units()
    duplicate = units.filter(unit_type='work_migration_puma')
    with pytest.raises(ValueError, match='duplicate ACS lookup keys'):
        panels._with_evidence(lookup_people, membership_rules(), pl.concat([units, duplicate]))


def test_profile_registry_streams_with_selected_origin_inner_semantics(
    tmp_path, monkeypatch, lookup_people
):
    unit = 'feature:acs_industry_category:industry-a'
    codes = pl.DataFrame(
        {
            'system': ['naics', 'naics'],
            'code_lookup_id': ['industry-a', 'unused'],
            'mapping_status': ['mapped', 'mapped'],
        }
    )
    path = tmp_path / 'codes.parquet'
    codes.write_parquet(path)
    scope = pl.LazyFrame(
        {
            'unit_a_type': ['acs_industry_category'],
            'unit_a': [unit],
            'universe': ['civilian_employed:sensitivity'],
            'unit_b_type': ['acs_sex'],
        }
    )
    meta = dict(
        registry_paths={'acs_code_lookup': path}, profile_rules={'flags': {}, 'fields': {}}
    )
    captured = []

    class AtMembership(Exception):
        pass

    def capture(domain, *args):
        captured.append(domain)
        raise AtMembership

    monkeypatch.setattr(panels.profiles, '_membership', capture)
    with pytest.raises(AtMembership):
        next(panels._profile(lookup_people, scope, meta, (2023,), tmp_path))
    (frame,) = captured
    lookup = codes.select(
        pl.col('code_lookup_id').alias('industry_code_lookup_id'),
        pl.col('mapping_status').alias('industry_mapping'),
    ).with_columns(industry_unit=pl.Series([unit, 'feature:acs_industry_category:unused']))
    expected = (
        lookup_people.join(
            lookup.lazy(),
            on='industry_code_lookup_id',
            how='inner',
            validate='m:1',
            maintain_order='left',
        )
        .filter(industry_unit=unit)
        .with_columns(period=pl.col('MULTYEAR').cast(pl.String))
        .collect()
    )
    actual = frame.collect(engine='streaming')
    assert actual['source_row'].to_list() == [0, 3]
    assert actual.schema == expected.schema and actual.equals(expected)
    _assert_streaming_lookups(frame, 1)
    pl.concat([codes, codes.tail(1)]).write_parquet(path)
    with pytest.raises(ValueError, match='duplicate ACS lookup keys'):
        next(panels._profile(lookup_people, scope, meta, (2023,), tmp_path))


def test_absent_canonical_origin_retains_zero_coverage_and_all_draws(
    lookup_people, tmp_path, capfd
):
    from acs_target_fixtures import membership_rules

    from embedding_data.acs_target_contract import PRODUCTS

    product = next(
        p
        for p in PRODUCTS
        if p.family == 'staffing_pattern'
        and p.view == 'canonical'
        and p.evidence_policy == 'strict'
    )
    codes, areas = tmp_path / 'codes.parquet', tmp_path / 'areas.parquet'
    pl.DataFrame(
        {'system': ['naics', 'soc'], 'code_lookup_id': ['industry-a', 'occupation-a']}
    ).write_parquet(codes)
    pl.DataFrame(
        schema={
            k: pl.String
            for k in (
                'area_type',
                'state_fips',
                'area_code',
                'factor_key',
                'area_status',
                'sample_id',
            )
        }
    ).write_parquet(areas)
    nodes = {}
    for system, vintage, level in [
        ('naics', 2022, 'national_industry'),
        ('soc', 2018, 'detailed'),
    ]:
        nodes[system] = tmp_path / (system + '.parquet')
        pl.DataFrame(
            {'node_id': ['requested'], 'system': [system], 'vintage': [vintage], 'level': [level]}
        ).write_parquet(nodes[system])
    row = dict(
        annual_run_id='annual',
        product_id=product.product_id,
        source='acs',
        family=product.family,
        view=product.view,
        unit_a_type='naics_national_industry',
        unit_a='requested',
        unit_b_type='soc_detailed',
        unit_b='requested',
        universe=product.base_universe + ':strict',
        measure='forward_share',
    )
    paths = panels.estimate_panels(
        lookup_people.with_columns(YEAR=pl.lit(2024), SAMPLE=pl.lit(202403)),
        pl.DataFrame([row], schema=LEDGER).lazy(),
        dict(
            sample_id='us2024c',
            flag_rules=membership_rules(),
            node_paths=nodes,
            registry_paths={'acs_code_lookup': codes, 'acs_area_lookup': areas},
        ),
        tmp_path,
    )
    actual = pl.read_parquet(paths['five_year_comparison']).row(0, named=True)
    for side in ('full', 'recent'):
        assert actual[side]['estimate'] is None and actual[side]['reason'] == 'zero_denominator'
        assert actual[side]['native_coverage_n'] == actual[side]['native_coverage_mass'] == 0
        assert all(c['native_coverage_n'] == 0 for c in actual[side]['components'])
    draws = pl.read_parquet(paths['five_year_replicates'])
    assert draws['replicate'].to_list() == list(panels.IDS)
    assert draws['paired_difference'].null_count() == 80
    assert 'panicked' not in capfd.readouterr().err
