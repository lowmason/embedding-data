'''Validation and sorted serialization for published aggregate targets.'''

from pathlib import Path

import polars as pl

from embedding_data.geography_references import occupied
from embedding_data.target_contract import TARGET_KEY_COLUMNS, TARGET_SCHEMA, valid_unit
from embedding_data.target_io import file_record

SCHEMA_VERSION = 'targets-published-v1'


def validate_published_targets(frame: pl.LazyFrame | pl.DataFrame) -> None:
    '''Validate canonical target rows with the published aggregate exemptions.'''
    lazy = frame.lazy() if isinstance(frame, pl.DataFrame) else frame
    if list(lazy.collect_schema().items()) != list(TARGET_SCHEMA.items()):
        raise ValueError('targets schema must match exact ordered targets-v1 types')

    flags = pl.col('flags')
    required_columns = [
        column for column in TARGET_SCHEMA
        if column not in {'value', 'se', 'n_unweighted', 'n_weighted'}
    ]
    string_columns = [column for column, dtype in TARGET_SCHEMA.items() if dtype == pl.String]
    unweighted_null = pl.col('n_unweighted').is_null()
    weighted_null = pl.col('n_weighted').is_null()
    allow_null_counts = flags.list.contains('count_not_published').and_(
        flags.list.contains('published_aggregate')).fill_null(False)
    invalid_null_counts = unweighted_null.ne(weighted_null).or_(
        unweighted_null.and_(weighted_null).and_(allow_null_counts.not_()))
    invalid_null_value = pl.col('value').is_null().and_(
        flags.list.contains('share_denominator_not_positive').fill_null(False).not_())

    no_se = pl.col('se_method').eq('none').and_(pl.col('se').is_null())
    estimated_se = (
        pl.col('se_method').is_in(['replicate', 'bootstrap'])
        .and_(pl.col('se').is_not_null())
        .and_(pl.col('se').is_finite()).and_(pl.col('se').ge(0))
    )
    valid_se = no_se.or_(estimated_se.and_(
        flags.list.contains('se_not_published').fill_null(False).not_()))

    checks = {
        'null required columns': pl.any_horizontal(
            [pl.col(column).is_null() for column in required_columns]
            + [invalid_null_counts, invalid_null_value]),
        'blank metadata': pl.any_horizontal(
            [pl.col(column).str.strip_chars().eq('') for column in string_columns]),
        'nonfinite value': pl.col('value').is_finite().not_(),
        'invalid weighted count': pl.col('n_weighted').is_finite().not_()
            .or_(pl.col('n_weighted').lt(0)),
        'invalid standard error': valid_se.fill_null(False).not_(),
        'noncanonical flags': flags.list.eval(
            pl.element().is_null().or_(pl.element().str.strip_chars().eq(''))).list.any()
            .or_(flags.ne(flags.list.unique().list.sort())),
    }
    failures = lazy.select([expression.any().alias(name)
                            for name, expression in checks.items()]).collect().row(0, named=True)
    for name, failed in failures.items():
        if failed:
            raise ValueError('targets contain ' + name)
    for side in ('a', 'b'):
        pairs = lazy.select('unit_' + side + '_type', 'unit_' + side).unique().collect()
        if any(not valid_unit(kind, value) for kind, value in pairs.iter_rows()):
            raise ValueError('targets contain invalid typed unit_' + side)
    if (lazy.group_by(TARGET_KEY_COLUMNS).len().filter(pl.col('len').gt(1))
            .select(pl.len()).collect().item()):
        raise ValueError('targets contain duplicate keys')


def write_published_targets(frame: pl.LazyFrame | pl.DataFrame, destination: Path) -> dict:
    '''Write a sorted staging file and inventory its validated serialized bytes.'''
    lazy = frame.lazy() if isinstance(frame, pl.DataFrame) else frame
    validate_published_targets(lazy)
    if occupied(destination):
        raise ValueError(f'{destination}: target file already exists')

    expected_rows = lazy.select(pl.len()).collect().item()
    lazy.sort(TARGET_KEY_COLUMNS).sink_parquet(destination)
    published = pl.scan_parquet(destination)
    validate_published_targets(published)
    keys = pl.struct(TARGET_KEY_COLUMNS)
    if published.select(keys.ne(keys.sort_by(TARGET_KEY_COLUMNS)).any()).collect().item():
        raise ValueError('serialized target keys are not sorted')
    if published.select(pl.len()).collect().item() != expected_rows:
        raise ValueError('serialized target row count differs')
    return file_record(destination) | {'schema_version': SCHEMA_VERSION}
