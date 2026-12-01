import polars as pl
import pytest

import embedding_data.published_target_contract as published_target_contract
from embedding_data import target_contract
from embedding_data.target_contract import TARGET_KEY_COLUMNS, TARGET_SCHEMA
from embedding_data.target_io import file_record

def _target(**overrides):
    row = {
        'source': 'bea_io',
        'family': 'bea_io_use',
        'unit_a_type': 'commodity',
        'unit_a': 'feature:commodity:A',
        'unit_b_type': 'industry',
        'unit_b': 'feature:industry:B',
        'measure': 'input_share',
        'value': 0.25,
        'se': None,
        'se_method': 'none',
        'n_unweighted': 4,
        'n_weighted': 4.0,
        'sample_set': 'sample',
        'vintage': '2017',
        'universe': 'universe',
        'flags': [],
    }
    return pl.DataFrame([row | overrides], schema=TARGET_SCHEMA)


@pytest.mark.parametrize('flags', [
    [],
    ['count_not_published'],
    ['published_aggregate'],
])
def test_null_counts_need_both_flags(flags):
    with pytest.raises(ValueError, match='^targets contain null required columns$'):
        published_target_contract.validate_published_targets(
            _target(n_unweighted=None, n_weighted=None, flags=flags))
    published_target_contract.validate_published_targets(
        _target(n_unweighted=None, n_weighted=None,
                flags=['count_not_published', 'published_aggregate']))


@pytest.mark.parametrize('null_count', ['n_unweighted', 'n_weighted'])
def test_counts_are_null_together(null_count):
    with pytest.raises(ValueError, match='^targets contain null required columns$'):
        published_target_contract.validate_published_targets(
            _target(**{null_count: None}, flags=['count_not_published', 'published_aggregate']))


def test_null_value_needs_its_flag():
    with pytest.raises(ValueError, match='^targets contain null required columns$'):
        published_target_contract.validate_published_targets(_target(value=None))
    published_target_contract.validate_published_targets(
        _target(value=None, flags=['share_denominator_not_positive']).lazy())


@pytest.mark.parametrize(('se', 'method'), [
    (0.0, 'bootstrap'), (None, 'bootstrap'), (0.0, 'none'),
])
def test_se_not_published_needs_null_se_and_none(se, method):
    with pytest.raises(ValueError, match='^targets contain invalid standard error$'):
        published_target_contract.validate_published_targets(
            _target(se=se, se_method=method, flags=['se_not_published']))
    published_target_contract.validate_published_targets(_target(flags=['se_not_published']))


TARGETS_V1_CASES = [
    pytest.param(_target(), id='valid'),
    pytest.param(_target(se=0.0, se_method='replicate'), id='valid-replicate'),
    pytest.param(_target().select(reversed(TARGET_SCHEMA)), id='schema-order'),
    pytest.param(_target().cast({'n_unweighted': pl.Int64}), id='schema-type'),
    pytest.param(_target().drop('universe'), id='schema-missing-column'),
    pytest.param(_target(universe=None), id='null-metadata'),
    pytest.param(_target(flags=None), id='null-flags'),
    pytest.param(_target(universe=' \t '), id='blank-metadata'),
    pytest.param(_target(value=float('inf')), id='nonfinite-value'),
    pytest.param(_target(n_weighted=-1.0), id='negative-weighted-count'),
    pytest.param(_target(n_weighted=float('nan')), id='nonfinite-weighted-count'),
    pytest.param(_target(se=-1.0, se_method='replicate'), id='invalid-se'),
    pytest.param(_target(se=float('nan'), se_method='bootstrap'), id='nonfinite-se'),
    pytest.param(_target(se_method='other'), id='invalid-se-method'),
    pytest.param(_target(flags=['z', 'a']), id='unsorted-flags'),
    pytest.param(_target(flags=['a', 'a']), id='duplicate-flags'),
    pytest.param(_target(flags=[None]), id='null-flag-element'),
    pytest.param(_target(flags=['  ']), id='blank-flag-element'),
    pytest.param(_target(unit_a='feature:industry:A'), id='invalid-unit-a'),
    pytest.param(_target(unit_b='feature:commodity:B'), id='invalid-unit-b'),
    pytest.param(pl.concat([_target(), _target(value=0.75)]), id='duplicate-keys'),
    pytest.param(_target(source=None, universe='', value=float('inf')), id='null-before-blank'),
    pytest.param(_target(universe='', value=float('inf')), id='blank-before-nonfinite'),
    pytest.param(_target(value=float('inf'), n_weighted=-1.0), id='value-before-count'),
    pytest.param(_target(n_weighted=-1.0, se_method='bad'), id='count-before-se'),
    pytest.param(_target(se_method='bad', flags=['z', 'a']), id='se-before-flags'),
    pytest.param(_target(flags=['z', 'a'], unit_a='bad'), id='flags-before-unit'),
    pytest.param(_target(unit_a='bad', unit_b='bad'), id='unit-a-before-b'),
    pytest.param(pl.concat([_target(unit_b='bad')] * 2), id='unit-b-before-duplicate'),
]


def outcome(validate, frame):
    try:
        validate(frame)
    except ValueError as error:
        return str(error)
    return None


@pytest.mark.parametrize('case', TARGETS_V1_CASES)
def test_agrees_with_targets_v1_on_rows_without_exemptions(case):
    assert outcome(target_contract.validate_targets, case) == outcome(
        published_target_contract.validate_published_targets, case)


def test_exemption_flags_do_not_exempt_invalid_present_values():
    frame = _target(value=float('nan'), flags=['share_denominator_not_positive'])
    with pytest.raises(ValueError, match='^targets contain nonfinite value$'):
        published_target_contract.validate_published_targets(frame)
    frame = _target(n_weighted=-1.0, flags=['count_not_published', 'published_aggregate'])
    with pytest.raises(ValueError, match='^targets contain invalid weighted count$'):
        published_target_contract.validate_published_targets(frame)


def test_writer_sorts_validates_and_records_the_version(tmp_path):
    frame = pl.concat([_target(unit_a='feature:commodity:Z'), _target()])
    destination = tmp_path / 't.parquet'
    record = published_target_contract.write_published_targets(frame, destination)
    assert record['schema_version'] == 'targets-published-v1'
    assert record['rows'] == frame.height
    assert record == file_record(destination) | {'schema_version': 'targets-published-v1'}
    assert pl.read_parquet(destination).equals(frame.sort(TARGET_KEY_COLUMNS))


def test_writer_refuses_an_occupied_destination(tmp_path):
    destination = tmp_path / 't.parquet'
    destination.write_bytes(b'existing output')
    with pytest.raises(ValueError, match='target file already exists$'):
        published_target_contract.write_published_targets(_target(), destination)
    assert destination.read_bytes() == b'existing output'


def test_writer_refuses_a_dangling_symlink(tmp_path):
    destination = tmp_path / 't.parquet'
    missing = tmp_path / 'missing.parquet'
    destination.symlink_to(missing)
    with pytest.raises(ValueError, match='target file already exists$'):
        published_target_contract.write_published_targets(_target(), destination)
    assert destination.is_symlink()
    assert not missing.exists()


def test_writer_rejects_invalid_input_before_sink(tmp_path):
    destination = tmp_path / 't.parquet'
    with pytest.raises(ValueError, match='^targets contain null required columns$'):
        published_target_contract.write_published_targets(_target(value=None), destination)
    assert not destination.exists()


@pytest.mark.parametrize(('written', 'message'), [
    pytest.param(_target(value=None), 'targets contain null required columns', id='invalid-row'),
    pytest.param(pl.concat([_target(unit_a='feature:commodity:Z'), _target()]),
                 'serialized target keys are not sorted', id='unsorted'),
    pytest.param(_target(), 'serialized target row count differs', id='truncated'),
])
def test_writer_checks_serialized_output(tmp_path, monkeypatch, written, message):
    frame = pl.concat([_target(), _target(unit_a='feature:commodity:Z')])
    sink_parquet = pl.LazyFrame.sink_parquet
    monkeypatch.setattr(pl.LazyFrame, 'sink_parquet',
                        lambda _, path: sink_parquet(written.lazy(), path))
    with pytest.raises(ValueError, match=f'^{message}$'):
        published_target_contract.write_published_targets(frame.lazy(), tmp_path / 't.parquet')
