'''Derive sparse BEA Use targets and keep the accompanying published totals.'''

from collections import Counter
from datetime import date
from decimal import Decimal, localcontext
from math import ceil, fsum

import polars as pl

from embedding_data.bea_io_code_table import commodity_unit, industry_unit, validate_code_table
from embedding_data.bea_io_layout import UseLayout
from embedding_data.bea_io_reader import EXACT, NUMBER, UseScan
from embedding_data.published_target_contract import validate_published_targets
from embedding_data.target_contract import TARGET_SCHEMA

TOTALS_CONTRACT = 'bea-io-totals-v1'
SOURCE = 'bea_io'
FAMILY = 'bea_io_use'
UNIT_A_TYPE = 'bea_commodity_2017_detail'
UNIT_B_TYPE = 'bea_industry_2017_detail'
SE_METHOD = 'none'
SAMPLE_SET = 'bea_io_2017_benchmark_detail_use_before_redefinitions_producer'
VINTAGE = 'bea_io=2017_benchmark'
USE_VALUE, INPUT_SHARE, CUSTOMER_SHARE = MEASURES = (
    'use_value_usd_millions', 'input_share', 'customer_share',
)
ROW_FLAGS = ('count_not_published', 'non_headline', 'published_aggregate', 'se_not_published')
TOTALS_SCHEMA = {
    'row_code': pl.String, 'column_code': pl.String, 'row_title': pl.String,
    'column_title': pl.String, 'row_role': pl.String, 'column_role': pl.String,
    'value': pl.Float64,
}
QUANTILES = ('0', '0.01', '0.05', '0.1', '0.25', '0.5', '0.75', '0.9', '0.95', '0.99', '1')
CELL_KEYS = ('row_code', 'column_code')
DENOMINATOR_FLAG = 'share_denominator_not_positive'
OUTSIDE_FLAG = 'share_outside_unit_interval'


def universe(snapshot: date) -> str:
    '''Describe the published observations and the source snapshot.'''
    return (
        'BEA benchmark input-output accounts, 2017 detail Use table before redefinitions at '
        f'producer prices, retrieved {snapshot.isoformat()}. Values are BEA estimates for the '
        'whole U.S. economy in millions of dollars, as published, not counts of records. '
        'BEA codes follow NAICS 2017 and often stand for several NAICS industries. '
        'BEA publishes no standard errors or counts.'
    )


def check_gaps(gaps: pl.DataFrame) -> None:
    '''Enforce the numeric-cell rounding bound computed by the reader.'''
    if not gaps['within_bound'].fill_null(False).all():
        raise ValueError('total gap above the rounding bound')


def _role_codes(lines: pl.DataFrame, role: str) -> set[str]:
    return set(lines.filter(pl.col('role') == role)['code'])


def _interior(use: UseScan) -> pl.DataFrame:
    return use.cells.filter(
        pl.col('row_code').is_in(_role_codes(use.rows, 'commodity')),
        pl.col('column_code').is_in(_role_codes(use.columns, 'industry')),
    )


def _no_members(codes: pl.DataFrame) -> set[str]:
    return set(codes.filter(pl.col('flags').list.contains('no_naics_member'))['bea_code'])


def _share(value: float, total: float, flags: list[str]) -> tuple[float | None, list[str]]:
    if total <= 0:
        return None, flags + [DENOMINATOR_FLAG]
    share = value / total
    if not 0 <= share <= 1:
        return share, flags + [OUTSIDE_FLAG]
    return share, flags


def build_targets(
    use: UseScan, layout: UseLayout, codes: pl.DataFrame, *, snapshot: date,
) -> pl.DataFrame:
    '''Emit the value and both shares for each nonzero commodity by industry cell.'''
    industry_totals = dict(use.cells.filter(
        pl.col('row_code') == layout.intermediate_total_row,
    ).select('column_code', 'value').iter_rows())
    commodity_totals = dict(use.cells.filter(
        pl.col('column_code') == layout.intermediate_total_column,
    ).select('row_code', 'value').iter_rows())
    no_members = _no_members(codes)
    units_a = dict(codes.select('bea_code', 'commodity_unit').iter_rows())
    units_b = dict(codes.select('bea_code', 'industry_unit').iter_rows())
    description = universe(snapshot)
    records = []
    for commodity, industry, value in _interior(use).filter(pl.col('value') != 0).select(
        *CELL_KEYS, 'value',
    ).iter_rows():
        flags = list(ROW_FLAGS)
        if commodity == industry:
            flags.append('diagonal')
        if value < 0:
            flags.append('negative_value')
        if commodity in no_members:
            flags.append('unit_a_no_naics_member')
        if industry in no_members:
            flags.append('unit_b_no_naics_member')
        input_value, input_flags = _share(value, industry_totals[industry], flags)
        customer_value, customer_flags = _share(value, commodity_totals[commodity], flags)
        for measure, amount, measure_flags in (
            (USE_VALUE, value, flags),
            (INPUT_SHARE, input_value, input_flags),
            (CUSTOMER_SHARE, customer_value, customer_flags),
        ):
            records.append((
                SOURCE, FAMILY, UNIT_A_TYPE, units_a[commodity], UNIT_B_TYPE, units_b[industry],
                measure, amount, None, SE_METHOD, None, None, SAMPLE_SET, VINTAGE, description,
                sorted(measure_flags),
            ))
    return pl.DataFrame(records, schema=TARGET_SCHEMA, orient='row')


def _axis(lines: pl.DataFrame, side: str) -> pl.DataFrame:
    return lines.select(pl.col('code').alias(side + '_code'),
                        pl.col('title').alias(side + '_title'),
                        pl.col('role').alias(side + '_role'))


def build_totals(use: UseScan) -> pl.DataFrame:
    '''Keep every nonblank cell outside the interior, with both original axis labels.'''
    return (
        use.cells.filter(pl.col('text') != '')
        .join(_axis(use.rows, 'row'), on='row_code')
        .join(_axis(use.columns, 'column'), on='column_code')
        .filter(~(pl.col('row_role').eq('commodity') & pl.col('column_role').eq('industry')))
        .select(*TOTALS_SCHEMA)
        .sort(*CELL_KEYS)
    )


def validate_products(
    targets: pl.DataFrame, codes: pl.DataFrame, totals: pl.DataFrame, use: UseScan,
) -> None:
    '''Check the contracts and match every measure to the same nonzero Use cells.'''
    validate_published_targets(targets)
    validate_code_table(codes)
    if list(totals.schema.items()) != list(TOTALS_SCHEMA.items()):
        raise ValueError('BEA totals schema differs')

    for lines, role in ((use.rows, 'commodity'), (use.columns, 'industry')):
        if lines['code'].n_unique() != lines.height:
            raise ValueError('BEA Use axis contains duplicate codes')
        code_set = set(codes.filter(pl.col('is_' + role))['bea_code'])
        if not _role_codes(lines, role) <= code_set:
            raise ValueError('BEA Use code missing from the code table')

    nonzero = _interior(use).filter(pl.col('value') != 0).select(*CELL_KEYS)
    expected = {(commodity_unit(commodity), industry_unit(industry), measure)
                for commodity, industry in nonzero.iter_rows() for measure in MEASURES}
    actual = set(targets.select('unit_a', 'unit_b', 'measure').iter_rows())
    if actual != expected or targets.height != len(expected):
        raise ValueError('BEA target measures do not cover the same cells')

    unflagged = targets.filter(
        pl.col('measure').is_in([INPUT_SHARE, CUSTOMER_SHARE]),
        ~pl.col('value').is_between(0.0, 1.0),
        ~pl.col('flags').list.contains(OUTSIDE_FLAG),
    )
    if not unflagged.is_empty():
        raise ValueError('BEA share outside the unit interval lacks a flag')


def _distribution(values: pl.Series) -> dict:
    ordered = values.drop_nulls().sort().to_list()
    count = len(ordered)
    return {
        'rows': len(values),
        'null_values': values.null_count(),
        'below_zero': sum(value < 0 for value in ordered),
        'above_one': sum(value > 1 for value in ordered),
        'quantiles': {
            q: ordered[max(ceil(Decimal(q) * count) - 1, 0)] if count else None
            for q in QUANTILES
        },
    }


def _gap_report(gaps: pl.DataFrame) -> dict:
    counts = {'commodity': Counter(), 'industry': Counter()}
    largest = Decimal(0)
    lines = []
    review = []
    for row in gaps.sort('line', 'code').iter_rows(named=True):
        gap = Decimal(row['gap'])
        magnitude = gap.copy_abs()
        counts[row['line']][ceil(magnitude)] += 1
        largest = max(largest, magnitude)
        line = {key: row[key] for key in ('line', 'code', 'gap')}
        lines.append(line)
        if not row['within_nonzero_bound']:
            total_text = row['total']
            with localcontext(EXACT):
                total = (format(Decimal(total_text).normalize(), 'f')
                         if NUMBER.fullmatch(total_text) else '0')
            review.append(line | {'cells': row['cells'], 'numeric_cells': row['numeric_cells'],
                                  'component_sum': row['component_sum'], 'total': total})
    return {
        'largest_absolute_gap': format(largest, 'f'),
        'counts_by_ceiling': {role: {str(size): count for size, count in sorted(bins.items())}
                              for role, bins in counts.items()},
        'lines': lines,
        'outside_nonzero_bound': review,
    }


def _unmapped_values(nonzero: pl.DataFrame, no_members: set[str]) -> dict:
    missing_commodity = pl.col('row_code').is_in(no_members)
    missing_industry = pl.col('column_code').is_in(no_members)
    result = {}
    for name, select in (('commodity', missing_commodity), ('industry', missing_industry),
                         ('either', missing_commodity | missing_industry)):
        values = nonzero.filter(select)['value']
        result[name] = {'cells': len(values), 'value': fsum(values)}
    return result


def targets_report(
    use: UseScan, codes: pl.DataFrame, targets: pl.DataFrame, gaps: pl.DataFrame,
) -> dict:
    '''Summarize Use coverage, both zero forms, exact line gaps and share distributions.'''
    cells = _interior(use)
    zero = cells.filter(pl.col('value') == 0)
    nonzero = cells.filter(pl.col('value') != 0)
    return {
        'code_counts': {
            role: len(_role_codes(lines, role))
            for lines, roles in ((use.rows, ('commodity', 'value_added')),
                                 (use.columns, ('industry', 'final_demand')))
            for role in roles
        },
        'cell_counts': {
            'nonzero': nonzero.height,
            'zero': zero.height,
            'blank': zero.filter(pl.col('text') == '').height,
            'printed_zero': sum(NUMBER.fullmatch(text) is not None for text in zero['text']),
            'negative': nonzero.filter(pl.col('value') < 0).height,
            'diagonal': nonzero.filter(pl.col('row_code') == pl.col('column_code')).height,
        },
        'no_naics_member': _unmapped_values(nonzero, _no_members(codes)),
        'total_gaps': _gap_report(gaps),
        'share_distributions': {
            measure: _distribution(targets.filter(pl.col('measure') == measure)['value'])
            for measure in (INPUT_SHARE, CUSTOMER_SHARE)
        },
    }
