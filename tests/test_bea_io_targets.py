'''Exercise target and totals derivation with synthetic workbooks.'''

from dataclasses import replace
from datetime import date

import polars as pl
import pytest
from bea_fixtures import TEST_LAYOUT, Stored, grouped_layout_value, use_sheet, write_workbook

import embedding_data.bea_io_targets as subject
from embedding_data.bea_io_code_table import build_code_table
from embedding_data.bea_io_layout import parse_layout
from embedding_data.bea_io_reader import CODES_SCHEMA, ConcordanceScan, line_gaps, read_use
from embedding_data.bea_io_selection import SelectedCodes
from embedding_data.target_contract import TARGET_SCHEMA

SNAPSHOT = date(2026, 11, 23)


@pytest.fixture
def example(tmp_path):
    layout = parse_layout(grouped_layout_value()).use
    commodity = {'X1': 'Widgets', 'R2': 'Steel', 'R3': 'Other'}
    industry = {'X1': 'Widget makers', 'I2': 'Metalworking', 'I3': 'Recycling'}
    cells = {('X1', 'X1'): 30, ('X1', 'I2'): 30, ('R2', 'X1'): 90, ('R2', 'I2'): -20,
             ('R2', 'I3'): -2, ('R3', 'I3'): 0}
    extra = {('T005', 'X1'): 120, ('X1', 'T001'): 60, ('T005', 'I2'): 10,
             ('R3', 'T001'): 0, ('X1', 'F01000'): 7, ('V00100', 'X1'): 8,
             ('V00100', 'T001'): 0, ('T005', 'F01000'): 9, ('R2', 'T004'): 3,
             ('V00100', 'T007'): 4}
    file = tmp_path / 'use.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(commodity, industry, cells, extra, layout)})
    use = read_use(file, layout)
    concordance = ConcordanceScan(
        codes=pl.DataFrame([(code, ['111110']) for code in ('X1', 'R3', 'I2')],
                           schema=CODES_SCHEMA, orient='row'),
        problems={}, unknown_tokens={},
    )
    selected = SelectedCodes(
        tmp_path, 'test', '', {},
        pl.DataFrame({'code': ['111110'], 'level': ['national_industry'],
                      'node_id': ['naics:2017:national_industry:111110']}),
        pl.DataFrame(schema={'source_code': pl.String, 'target_code': pl.String,
                             'link_type': pl.String}),
        frozenset(),
    )
    return use, layout, build_code_table(use, concordance, selected, partial_marker=None)


@pytest.fixture
def targets(example):
    use, layout, codes = example
    return subject.build_targets(use, layout, codes, snapshot=SNAPSHOT)


def pair(targets, commodity, industry):
    return targets.filter(
        pl.col('unit_a').eq(f'feature:bea_commodity_2017_detail:{commodity}'),
        pl.col('unit_b').eq(f'feature:bea_industry_2017_detail:{industry}'),
    )


def test_both_shares_use_their_published_totals(example, tmp_path):
    _, layout, codes = example
    file = tmp_path / 'published.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(
        {'X1': 'Widgets', 'R2': 'Steel'},
        {'X1': 'Widget makers', 'I2': 'Metalworking', 'I3': 'Recycling'},
        {('X1', 'X1'): 30}, {('T005', 'X1'): 120, ('X1', 'T001'): 60}, layout,
    )})
    frame = subject.build_targets(read_use(file, layout), layout, codes, snapshot=SNAPSHOT)
    assert dict(pair(frame, 'X1', 'X1').select('measure', 'value').iter_rows()) == {
        'use_value_usd_millions': 30.0, 'input_share': 0.25, 'customer_share': 0.5,
    }


def test_zero_cells_get_no_rows_and_three_measures_cover_the_same_cells(example, targets):
    use, _, codes = example
    subject.validate_products(targets, codes, subject.build_totals(use), use)
    assert targets.height == 15
    expected = {('X1', 'X1'), ('X1', 'I2'), ('R2', 'X1'), ('R2', 'I2'), ('R2', 'I3')}
    for measure in ('use_value_usd_millions', 'input_share', 'customer_share'):
        cells = targets.filter(pl.col('measure') == measure).select('unit_a', 'unit_b')
        assert {(a.split(':')[-1], b.split(':')[-1]) for a, b in cells.iter_rows()} == expected


def test_diagonal_is_by_bea_code(targets):
    assert all('diagonal' in flags for flags in pair(targets, 'X1', 'X1')['flags'])
    assert all('diagonal' not in flags for flags in pair(targets, 'X1', 'I2')['flags'])


def test_negative_cell_and_share_outside_the_interval_are_flagged(targets):
    negative = pair(targets, 'R2', 'I2')
    assert all('negative_value' in flags for flags in negative['flags'])
    flagged = targets.filter(pl.col('flags').list.contains('share_outside_unit_interval'))
    assert set(flagged.select('measure', 'value').iter_rows()) == {
        ('input_share', 3.0), ('input_share', -2.0), ('customer_share', 90 / 68),
        ('customer_share', -20 / 68), ('customer_share', -2 / 68),
    }
    assert flagged.height == 5


@pytest.mark.parametrize('total', [0, -2])
def test_nonpositive_total_gives_a_null_share_and_keeps_the_row(example, tmp_path, total):
    _, layout, codes = example
    file = tmp_path / 'nonpositive.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(
        {'R2': 'Steel'}, {'X1': 'Widget makers', 'I2': 'Metalworking', 'I3': 'Recycling'},
        {('R2', 'I3'): -2}, {('T005', 'I3'): total, ('R2', 'T001'): total}, layout,
    )})
    targets = subject.build_targets(read_use(file, layout), layout, codes, snapshot=SNAPSHOT)
    rows = {row['measure']: row for row in pair(targets, 'R2', 'I3').iter_rows(named=True)}
    assert rows['use_value_usd_millions']['value'] == -2
    assert 'share_denominator_not_positive' not in rows['use_value_usd_millions']['flags']
    for measure in ('input_share', 'customer_share'):
        assert rows[measure]['value'] is None
        assert 'share_denominator_not_positive' in rows[measure]['flags']
        assert 'share_outside_unit_interval' not in rows[measure]['flags']


def test_every_row_has_the_fixed_metadata_and_four_flags(targets):
    assert targets.schema == pl.Schema(TARGET_SCHEMA)
    universe = (
        'BEA benchmark input-output accounts, 2017 detail Use table before redefinitions at '
        'producer prices, retrieved 2026-11-23. Values are BEA estimates for the whole U.S. '
        'economy in millions of dollars, as published, not counts of records. BEA codes follow '
        'NAICS 2017 and often stand for several NAICS industries. BEA publishes no standard '
        'errors or counts.'
    )
    metadata = {'source': 'bea_io', 'family': 'bea_io_use',
                'unit_a_type': 'bea_commodity_2017_detail',
                'unit_b_type': 'bea_industry_2017_detail',
                'se': None, 'se_method': 'none', 'n_unweighted': None, 'n_weighted': None,
                'sample_set': 'bea_io_2017_benchmark_detail_use_before_redefinitions_producer',
                'vintage': 'bea_io=2017_benchmark', 'universe': universe}
    assert targets.select(list(metadata)).unique().row(0, named=True) == metadata
    assert targets.select(list(metadata)).unique().height == 1
    required = {'count_not_published', 'non_headline', 'published_aggregate', 'se_not_published'}
    for flags in targets['flags'].to_list():
        assert flags == sorted(set(flags))
        assert required <= set(flags)
        assert 'size_gate_pending' not in flags


def test_unmapped_role_flags_follow_the_code_table(targets):
    both = {'unit_a_no_naics_member', 'unit_b_no_naics_member'}
    for row in targets.iter_rows(named=True):
        expected = set()
        if row['unit_a'].endswith(':R2'):
            expected.add('unit_a_no_naics_member')
        if row['unit_b'].endswith(':I3'):
            expected.add('unit_b_no_naics_member')
        assert set(row['flags']) & both == expected


def test_code_in_both_roles_has_one_row_and_both_titles_survive(example):
    use, _, codes = example
    totals = subject.build_totals(use)
    rows = codes.filter(pl.col('bea_code') == 'X1')
    assert rows.height == 1
    row = rows.row(0, named=True)
    assert row['commodity_unit'] == 'feature:bea_commodity_2017_detail:X1'
    assert row['industry_unit'] == 'feature:bea_industry_2017_detail:X1'
    assert {'Widgets', 'Widget makers'} <= set(totals['row_title']) | set(totals['column_title'])


def test_totals_keep_final_demand_value_added_and_corner_cells(example):
    use, _, _ = example
    totals = subject.build_totals(use)
    assert totals.schema == pl.Schema(subject.TOTALS_SCHEMA)
    assert totals.equals(totals.sort('row_code', 'column_code'))
    found = {(r, c): (rr, cr, v) for r, c, rr, cr, v in totals.select(
        'row_code', 'column_code', 'row_role', 'column_role', 'value',
    ).iter_rows()}
    assert found == {
        ('R2', 'T001'): ('commodity', 'total', 68), ('R2', 'T004'): ('commodity', 'total', 3),
        ('R3', 'T001'): ('commodity', 'total', 0),
        ('T005', 'F01000'): ('total', 'final_demand', 9),
        ('T005', 'I2'): ('total', 'industry', 10), ('T005', 'I3'): ('total', 'industry', -2),
        ('T005', 'T001'): ('total', 'total', 128), ('T005', 'X1'): ('total', 'industry', 120),
        ('V00100', 'T001'): ('value_added', 'total', 0),
        ('V00100', 'T007'): ('value_added', 'total', 4),
        ('V00100', 'X1'): ('value_added', 'industry', 8),
        ('X1', 'F01000'): ('commodity', 'final_demand', 7),
        ('X1', 'T001'): ('commodity', 'total', 60),
    }


@pytest.mark.parametrize('total', [Stored('31.5'), Stored('31.500000000000004')])
def test_gap_above_the_bound_fails_and_inside_it_passes(tmp_path, total):
    layout = TEST_LAYOUT.use
    file = tmp_path / 'gaps.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(
        {'X1': 'Widgets'}, {'X1': 'Widget makers', 'I2': 'Metalworking', 'I3': 'Recycling'},
        {('X1', 'X1'): 30, ('X1', 'I2'): 0}, {('X1', 'T001'): total}, layout,
    )})
    gaps = line_gaps(read_use(file, layout), layout)
    if total.text == '31.5':
        subject.check_gaps(gaps)
    else:
        with pytest.raises(ValueError, match='^total gap above the rounding bound$'):
            subject.check_gaps(gaps)


def test_report_distributions_use_nearest_rank(example, targets):
    use, layout, codes = example
    report = subject.targets_report(use, codes, targets, line_gaps(use, layout))
    input_report = report['share_distributions']['input_share']
    assert input_report == {
        'rows': 5, 'null_values': 1, 'below_zero': 1, 'above_one': 1,
        'quantiles': {'0': -2.0, '0.01': -2.0, '0.05': -2.0, '0.1': -2.0, '0.25': -2.0,
                      '0.5': 0.25, '0.75': 0.75, '0.9': 3.0, '0.95': 3.0, '0.99': 3.0, '1': 3.0},
    }
    assert report['share_distributions']['customer_share']['quantiles']['0.5'] == 0.5


def test_report_counts_zeros_codes_and_signed_unmapped_cells(example, targets):
    use, layout, codes = example
    report = subject.targets_report(use, codes, targets, line_gaps(use, layout))
    assert report['code_counts'] == {'commodity': 3, 'industry': 3, 'final_demand': 1,
                                     'value_added': 1}
    assert report['cell_counts'] == {'nonzero': 5, 'zero': 4, 'blank': 3, 'printed_zero': 1,
                                     'negative': 2, 'diagonal': 1}
    assert report['no_naics_member'] == {
        'commodity': {'cells': 3, 'value': 68.0}, 'industry': {'cells': 1, 'value': -2.0},
        'either': {'cells': 3, 'value': 68.0},
    }


def test_report_keeps_every_gap_and_separate_original_bound_lines(example, tmp_path):
    _, layout, codes = example
    file = tmp_path / 'gaps.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(
        {'X1': 'Widgets'},
        {'X1': 'Widget makers', 'I2': 'Metalworking', 'I3': 'Recycling'},
        {('X1', 'X1'): 30, ('X1', 'I2'): -0.0},
        {('X1', 'T001'): 31.5, ('T005', 'X1'): Stored('29.999999999999996')}, layout,
    )})
    use = read_use(file, layout)
    gaps = line_gaps(use, layout)
    targets = subject.build_targets(use, layout, codes, snapshot=SNAPSHOT)
    report = subject.targets_report(use, codes, targets, gaps)
    assert report['total_gaps'] == {
        'largest_absolute_gap': '1.5',
        'counts_by_ceiling': {'commodity': {'2': 1}, 'industry': {'0': 2, '1': 1}},
        'lines': [
            {'line': 'commodity', 'code': 'X1', 'gap': '1.5'},
            {'line': 'industry', 'code': 'I2', 'gap': '0'},
            {'line': 'industry', 'code': 'I3', 'gap': '0'},
            {'line': 'industry', 'code': 'X1', 'gap': '-0.000000000000004'},
        ],
        'outside_nonzero_bound': [
            {'line': 'commodity', 'code': 'X1', 'gap': '1.5', 'cells': 1, 'numeric_cells': 2,
             'component_sum': '30', 'total': '31.5'},
        ],
    }


@pytest.mark.parametrize('damage,message', [
    ('missing', 'same cells'), ('one_measure', 'same cells'), ('unknown_measure', 'same cells'),
    ('duplicate_target', 'duplicate'), ('duplicate_code', 'duplicate'),
    ('missing_use_code', 'missing'), ('missing_share_flag', 'outside'),
    ('unexpected_cell', 'same cells'), ('totals_schema', 'totals'),
])
def test_validate_products_rejects_invalid_products(example, targets, damage, message):
    use, _, codes = example
    totals = subject.build_totals(use)
    if damage == 'missing':
        targets = targets.slice(1)
    elif damage == 'one_measure':
        targets = targets.filter(pl.col('measure') != 'customer_share')
    elif damage == 'unknown_measure':
        targets = targets.with_columns(pl.col('measure').replace('customer_share', 'unknown'))
    elif damage == 'duplicate_target':
        targets = pl.concat([targets, targets.head(1)])
    elif damage == 'duplicate_code':
        codes = pl.concat([codes, codes.head(1)])
    elif damage == 'missing_use_code':
        codes = codes.filter(pl.col('bea_code') != 'R3')
    elif damage == 'missing_share_flag':
        targets = targets.with_columns(
            pl.col('flags').list.eval(pl.element().filter(pl.element() !=
                                                          'share_outside_unit_interval')))
    elif damage == 'unexpected_cell':
        targets = targets.with_columns(pl.col('unit_a').replace(
            'feature:bea_commodity_2017_detail:R2', 'feature:bea_commodity_2017_detail:R3'))
    else:
        totals = totals.drop('value')
    with pytest.raises(ValueError, match=message):
        subject.validate_products(targets, codes, totals, use)


def test_report_original_bound_line_can_have_a_blank_published_total(example, tmp_path):
    _, layout, codes = example
    file = tmp_path / 'blank-total.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(
        {'X1': 'Widgets'}, {'X1': 'Widget makers', 'I2': 'Metalworking', 'I3': 'Recycling'},
        {('X1', 'X1'): -1.5, ('X1', 'I2'): 0}, {('X1', 'T001'): None}, layout,
    )})
    use = read_use(file, layout)
    gaps = line_gaps(use, layout)
    subject.check_gaps(gaps)
    targets = subject.build_targets(use, layout, codes, snapshot=SNAPSHOT)
    report = subject.targets_report(use, codes, targets, gaps)
    assert report['total_gaps']['outside_nonzero_bound'] == [{
        'line': 'commodity', 'code': 'X1', 'gap': '1.5', 'cells': 1, 'numeric_cells': 2,
        'component_sum': '-1.5', 'total': '0',
    }]
    for distribution in report['share_distributions'].values():
        assert distribution['rows'] == distribution['null_values'] == 1
        assert set(distribution['quantiles'].values()) == {None}


def test_report_unmapped_union_counts_each_affected_cell_once(example, targets):
    use, layout, codes = example
    codes = codes.with_columns(
        pl.when(pl.col('bea_code') == 'I2')
        .then(pl.col('flags').list.concat(pl.lit(['no_naics_member'])))
        .otherwise(pl.col('flags')).alias('flags'),
    )
    report = subject.targets_report(use, codes, targets, line_gaps(use, layout))
    assert report['no_naics_member'] == {
        'commodity': {'cells': 3, 'value': 68.0}, 'industry': {'cells': 3, 'value': 8.0},
        'either': {'cells': 4, 'value': 98.0},
    }


def test_totals_keep_a_nonblank_zero_marker(tmp_path):
    layout = replace(TEST_LAYOUT.use, zero_marker='-')
    file = tmp_path / 'marked-zero.xlsx'
    write_workbook(file, {layout.sheet: use_sheet(
        {'X1': 'Widgets'}, {'X1': 'Widget makers'}, {}, {}, layout,
    )})
    use = read_use(file, layout)
    marker_cell = subject.build_totals(use).filter(
        pl.col('row_code') == 'V00100', pl.col('column_code') == 'F01000',
    )
    assert marker_cell['value'].to_list() == [0.0]
