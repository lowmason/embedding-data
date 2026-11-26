'''Bounded report summaries keep the old ordered float sums and exact native sums bit for bit.'''

import json
import random
import struct
from unittest.mock import patch

import polars as pl
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from embedding_data import acs_target_bundle as bundle
from embedding_data.acs_target_contract import REPLICATE_SCHEMA, RESIDUAL_SCHEMA, SUPPORT_SCHEMA

REPORT_MASS_KEYS = bundle.REPORT_MASS_KEYS
REPORT_UNIT_ORDER = bundle.REPORT_UNIT_ORDER
RESIDUAL_KEYS = ['product_id', 'component_year', 'replicate', 'residual_type']
RESIDUAL_ORDER = ['workplace_unit_type', 'workplace_unit', 'code_unit_type', 'code_unit']


# Oracle: verbatim copy of acs_target_bundle._public_mass_summaries at c20b3d8, before the
# bounded rewrite. It sorts and windows the whole filtered table in memory.
def old_public_mass_summaries(tables):
    support = tables['target_support'].lazy().filter(
        pl.col('family').eq('area_mix') & pl.col('measure').eq('annual_average_total')
        & pl.col('record_kind').eq('cell')).with_columns(
            pl.lit(0, dtype=pl.UInt8).alias('replicate'),
            pl.col('cell_mass').alias('_mass'), pl.col('cell_weight_sum_exact').alias('_exact'))
    replicates = (tables['replicate_estimates'].lazy().filter(
        pl.col('family').eq('area_mix') & pl.col('measure').eq('annual_average_total'))
        .with_columns(pl.lit(0, dtype=pl.Int64).alias('component_year'),
            pl.col('numerator').alias('_mass'), pl.col('numerator_sum_exact').alias('_exact')))
    columns = [*REPORT_MASS_KEYS, *REPORT_UNIT_ORDER, 'pool_divisor', '_mass', '_exact']
    public = pl.concat([support.select(columns), replicates.select(columns)])
    native = public.filter(pl.col('view').eq('observed'))
    scale = native.select(pl.col('_exact').str.split('.').list.get(1, null_on_oob=True)
                          .str.len_chars().max()).collect().item() or 0
    native = native.group_by(REPORT_MASS_KEYS).agg(
        pl.col('_exact').cast(pl.Decimal(38, scale)).sum().alias('_raw'),
        pl.col('pool_divisor').first()).with_columns(
            (pl.col('_raw').cast(pl.Float64) / pl.col('pool_divisor')).alias('mass'),
            pl.col('_raw').cast(pl.String).str.replace(r'(\.\d*?)0+$', '${1}')
            .str.replace(r'\.$', '').replace('-0', '0').alias('native_weight_sum_exact'))
    allocated = (public.filter(pl.col('view').is_in(['allocated_county', 'allocated_msa']))
        .sort([*REPORT_MASS_KEYS, *REPORT_UNIT_ORDER]).with_columns(
            pl.col('_mass').cum_sum().over(REPORT_MASS_KEYS, order_by=REPORT_UNIT_ORDER)
            .alias('_cumulative')).group_by(REPORT_MASS_KEYS).agg(
                pl.col('_cumulative').last().alias('mass')).with_columns(
                    pl.lit(None, dtype=pl.String).alias('native_weight_sum_exact')))
    columns = [*REPORT_MASS_KEYS, 'mass', 'native_weight_sum_exact']
    return pl.concat([native.select(columns), allocated.select(columns)]).sort(
        REPORT_MASS_KEYS).collect()


# Oracle: verbatim copy of the residual query inside acs_target_bundle._allocation_conservation
# at c20b3d8, before the bounded rewrite.
def old_residual_masses(tables):
    residual_keys = ['product_id', 'component_year', 'replicate', 'residual_type']
    residual_order = ['workplace_unit_type', 'workplace_unit', 'code_unit_type', 'code_unit']
    residuals = tables['allocation_residuals'].lazy().filter(
        pl.col('component_year').eq(0) | pl.col('replicate').eq(0)).sort(
            [*residual_keys, *residual_order]).with_columns(
                pl.col('weighted_mass').cum_sum().over(residual_keys, order_by=residual_order)
                .alias('_cumulative')).group_by(residual_keys).agg(
                    pl.col('_cumulative').last().alias('mass')).sort(residual_keys).collect()
    return residuals


def bits(value):
    # Distinguish -0.0 from 0.0 and compare NaN payloads, which == and equals() cannot.
    return ('f64', struct.pack('<d', value)) if isinstance(value, float) else value


def assert_bitwise_equal(actual, expected):
    assert actual.schema == expected.schema
    assert [tuple(map(bits, row)) for row in actual.iter_rows()] == [
        tuple(map(bits, row)) for row in expected.iter_rows()]


def support(rows):
    defaults = {'source': 'acs', 'family': 'area_mix', 'measure': 'annual_average_total',
                'record_kind': 'cell', 'pool_divisor': 2}
    return pl.from_dicts([defaults | row for row in rows], schema=SUPPORT_SCHEMA)


def replicates(rows):
    defaults = {'source': 'acs', 'family': 'area_mix', 'measure': 'annual_average_total',
                'pool_divisor': 2}
    return pl.from_dicts([defaults | row for row in rows], schema=REPLICATE_SCHEMA)


def residuals(rows):
    defaults = {'source': 'acs', 'family': 'area_mix', 'pool_divisor': 2}
    return pl.from_dicts([defaults | row for row in rows], schema=RESIDUAL_SCHEMA)


def public(support_rows=(), replicate_rows=()):
    return {'target_support': support(list(support_rows)),
            'replicate_estimates': replicates(list(replicate_rows))}


def unit(a, b, a_type='county', b_type='naics'):
    return {'unit_a_type': a_type, 'unit_a': a, 'unit_b_type': b_type, 'unit_b': b}


def assert_summaries_match(tables, budgets=(1, 2, 5, 10**9)):
    expected = old_public_mass_summaries(tables)
    for budget in budgets:
        for word_limit in (1, bundle._SORT_WORD_LIMIT):
            # The same budget also sizes the streamed native batches, down to one row.
            with (patch.object(bundle, '_REPORT_BATCH_ROWS', budget),
                  patch.object(bundle, '_NATIVE_BATCH_ROWS', budget),
                  patch.object(bundle, '_SORT_WORD_LIMIT', word_limit)):
                assert_bitwise_equal(bundle._public_mass_summaries(tables), expected)
    return expected


def assert_residuals_match(tables, budgets=(1, 2, 5, 10**9)):
    expected = old_residual_masses(tables)
    for budget in budgets:
        for word_limit in (1, bundle._SORT_WORD_LIMIT):
            with (patch.object(bundle, '_REPORT_BATCH_ROWS', budget),
                  patch.object(bundle, '_SORT_WORD_LIMIT', word_limit)):
                assert_bitwise_equal(bundle._residual_masses(tables), expected)
    return expected


def masses(frame):
    return {tuple(row[:4]): row[4] for row in frame.iter_rows()}


def test_allocated_sums_add_in_unit_order_not_input_order():
    # The same three masses give 1.0 or 0.0 depending on the unit order they are added in.
    rows = [
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2023,
         **unit('c3', 'i1'), 'cell_mass': 1.0},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2023,
         **unit('c1', 'i1'), 'cell_mass': 1e16},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2023,
         **unit('c2', 'i1'), 'cell_mass': -1e16},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2024,
         **unit('c3', 'i1'), 'cell_mass': -1e16},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2024,
         **unit('c2', 'i1'), 'cell_mass': 1e16},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2024,
         **unit('c1', 'i1'), 'cell_mass': 1.0},
    ]
    replicate_rows = [
        {'product_id': 'p', 'view': 'allocated_msa', 'replicate': 3,
         **unit('m1', 'i2', 'cbsa'), 'numerator': 1e16},
        {'product_id': 'p', 'view': 'allocated_msa', 'replicate': 3,
         **unit('m1', 'i1', 'cbsa'), 'numerator': 1.0},
        {'product_id': 'p', 'view': 'allocated_msa', 'replicate': 3,
         **unit('m2', 'i1', 'cbsa'), 'numerator': -1e16},
    ]
    expected = assert_summaries_match(public(rows, replicate_rows))
    assert masses(expected) == {
        ('p', 'allocated_county', 2023, 0): 1.0,
        ('p', 'allocated_county', 2024, 0): 0.0,
        ('p', 'allocated_msa', 0, 3): 0.0,
    }


def test_group_keys_shared_by_support_and_replicate_rows_merge_in_unit_order():
    # A replicate-0 row from replicate_estimates lands in the support full-sample group.
    support_rows = [
        {'product_id': 'p', 'view': 'allocated_msa', 'component_year': 0,
         **unit('m3', 'i1', 'cbsa'), 'cell_mass': -1e16},
        {'product_id': 'p', 'view': 'allocated_msa', 'component_year': 0,
         **unit('m1', 'i1', 'cbsa'), 'cell_mass': 1e16},
        {'product_id': 'q', 'view': 'observed', 'component_year': 0, **unit('x', 'i1'),
         'cell_weight_sum_exact': '1.5', 'pool_divisor': 1},
    ]
    replicate_rows = [
        {'product_id': 'p', 'view': 'allocated_msa', 'replicate': 0,
         **unit('m4', 'i1', 'cbsa'), 'numerator': 1.0},
        {'product_id': 'p', 'view': 'allocated_msa', 'replicate': 0,
         **unit('m2', 'i1', 'cbsa'), 'numerator': 1.0},
        {'product_id': 'q', 'view': 'observed', 'replicate': 0, **unit('y', 'i1'),
         'numerator_sum_exact': '2.25', 'pool_divisor': 2},
    ]
    expected = assert_summaries_match(public(support_rows, replicate_rows))
    rows = {tuple(row[:4]): row[4:] for row in expected.iter_rows()}
    # Unit order m1, m2, m3, m4: 1e16 + 1 is 1e16, minus 1e16 is 0, plus 1 is 1.
    assert rows[('p', 'allocated_msa', 0, 0)] == (1.0, None)
    # The first row in source order (support) supplies the pool divisor.
    assert rows[('q', 'observed', 0, 0)] == (3.75, '3.75')


def test_null_units_sort_first_and_a_null_last_mass_gives_null():
    rows = [
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit('c1', None, 'county', None), 'cell_mass': -1e16},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit(None, None, None, None), 'cell_mass': 1e16},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit('c1', 'i1'), 'cell_mass': 1.0},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit(None, 'i1', 'county'), 'cell_mass': None},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2023,
         **unit('c1', 'i1'), 'cell_mass': 2.0},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 2023,
         **unit('c2', 'i1'), 'cell_mass': None},
    ]
    expected = assert_summaries_match(public(rows))
    assert masses(expected) == {
        ('p', 'allocated_county', 0, 0): 1.0,
        ('p', 'allocated_county', 2023, 0): None,
    }


def test_single_rows_several_years_and_replicates_and_excluded_rows():
    support_rows = [
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': year,
         **unit('c1', 'i1'), 'cell_mass': float(year)} for year in (0, 2023, 2024)
    ] + [
        {'product_id': 'p', 'view': 'canonical', 'component_year': 0, **unit('c1', 'i1'),
         'cell_mass': 5.0},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit('c9', 'i1'), 'cell_mass': 7.0, 'record_kind': 'denominator'},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit('c8', 'i1'), 'cell_mass': 7.0, 'measure': 'forward_share'},
        {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
         **unit('c7', 'i1'), 'cell_mass': 7.0, 'family': 'staffing_pattern'},
    ]
    replicate_rows = [
        {'product_id': 'p', 'view': 'allocated_county', 'replicate': replicate,
         **unit('c1', 'i1'), 'numerator': float(replicate)} for replicate in (1, 2, 80)
    ] + [
        {'product_id': 'p', 'view': 'allocated_county', 'replicate': 4, **unit('c1', 'i1'),
         'numerator': 9.0, 'family': 'commuting_flow'},
    ]
    expected = assert_summaries_match(public(support_rows, replicate_rows))
    assert masses(expected) == {
        ('p', 'allocated_county', 0, 0): 0.0,
        ('p', 'allocated_county', 0, 1): 1.0,
        ('p', 'allocated_county', 0, 2): 2.0,
        ('p', 'allocated_county', 0, 80): 80.0,
        ('p', 'allocated_county', 2023, 0): 2023.0,
        ('p', 'allocated_county', 2024, 0): 2024.0,
    }


@pytest.mark.parametrize('tied, expected', [((1.0, -1e16), 0.0), ((-1e16, 1.0), 1.0)])
def test_equal_unit_tuples_add_in_input_order(tied, expected):
    # Validated tables have unique keys, so ties cannot occur there. The old code left their
    # order to an unstable sort, so this pins only the new, documented input order.
    rows = [{'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
             **unit('c1', 'i1'), 'cell_mass': mass} for mass in tied]
    rows.insert(1, {'product_id': 'p', 'view': 'allocated_county', 'component_year': 0,
                    **unit('c0', 'i1'), 'cell_mass': 1e16})
    for budget in (1, 10**9):
        with patch.object(bundle, '_REPORT_BATCH_ROWS', budget):
            assert masses(bundle._public_mass_summaries(public(rows))) == {
                ('p', 'allocated_county', 0, 0): expected}


def test_native_decimal_scale_comes_from_all_observed_rows():
    # One three-digit fraction anywhere sets the scale for every native group.
    support_rows = [
        {'product_id': 'p', 'view': 'observed', 'component_year': 2023, **unit('c1', 'i1'),
         'cell_weight_sum_exact': '0.1', 'pool_divisor': 2},
        {'product_id': 'p', 'view': 'observed', 'component_year': 2023, **unit('c2', 'i1'),
         'cell_weight_sum_exact': '0.2', 'pool_divisor': 1},
        {'product_id': 'p', 'view': 'observed', 'component_year': 2024, **unit('c1', 'i1'),
         'cell_weight_sum_exact': None},
        {'product_id': 'p', 'view': 'observed', 'component_year': 0, **unit('c1', 'i1'),
         'cell_weight_sum_exact': '-5'},
        {'product_id': 'p', 'view': 'observed', 'component_year': 0, **unit('c2', 'i1'),
         'cell_weight_sum_exact': '5'},
    ]
    replicate_rows = [
        {'product_id': 'p', 'view': 'observed', 'replicate': 1, **unit('c1', 'i1'),
         'numerator_sum_exact': '-1.125'},
        {'product_id': 'p', 'view': 'observed', 'replicate': 1, **unit('c2', 'i1'),
         'numerator_sum_exact': '0.125'},
        {'product_id': 'p', 'view': 'observed', 'replicate': 2, **unit('c1', 'i1'),
         'numerator_sum_exact': '10'},
    ]
    expected = assert_summaries_match(public(support_rows, replicate_rows))
    rows = {tuple(row[:4]): row[4:] for row in expected.iter_rows()}
    assert rows == {
        ('p', 'observed', 0, 0): (0.0, '0'),
        ('p', 'observed', 0, 1): (-0.5, '-1'),
        ('p', 'observed', 0, 2): (5.0, '10'),
        # Exact Decimal 0.300, then Float64, then the first row's pool divisor 2.
        ('p', 'observed', 2023, 0): (0.3 / 2, '0.3'),
        ('p', 'observed', 2024, 0): (0.0, '0'),
    }


def test_empty_tables_keep_the_old_schemas():
    assert assert_summaries_match(public()).height == 0
    assert assert_residuals_match({'allocation_residuals': residuals([])}).height == 0


def test_residual_sums_add_in_unit_order_and_keep_the_filter():
    def row(product, year, replicate, kind, work, code, mass, **extra):
        return {'product_id': product, 'component_year': year, 'replicate': replicate,
                'residual_type': kind, 'workplace_unit_type': 'work_migration_puma',
                'workplace_unit': work, 'code_unit_type': 'naics', 'code_unit': code,
                'weighted_mass': mass, **extra}

    rows = [
        row('m', 0, 0, 'micropolitan', 'w2', 'i1', -1e16),
        row('m', 0, 0, 'micropolitan', 'w1', 'i2', 1.0),
        row('m', 0, 0, 'micropolitan', 'w1', 'i1', 1e16),
        row('m', 0, 7, 'no_cbsa', 'w1', 'i1', 4.0),
        row('m', 2023, 0, 'no_cbsa', None, 'i1', 2.0, workplace_unit_type=None),
        row('m', 2023, 0, 'no_cbsa', 'w1', None, 3.0, code_unit_type=None),
        row('m', 2023, 5, 'no_cbsa', 'w1', 'i1', 99.0),
    ]
    expected = assert_residuals_match({'allocation_residuals': residuals(rows)})
    assert masses(expected) == {
        ('m', 0, 0, 'micropolitan'): 0.0,
        ('m', 0, 7, 'no_cbsa'): 4.0,
        ('m', 2023, 0, 'no_cbsa'): 5.0,
    }


MASSES = [1e16, -1e16, 1.0, 0.5, -0.0, 3.0, 1e-3, None, float('nan')]
EXACT = ['1', '-2', '0.5', '1.25', '-0.125', '10.000', '0', '-0', None]
UNIT_A_TYPES = [None, 'county', 'cbsa']
UNIT_A = [None, 'c1', 'c2', 'c3', 'C', 'é', '']
UNIT_B_TYPES = [None, 'naics']
UNIT_B = [None, 'i1', 'i2']
NOISE = [None, None, None, ('family', 'staffing_pattern'), ('measure', 'forward_share'),
         ('record_kind', 'denominator')]


@st.composite
def public_tables(draw):
    support_rows, replicate_rows, seen = [], [], set()
    for _ in range(draw(st.integers(0, 40))):
        product = draw(st.sampled_from(['p', 'q', None]))
        view = draw(st.sampled_from(['observed', 'allocated_county', 'allocated_msa',
                                     'canonical']))
        units = (draw(st.sampled_from(UNIT_A_TYPES)), draw(st.sampled_from(UNIT_A)),
                 draw(st.sampled_from(UNIT_B_TYPES)), draw(st.sampled_from(UNIT_B)))
        from_support = draw(st.booleans())
        year = draw(st.sampled_from([0, 2023, 2024])) if from_support else 0
        replicate = 0 if from_support else draw(st.sampled_from([0, 1, 2, 80]))
        # Distinct unit tuples within a group: the old code leaves tie order unspecified.
        if (product, view, year, replicate, units) in seen:
            continue
        seen.add((product, view, year, replicate, units))
        values = {'product_id': product, 'view': view,
                  **dict(zip(REPORT_UNIT_ORDER, units, strict=True)),
                  'pool_divisor': draw(st.sampled_from([1, 2]))}
        mass, exact = draw(st.sampled_from(MASSES)), draw(st.sampled_from(EXACT))
        noise = draw(st.sampled_from(NOISE))
        if from_support:
            values |= {'component_year': year, 'cell_mass': mass,
                       'cell_weight_sum_exact': exact}
            support_rows.append(values | dict([noise] if noise else []))
        else:
            values |= {'replicate': replicate, 'numerator': mass, 'numerator_sum_exact': exact}
            if noise and noise[0] != 'record_kind':
                values |= dict([noise])
            replicate_rows.append(values)
    return public(support_rows, replicate_rows)


@settings(deadline=None, max_examples=40)
@given(tables=public_tables())
def test_random_public_tables_match_the_old_pipeline(tables):
    assert_summaries_match(tables, budgets=(1, 3, 10**9))


@st.composite
def residual_tables(draw):
    rows, seen = [], set()
    for _ in range(draw(st.integers(0, 40))):
        keys = (draw(st.sampled_from(['m', 'n', None])), draw(st.sampled_from([0, 2023])),
                draw(st.sampled_from([0, 1, 7])),
                draw(st.sampled_from(['micropolitan', 'no_cbsa', None])))
        units = (draw(st.sampled_from([None, 'work_migration_puma'])),
                 draw(st.sampled_from([None, 'w1', 'w2', 'w3'])),
                 draw(st.sampled_from([None, 'naics'])),
                 draw(st.sampled_from([None, 'i1', 'i2'])))
        if keys + units in seen:
            continue
        seen.add(keys + units)
        rows.append({**dict(zip(RESIDUAL_KEYS, keys, strict=True)),
                     **dict(zip(RESIDUAL_ORDER, units, strict=True)),
                     'weighted_mass': draw(st.sampled_from(MASSES))})
    return {'allocation_residuals': residuals(rows)}


@settings(deadline=None, max_examples=40)
@given(tables=residual_tables())
def test_random_residual_tables_match_the_old_pipeline(tables):
    assert_residuals_match(tables, budgets=(1, 3, 10**9))


def conservation_frames():
    from acs_target_fixtures import projection_case

    from embedding_data.acs_target_estimation import estimate
    from embedding_data.acs_target_projection import allocate_area_mix

    fixture = projection_case()
    estimates = [estimate(fixture['native'])]
    residual_rows = None
    for key in ('county_product', 'msa_product'):
        allocated, output = allocate_area_mix(fixture['native'], fixture['factors'],
                                               fixture['counties'], fixture[key])
        estimates.append(estimate(allocated))
        if key == 'msa_product':
            residual_rows = output.collect()
    return {'target_support': pl.concat([item['support'].collect() for item in estimates]),
            'replicate_estimates': pl.concat(
                [item['replicates'].collect() for item in estimates]),
            'allocation_residuals': residual_rows}


def test_conservation_report_is_unchanged(monkeypatch):
    frames = conservation_frames()
    with monkeypatch.context() as old:
        old.setattr(bundle, '_public_mass_summaries', old_public_mass_summaries)
        old.setattr(bundle, '_residual_masses', old_residual_masses)
        expected = bundle._allocation_conservation(frames)
    for budget in (1, 10**9):
        with patch.object(bundle, '_REPORT_BATCH_ROWS', budget):
            actual = bundle._allocation_conservation(frames)
        assert json.dumps(actual, sort_keys=True, allow_nan=False) == json.dumps(
            expected, sort_keys=True, allow_nan=False)
    assert expected['serialized_check_count'] == 166


def large_residuals(seed=11):
    '''600 shuffled filtered rows in 12 groups of 50, plus 100 rows the filter drops.'''
    generator = random.Random(seed)
    rows = []
    for product in ('m0', 'm1'):
        for year, replicate in ((0, 0), (0, 9), (2023, 0), (2024, 3)):
            for kind in ('micropolitan', 'no_cbsa'):
                for index in range(50 if year == 0 or replicate == 0 else 25):
                    rows.append({'product_id': product, 'component_year': year,
                                 'replicate': replicate, 'residual_type': kind,
                                 'workplace_unit_type': 'work_migration_puma',
                                 'workplace_unit': f'w{index % 10}', 'code_unit_type': 'naics',
                                 'code_unit': f'i{index // 10}',
                                 'weighted_mass': generator.choice([1e16, -1e16, 1.0, 0.25])})
    generator.shuffle(rows)
    return {'allocation_residuals': residuals(rows)}


def large_tables(seed=7):
    '''1,920 shuffled rows: 40 allocated and 8 native groups of 40 rows each.'''
    generator = random.Random(seed)
    support_rows, replicate_rows = [], []
    for product in ('p0', 'p1', 'p2', 'p3'):
        for view in ('allocated_county', 'allocated_msa', 'observed'):
            for replicate in ((0, 1, 2, 3, 4) if view != 'observed' else (0, 1)):
                for index in range(40):
                    units = unit(f'c{index % 20:02d}', f'i{index // 20}')
                    mass = generator.choice([1e16, -1e16, 1.0, 0.25])
                    exact = generator.choice(['1', '0.5', '-2.25'])
                    if replicate == 0:
                        support_rows.append({'product_id': product, 'view': view,
                                             'component_year': 0, **units, 'cell_mass': mass,
                                             'cell_weight_sum_exact': exact})
                    else:
                        replicate_rows.append({'product_id': product, 'view': view,
                                               'replicate': replicate, **units,
                                               'numerator': mass,
                                               'numerator_sum_exact': exact})
    generator.shuffle(support_rows)
    generator.shuffle(replicate_rows)
    return public(support_rows, replicate_rows)


class QueryRecorder:
    '''Record lazy plans with their engines, and the height of every eager sort.'''

    def __init__(self, monkeypatch):
        self.plans, self.sort_heights = [], []
        collect, batches, sort = (pl.LazyFrame.collect, pl.LazyFrame.collect_batches,
                                  pl.DataFrame.sort)

        def tracked_collect(lf, *args, **kwargs):
            if not kwargs.get('_eager'):
                self.plans.append((kwargs.get('engine', 'auto'), lf.explain()))
            return collect(lf, *args, **kwargs)

        def tracked_batches(lf, *args, **kwargs):
            self.plans.append((kwargs.get('engine', 'auto'), lf.explain()))
            return batches(lf, *args, **kwargs)

        def tracked_sort(frame, *args, **kwargs):
            self.sort_heights.append(frame.height)
            return sort(frame, *args, **kwargs)

        monkeypatch.setattr(pl.LazyFrame, 'collect', tracked_collect)
        monkeypatch.setattr(pl.LazyFrame, 'collect_batches', tracked_batches)
        monkeypatch.setattr(pl.DataFrame, 'sort', tracked_sort)


def test_summaries_never_sort_or_window_the_whole_table(monkeypatch):
    tables, residual_tables = large_tables(), large_residuals()
    rows = tables['target_support'].height + tables['replicate_estimates'].height
    assert rows == 1920 and residual_tables['allocation_residuals'].height == 700
    budget = 64
    with monkeypatch.context() as patched:
        old = QueryRecorder(patched)
        expected = old_public_mass_summaries(tables)
        expected_residuals = old_residual_masses(residual_tables)
    # The recorder sees the old whole-table sorts and windows.
    assert sum('SORT BY' in plan and '.over(' in plan for _, plan in old.plans) == 2
    with monkeypatch.context() as patched:
        patched.setattr(bundle, '_REPORT_BATCH_ROWS', budget)
        patched.setattr(bundle, '_NATIVE_BATCH_ROWS', budget)
        new = QueryRecorder(patched)
        actual = bundle._public_mass_summaries(tables)
        actual_residuals = bundle._residual_masses(residual_tables)
    assert_bitwise_equal(actual, expected)
    assert_bitwise_equal(actual_residuals, expected_residuals)
    assert expected.height == 48 and expected_residuals.height == 12
    assert new.plans
    for engine, plan in new.plans:
        assert engine == 'streaming', plan
        assert 'SORT BY' not in plan and '.over(' not in plan, plan
    # Eager sorts hold one batch of whole groups, the group registry or the summaries.
    assert max(new.sort_heights) <= budget < rows
    # Every allocated (1,600) and filtered residual (600) row passes a bounded eager sort.
    assert sum(new.sort_heights) >= 1600 + 600


@pytest.mark.parametrize('budget', [1, 40, 64, 10**9])
def test_batches_hold_whole_groups_within_the_budget(budget):
    groups = pl.DataFrame({'_rows': [40, 30, 50, 1, 70]}, schema={'_rows': pl.UInt32})
    batches = list(bundle._group_batches(groups, budget))
    assert pl.concat(batches).equals(groups)
    for batch in batches:
        # An empty batch would cost one more full scan for nothing.
        assert batch.height == 1 or 1 < batch.height and batch.get_column('_rows').sum() <= budget
    if budget == 10**9:
        assert len(batches) == 1


# The report's allocation_residuals partition (all residual rows, not the conservation
# filter). Oracle change (Task 8b, second commit): the old oracle was Polars' unordered group
# sum(), whose float bits differed between calls on the full r4 tables. The partition is now
# defined as the sequential left-to-right float64 sum in RESIDUAL_ORDER, so the oracle is the
# plain-Python loop in python_residual_partition, not the old sum() and not math.fsum.
RESIDUAL_VALUES = ['weighted_mass', 'fractional_support_mass']


def none_first(values):
    return tuple((value is not None, '' if value is None else value) for value in values)


def python_residual_partition(rows):
    '''Group by RESIDUAL_KEYS; add each value from 0.0 in RESIDUAL_ORDER; a null adds 0.'''
    groups = {}
    for row in rows:
        groups.setdefault(tuple(row[name] for name in RESIDUAL_KEYS), []).append(row)
    partition = []
    for key in sorted(groups, key=none_first):
        ordered = sorted(groups[key], key=lambda row: none_first(
            [row[name] for name in RESIDUAL_ORDER]))
        totals = {}
        for name in RESIDUAL_VALUES:
            total = 0.0
            for row in ordered:
                total += 0.0 if row[name] is None else row[name]
            totals[name] = total
        partition.append(dict(zip(RESIDUAL_KEYS, key, strict=True)) | totals)
    return partition


def residual_report_rows():
    '''Order-sensitive residual rows that the conservation filter or products never read.'''
    def row(product, year, replicate, kind, work, code, weighted, fractional, **extra):
        return {'product_id': product, 'component_year': year, 'replicate': replicate,
                'residual_type': kind, 'workplace_unit_type': 'work_migration_puma',
                'workplace_unit': work, 'code_unit_type': 'naics', 'code_unit': code,
                'weighted_mass': weighted, 'fractional_support_mass': fractional, **extra}

    return [
        row('fixture', 0, 0, 'micropolitan', 'w2', 'i1', -1e16, 1.0),
        row('fixture', 0, 0, 'micropolitan', 'w1', 'i2', 1.0, -1e16),
        row('fixture', 0, 0, 'micropolitan', 'w1', 'i1', 1e16, 1e16),
        row('fixture', 0, 0, 'no_cbsa', 'w3', 'i1', -0.0, None),
        row('fixture', 2023, 7, 'no_cbsa', None, 'i1', 1e16, 2.5, workplace_unit_type=None),
        row('fixture', 2023, 7, 'no_cbsa', 'w1', None, 1.0, None, code_unit_type=None),
        row('fixture', 2023, 7, 'no_cbsa', 'w1', 'i1', -1e16, 0.5),
        row(None, 2024, 3, None, 'w1', 'i1', 4.0, 8.0),
    ]


def residual_case(directory, rows):
    from test_acs_target_bundle_spill import report_case

    directory.mkdir()
    tables, selected = report_case(directory)
    # One row per row group, so the scan reads many small pieces.
    residuals(rows).write_parquet(directory / 'allocation_residuals.parquet', row_group_size=1)
    return {name: pl.scan_parquet(directory / (name + '.parquet')) for name in tables}, selected


def report_of(case):
    scans, selected = case
    return bundle._json_normalized(bundle._report(scans, selected, 'test', 'fixed-time'))


def test_report_is_identical_across_calls_and_residual_row_orders(tmp_path):
    rows = residual_report_rows()
    case = residual_case(tmp_path / 'first', rows)
    reports = [report_of(case), report_of(case)]
    for seed in (3, 8, 13):
        shuffled = list(rows)
        random.Random(seed).shuffle(shuffled)
        reports.append(report_of(residual_case(tmp_path / str(seed), shuffled)))
    assert len(reports[0]['allocation_residuals']) == 4
    assert all(report == reports[0] for report in reports)
    # Text also separates -0.0 from 0.0, which == does not.
    assert len({json.dumps(report, sort_keys=True, allow_nan=False) for report in reports}) == 1


def test_residual_partition_is_the_sequential_sum_in_unit_order(tmp_path):
    rows = residual_report_rows()
    random.Random(5).shuffle(rows)
    published = report_of(residual_case(tmp_path / 'report', rows))['allocation_residuals']
    expected = python_residual_partition(rows)
    assert [tuple(map(bits, row.values())) for row in published] == [
        tuple(map(bits, row.values())) for row in expected]
    assert [list(row) for row in published] == [[*RESIDUAL_KEYS, *RESIDUAL_VALUES]] * 4
    by_key = {tuple(row[name] for name in RESIDUAL_KEYS): row for row in published}
    # In unit order 1e16 + 1.0 is 1e16, and minus 1e16 is 0.0. math.fsum would give 1.0.
    assert by_key[('fixture', 0, 0, 'micropolitan')]['weighted_mass'] == 0.0
    assert by_key[('fixture', 0, 0, 'micropolitan')]['fractional_support_mass'] == 1.0
    # A null adds 0, as the earlier unordered sum() skipped it.
    assert by_key[('fixture', 0, 0, 'no_cbsa')]['fractional_support_mass'] == 0.0
    # Null units sort first: 1e16 (null workplace type), then 1.0, then -1e16.
    assert by_key[('fixture', 2023, 7, 'no_cbsa')]['weighted_mass'] == 0.0
    assert by_key[('fixture', 2023, 7, 'no_cbsa')]['fractional_support_mass'] == 3.0
