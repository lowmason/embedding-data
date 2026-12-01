'''The BEA codes selector: the pinned Stage 4 NAICS 2017 nodes, crosswalk and 2022 leaves.'''

import dataclasses
import json
import shutil
from pathlib import Path

import polars as pl
import pytest
from tri_fixtures import seed_codes_bundle

from embedding_data import (
    bea_io_selection,
    classification_tables,
    code_build,
    manifest,
    naics_relationships,
    target_inputs,
    target_io,
)

NATIVE = 'naics_native_nodes.parquet'
CONCORDANCE = 'naics_concordance.parquet'
NODES = 'naics_nodes.parquet'
FIRST = 'naics:2022:national_industry:111110'


@pytest.fixture(scope='module')
def codes(tmp_path_factory):
    root = tmp_path_factory.mktemp('codes')
    run, pin = seed_codes_bundle(root / 'data', root / 'originals')
    return root / 'data', run, pin


def copy_bundle(data_dir, run, tmp_path):
    '''Copy only the codes bundle into a new data root that a test may change.'''
    root = tmp_path / 'data'
    shutil.copytree(data_dir / 'derived/codes' / run, root / 'derived/codes' / run)
    return root, root / 'derived/codes' / run


def repin(directory):
    '''Record the bytes of every inventoried file in outputs.json, and return its new pin.'''
    outputs_file = directory / 'outputs.json'
    outputs = json.loads(outputs_file.read_text())
    for name, record in outputs.items():
        file = directory / name
        record.update(sha256=manifest.sha256_file(file), size=file.stat().st_size)
    target_io.write_json(outputs_file, outputs)
    return manifest.sha256_file(outputs_file)


def edit_json(directory, name, change):
    '''Replace one JSON file by `change(value)`, then repin the bundle.'''
    file = directory / name
    target_io.write_json(file, change(json.loads(file.read_text())))
    return repin(directory)


def edit_table(directory, name, change):
    '''Rewrite one Parquet, make report.json agree with it, then repin the bundle.'''
    file = directory / name
    frame = change(pl.read_parquet(file))
    frame.write_parquet(file)
    record = {'rows': frame.height, 'schema': {c: str(t) for c, t in frame.schema.items()}}
    return edit_json(directory, 'report.json', lambda report: {
        **report, 'tables': {**report['tables'], name: record}})


def edit_outputs(directory, change):
    '''Replace outputs.json by `change(value)` and return the new pin.'''
    file = directory / 'outputs.json'
    target_io.write_json(file, change(json.loads(file.read_text())))
    return manifest.sha256_file(file)


def node(system, vintage, level, code):
    return {'node_id': f'{system}:{vintage}:{level}:{code}', 'system': system,
            'vintage': vintage, 'level': level, 'code': code, 'title': 'Synthetic'}


def relation(source_vintage, target_vintage, source_code, target_code, link_type):
    return {'source_vintage': source_vintage, 'target_vintage': target_vintage,
            'source_code': source_code, 'target_code': target_code, 'link_type': link_type,
            'source_file': 'synthetic.xlsx'}


def appended(rows, schema):
    '''A change that appends synthetic rows to a table.'''
    return lambda frame: pl.concat([frame, pl.DataFrame(rows, schema=schema)])


def select(codes):
    data_dir, run, pin = codes
    return bea_io_selection.select_codes(data_dir, run, codes_outputs_sha256=pin)


def test_constants_match_stage4():
    assert set(bea_io_selection.CODE_TABLES) == set(target_inputs.CODE_SCHEMAS)
    assert bea_io_selection.NODE_SCHEMA == classification_tables.NODE_SCHEMA
    assert bea_io_selection.RELATION_SCHEMA == naics_relationships.RELATION_SCHEMA
    assert bea_io_selection.CODES_SCHEMA_VERSION == code_build.SCHEMA_VERSION


def test_inventory_names_are_the_twelve_tables_and_two_reports():
    assert bea_io_selection.INVENTORY_NAMES == (
        {name + '.parquet' for name in bea_io_selection.CODE_TABLES}
        | {'inputs.json', 'report.json'})
    assert len(bea_io_selection.INVENTORY_NAMES) == 14
    assert bea_io_selection.TABLE_FILES == (NATIVE, CONCORDANCE, NODES)
    assert set(bea_io_selection.TABLE_FILES) <= bea_io_selection.INVENTORY_NAMES


def test_run_id_and_pin_patterns():
    assert bea_io_selection.RUN_ID.fullmatch('stage4_v11_20261013_r2')
    assert not bea_io_selection.RUN_ID.fullmatch('-run')
    assert bea_io_selection.PIN.fullmatch('0' * 64)
    assert not bea_io_selection.PIN.fullmatch('0' * 63)


def test_select_codes_reads_2017_nodes_the_crosswalk_and_2022_leaves(codes):
    selected = select(codes)
    assert 'naics:2022:national_industry:111110' in selected.nodes_2022
    assert set(selected.crosswalk['link_type']) <= {'1:1', '1:m', 'm:1', 'm:m'}
    assert selected.nodes_2017.filter(pl.col('level') == 'national_industry').height > 0


def test_nodes_2017_are_the_native_2017_naics_rows_sorted(codes):
    data_dir, run, pin = codes
    selected = select(codes)
    native = pl.read_parquet(data_dir / 'derived/codes' / run / NATIVE)
    expected = (native.filter((pl.col('system') == 'naics') & (pl.col('vintage') == 2017))
                .select('node_id', 'level', 'code').sort('code', 'level'))
    assert selected.nodes_2017.columns == ['node_id', 'level', 'code']
    assert selected.nodes_2017.height > 0
    assert selected.nodes_2017.equals(expected)
    assert all(node_id.startswith('naics:2017:') for node_id in selected.nodes_2017['node_id'])


def test_crosswalk_is_the_2017_to_2022_rows_sorted(codes):
    data_dir, run, pin = codes
    selected = select(codes)
    relations = pl.read_parquet(data_dir / 'derived/codes' / run / CONCORDANCE)
    expected = (relations.filter((pl.col('source_vintage') == 2017)
                                 & (pl.col('target_vintage') == 2022))
                .select('source_code', 'target_code', 'link_type')
                .sort('source_code', 'target_code', 'link_type'))
    assert selected.crosswalk.columns == ['source_code', 'target_code', 'link_type']
    assert selected.crosswalk.height > 0
    assert selected.crosswalk.height < relations.height
    assert selected.crosswalk.equals(expected)


def test_nodes_2022_are_the_national_industry_ids_of_the_2022_table(codes):
    data_dir, run, pin = codes
    selected = select(codes)
    table = pl.read_parquet(data_dir / 'derived/codes' / run / NODES)
    expected = table.filter(pl.col('level') == 'national_industry')['node_id'].to_list()
    assert isinstance(selected.nodes_2022, frozenset)
    assert selected.nodes_2022 == frozenset(expected)
    assert len(selected.nodes_2022) == 1012


def test_selection_keeps_only_naics_2017_nodes_and_2022_national_industries(codes, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    schema = bea_io_selection.NODE_SCHEMA
    pin = edit_table(directory, NATIVE, appended([
        node('soc', 2017, 'national_industry', '999991'),
        node('naics', 2022, 'national_industry', '999992'),
        node('naics', 2012, 'national_industry', '999993'),
    ], schema))
    pin = edit_table(directory, NODES, appended([
        node('soc', 2022, 'national_industry', '999994'),
        node('naics', 2022, 'industry', '99999'),
        node('naics', 2017, 'national_industry', '999995'),
    ], schema))
    pin = edit_table(directory, CONCORDANCE, appended([
        relation(2017, 2012, '999991', '999992', '1:1'),
        relation(2012, 2022, '999993', '999994', '1:1'),
        relation(2022, 2017, '999995', '999996', '1:1'),
    ], bea_io_selection.RELATION_SCHEMA))
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    expected = select(codes)
    assert selected.nodes_2017.equals(expected.nodes_2017)
    assert selected.nodes_2022 == expected.nodes_2022
    assert selected.crosswalk.equals(expected.crosswalk)


def test_select_codes_reads_no_ita_data(codes, tmp_path):
    data_dir, run, pin = codes
    copy = tmp_path / 'data'
    shutil.copytree(data_dir, copy)
    (copy / 'derived/osha/ita_300a_summary.parquet').unlink()
    shutil.rmtree(copy / 'raw/osha')
    selected = bea_io_selection.select_codes(copy, run, codes_outputs_sha256=pin)
    expected = select(codes)
    assert selected.nodes_2017.equals(expected.nodes_2017)
    assert selected.crosswalk.equals(expected.crosswalk)
    assert selected.nodes_2022 == expected.nodes_2022


def test_select_codes_reads_nothing_outside_the_bundle(codes, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    assert [path.name for path in (root / 'derived').iterdir()] == ['codes']
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    assert selected.nodes_2022 == select(codes).nodes_2022


def test_selection_is_sorted_whatever_the_order_of_the_tables(codes, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    for name in (NATIVE, CONCORDANCE):
        pin = edit_table(directory, name, lambda frame: frame.reverse())
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    expected = select(codes)
    assert selected.nodes_2017.equals(expected.nodes_2017)
    assert selected.crosswalk.equals(expected.crosswalk)


# A case changes a private copy of the bundle, then returns the run and pin to select with.
def case_run_id(directory, run, pin):
    return '-' + run, pin


def case_pin_syntax(directory, run, pin):
    return run, pin.upper()


def case_wrong_pin(directory, run, pin):
    return run, '0' * 64


def case_extra_file(directory, run, pin):
    (directory / 'extra.txt').write_text('extra')
    return run, pin


def case_changed_byte(directory, run, pin):
    file = directory / 'inputs.json'
    data = bytearray(file.read_bytes())
    data[len(data) // 2] ^= 1
    file.write_bytes(bytes(data))
    return run, pin


def case_missing_file(directory, run, pin):
    (directory / 'soc_nodes.parquet').unlink()
    return run, pin


def case_pinned_without_a_table(directory, run, pin):
    '''A bundle that is consistent with its own pin, but lacks one of the twelve tables.'''
    (directory / 'soc_edges.parquet').unlink()
    outputs = json.loads((directory / 'outputs.json').read_text())
    del outputs['soc_edges.parquet']
    return run, edit_outputs(directory, lambda value: outputs)


def case_pinned_with_an_extra_file(directory, run, pin):
    '''A bundle that is consistent with its own pin, but holds a thirteenth file.'''
    file = directory / 'extra.txt'
    file.write_text('extra')
    record = {'sha256': manifest.sha256_file(file), 'size': file.stat().st_size}
    return run, edit_outputs(directory, lambda outputs: {**outputs, file.name: record})


def inputs(change):
    return lambda directory, run, pin: (run, edit_json(directory, 'inputs.json', change))


def report(change):
    return lambda directory, run, pin: (run, edit_json(directory, 'report.json', change))


def table(name, change):
    return lambda directory, run, pin: (run, edit_table(directory, name, change))


def refuse(codes, tmp_path, case, message):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    run, pin = case(directory, run, pin)
    with pytest.raises(ValueError, match=message):
        bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)


REFUSALS = {
    'run_id': (case_run_id, 'unsafe selected run ID'),
    'pin_syntax': (case_pin_syntax, 'invalid detached checksum'),
    'wrong_pin': (case_wrong_pin, 'detached inventory checksum differs'),
    'extra_file': (case_extra_file, 'missing or extra inventory files'),
    'changed_byte': (case_changed_byte, 'inventory hash or size differs'),
    'schema_version': (inputs(lambda value: {**value, 'schema_version': 'codes-ita-v0'}),
                       'inputs.json: schema version differs'),
    'recorded_run_id': (inputs(lambda value: {**value, 'run_id': 'another_run'}),
                        'inputs.json: run identity differs'),
}


@pytest.mark.parametrize('mutation', ['run_id', 'pin_syntax', 'wrong_pin', 'extra_file',
                                      'changed_byte', 'schema_version', 'recorded_run_id'])
def test_select_codes_refuses(codes, tmp_path, mutation):
    refuse(codes, tmp_path, *REFUSALS[mutation])


def with_record(name, **changes):
    '''Change report.json's record of one table.'''
    def change(value):
        record = {**value['tables'][name], **changes}
        return {**value, 'tables': {**value['tables'], name: record}}
    return change


def without_key(key):
    return lambda value: {k: v for k, v in value.items() if k != key}


def reordered(frame):
    return frame.select(frame.columns[::-1])


def narrowed(column):
    return lambda frame: frame.with_columns(pl.col(column).cast(pl.Int32))


def widened(frame):
    return frame.with_columns(pl.lit('x').alias('extra'))


def first_link_changed(link_type):
    '''Replace the link type of the first 2017 to 2022 row.'''
    def change(frame):
        target = frame.filter((pl.col('source_vintage') == 2017)
                              & (pl.col('target_vintage') == 2022)).row(0, named=True)
        key = ((pl.col('source_vintage') == 2017) & (pl.col('target_vintage') == 2022)
               & (pl.col('source_code') == target['source_code'])
               & (pl.col('target_code') == target['target_code']))
        return frame.with_columns(
            pl.when(key).then(pl.lit(link_type)).otherwise(pl.col('link_type'))
            .alias('link_type'))
    return change


def retargeted(frame):
    '''Point the first 2017 to 2022 row at a code that no 2022 leaf has.'''
    key = (pl.col('source_vintage') == 2017) & (pl.col('target_vintage') == 2022)
    first = frame.filter(key).row(0, named=True)
    return frame.with_columns(
        pl.when(key & (pl.col('source_code') == first['source_code'])
                & (pl.col('target_code') == first['target_code']))
        .then(pl.lit('999999')).otherwise(pl.col('target_code')).alias('target_code'))


def other_pair_changed(frame):
    '''Break both link type and target code of a row outside the 2017 to 2022 pair.'''
    key = (pl.col('source_vintage') == 2012) & (pl.col('target_vintage') == 2017)
    return frame.with_columns(
        pl.when(key).then(pl.lit('x')).otherwise(pl.col('link_type')).alias('link_type'),
        pl.when(key).then(pl.lit('999999')).otherwise(pl.col('target_code'))
        .alias('target_code'))


def prefix_lost(frame):
    return frame.with_columns(
        pl.when(pl.col('node_id') == FIRST).then(pl.lit('naics:2017:national_industry:111110'))
        .otherwise(pl.col('node_id')).alias('node_id'))


def level_lost(frame):
    return frame.with_columns(
        pl.when(pl.col('node_id') == FIRST).then(pl.lit('naics:2022:industry:11111'))
        .otherwise(pl.col('node_id')).alias('node_id'))


def id_missing(frame):
    return frame.with_columns(
        pl.when(pl.col('node_id') == FIRST).then(pl.lit(None, dtype=pl.String))
        .otherwise(pl.col('node_id')).alias('node_id'))


def leaf_dropped(frame):
    return frame.filter(pl.col('node_id') != FIRST)


def record_not_an_object(name):
    return report(lambda value: {**value, 'tables': {**value['tables'], name: ['rows']}})


def tables_without(name):
    return report(lambda value: {**value, 'tables': {
        k: v for k, v in value['tables'].items() if k != name}})


def record_without(name, key):
    return report(lambda value: {**value, 'tables': {
        **value['tables'], name: without_key(key)(value['tables'][name])}})


def schema_record(name, schema):
    return report(with_record(name, schema=schema))


def narrowed_record(name, column):
    schema = {k: str(v) for k, v in {
        NATIVE: bea_io_selection.NODE_SCHEMA, NODES: bea_io_selection.NODE_SCHEMA,
        CONCORDANCE: bea_io_selection.RELATION_SCHEMA}[name].items()}
    return schema_record(name, {**schema, column: 'Int32'})


MORE_REFUSALS = {
    'run_id_empty': (lambda directory, run, pin: ('', pin), 'unsafe selected run ID'),
    'run_id_dot': (lambda directory, run, pin: ('run.codes', pin), 'unsafe selected run ID'),
    'run_id_suffix': (lambda directory, run, pin: (run + '/..', pin), 'unsafe selected run ID'),
    'inventory_file_missing': (case_missing_file, 'missing or extra inventory files'),
    'inventory_pinned_without_a_table': (case_pinned_without_a_table,
                                         'missing or extra inventory files'),
    'inventory_pinned_with_an_extra_file': (case_pinned_with_an_extra_file,
                                            'missing or extra inventory files'),
    'pin_short': (lambda directory, run, pin: (run, pin[:-1]), 'invalid detached checksum'),
    'pin_long': (lambda directory, run, pin: (run, pin + '0'), 'invalid detached checksum'),
    'report_schema_version': (
        report(lambda value: {**value, 'schema_version': 'codes-ita-v0'}),
        'report.json: schema version differs'),
    'inputs_not_an_object': (inputs(list), 'inputs.json: not an object'),
    'inputs_without_version': (inputs(without_key('schema_version')),
                               'inputs.json: not an object'),
    'inputs_without_run': (inputs(without_key('run_id')), 'inputs.json: not an object'),
    'report_not_an_object': (report(list), 'report.json: not an object'),
    'report_without_tables': (report(without_key('tables')), 'report.json: not an object'),
    'report_without_version': (report(without_key('schema_version')),
                               'report.json: not an object'),
    'report_tables_not_an_object': (report(lambda value: {**value, 'tables': [NATIVE]}),
                                    'report.json tables: not an object'),
    'native_columns_reordered': (table(NATIVE, reordered), f'{NATIVE}: ordered schema differs'),
    'native_vintage_narrowed': (table(NATIVE, narrowed('vintage')),
                                f'{NATIVE}: ordered schema differs'),
    'native_column_added': (table(NATIVE, widened), f'{NATIVE}: ordered schema differs'),
    'nodes_columns_reordered': (table(NODES, reordered), f'{NODES}: ordered schema differs'),
    'nodes_vintage_narrowed': (table(NODES, narrowed('vintage')),
                               f'{NODES}: ordered schema differs'),
    'nodes_column_added': (table(NODES, widened), f'{NODES}: ordered schema differs'),
    'concordance_columns_reordered': (table(CONCORDANCE, reordered),
                                      f'{CONCORDANCE}: ordered schema differs'),
    'concordance_vintage_narrowed': (table(CONCORDANCE, narrowed('source_vintage')),
                                     f'{CONCORDANCE}: ordered schema differs'),
    'concordance_column_added': (table(CONCORDANCE, widened),
                                 f'{CONCORDANCE}: ordered schema differs'),
    'native_rows': (report(with_record(NATIVE, rows=1)),
                    f'{NATIVE}: rows or schema differ'),
    'nodes_rows': (report(with_record(NODES, rows=1)), f'{NODES}: rows or schema differ'),
    'concordance_rows': (report(with_record(CONCORDANCE, rows=1)),
                         f'{CONCORDANCE}: rows or schema differ'),
    'native_schema': (narrowed_record(NATIVE, 'vintage'), f'{NATIVE}: rows or schema differ'),
    'nodes_schema': (narrowed_record(NODES, 'vintage'), f'{NODES}: rows or schema differ'),
    'concordance_schema': (narrowed_record(CONCORDANCE, 'source_vintage'),
                           f'{CONCORDANCE}: rows or schema differ'),
    'native_record_missing': (tables_without(NATIVE), 'report.json tables: not an object'),
    'nodes_record_missing': (tables_without(NODES), 'report.json tables: not an object'),
    'concordance_record_missing': (tables_without(CONCORDANCE),
                                   'report.json tables: not an object'),
    'native_record_not_an_object': (record_not_an_object(NATIVE),
                                    f'report.json {NATIVE}: not an object'),
    'nodes_record_not_an_object': (record_not_an_object(NODES),
                                   f'report.json {NODES}: not an object'),
    'concordance_record_not_an_object': (record_not_an_object(CONCORDANCE),
                                         f'report.json {CONCORDANCE}: not an object'),
    'native_record_without_rows': (record_without(NATIVE, 'rows'),
                                   f'report.json {NATIVE}: not an object'),
    'native_record_without_schema': (record_without(NATIVE, 'schema'),
                                     f'report.json {NATIVE}: not an object'),
    'link_type_unknown': (table(CONCORDANCE, first_link_changed('2:2')),
                          'a 2017 to 2022 link type is not one of'),
    'link_type_null': (table(CONCORDANCE, first_link_changed(None)),
                       'a 2017 to 2022 link type is not one of'),
    'link_type_case': (table(CONCORDANCE, first_link_changed('M:M')),
                       'a 2017 to 2022 link type is not one of'),
    'target_without_a_node': (table(CONCORDANCE, retargeted),
                              'a 2017 to 2022 target code has no 2022 node'),
    'target_leaf_dropped': (table(NODES, leaf_dropped),
                            'a 2017 to 2022 target code has no 2022 node'),
    'node_id_prefix': (table(NODES, prefix_lost), f'{NODES}: a node ID lacks the prefix'),
    'node_id_level': (table(NODES, level_lost), f'{NODES}: a node ID lacks the prefix'),
    'node_id_missing': (table(NODES, id_missing), f'{NODES}: a node ID lacks the prefix'),
}


@pytest.mark.parametrize('mutation', list(MORE_REFUSALS))
def test_select_codes_refuses_each_further_check(codes, tmp_path, mutation):
    refuse(codes, tmp_path, *MORE_REFUSALS[mutation])


def test_only_the_2017_to_2022_rows_are_checked(codes, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    pin = edit_table(directory, CONCORDANCE, other_pair_changed)
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    assert selected.crosswalk.equals(select(codes).crosswalk)


def test_select_codes_is_repeatable(codes):
    first, second = select(codes), select(codes)
    assert first == second
    assert first.nodes_2017.equals(second.nodes_2017)
    assert first.crosswalk.equals(second.crosswalk)


@pytest.mark.parametrize('field', ['data_dir', 'codes_run', 'codes_outputs_sha256',
                                   'outputs', 'nodes_2017', 'crosswalk', 'nodes_2022'])
def test_selected_codes_differ_when_a_field_differs(codes, field):
    selected = select(codes)
    other = {
        'data_dir': Path('another'),
        'codes_run': 'another',
        'codes_outputs_sha256': '0' * 64,
        'outputs': {},
        'nodes_2017': selected.nodes_2017.head(1),
        'crosswalk': selected.crosswalk.head(1),
        'nodes_2022': frozenset(),
    }[field]
    assert dataclasses.replace(selected, **{field: other}) != selected


def test_selected_codes_do_not_equal_another_type(codes):
    assert select(codes) != 'selection'


def test_selected_codes_are_frozen(codes):
    selected = select(codes)
    with pytest.raises(dataclasses.FrozenInstanceError):
        selected.nodes_2022 = frozenset()


def test_provenance_cites_the_pinned_inventory(codes):
    data_dir, run, pin = codes
    selected = select(codes)
    outputs = json.loads((data_dir / 'derived/codes' / run / 'outputs.json').read_text())
    provenance = selected.provenance()
    assert provenance == {'run_id': run, 'outputs_sha256': pin, 'outputs': outputs}
    assert set(provenance['outputs']) == bea_io_selection.INVENTORY_NAMES
    assert selected.outputs == outputs


def test_verify_accepts_an_unchanged_bundle(codes):
    assert select(codes).verify() is None


def test_verify_detects_a_later_change(codes, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    selected.verify()
    case_changed_byte(directory, run, pin)
    with pytest.raises(ValueError, match='selected codes tables changed'):
        selected.verify()


def test_verify_wraps_a_missing_bundle(codes, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    shutil.rmtree(directory)
    with pytest.raises(ValueError, match='selected codes tables changed'):
        selected.verify()


def stale_frames(selected):
    return {
        'nodes_2017': selected.nodes_2017.head(1),
        'crosswalk': selected.crosswalk.head(1),
        'nodes_2022': frozenset(),
        'outputs': {},
        'codes_outputs_sha256': '0' * 64,
    }


@pytest.mark.parametrize('field', ['nodes_2017', 'crosswalk', 'nodes_2022', 'outputs',
                                   'codes_outputs_sha256'])
def test_verify_refuses_a_selection_that_differs_from_the_bundle(codes, field):
    selected = select(codes)
    stale = dataclasses.replace(selected, **{field: stale_frames(selected)[field]})
    with pytest.raises(ValueError, match='selected codes tables changed'):
        stale.verify()


def test_select_codes_parses_the_pinned_inventory_bytes(codes, monkeypatch, tmp_path):
    data_dir, run, pin = codes
    root, directory = copy_bundle(data_dir, run, tmp_path)
    outputs = directory / 'outputs.json'
    expected = json.loads(outputs.read_bytes())
    original = Path.open
    opened = []

    def replace_after_open(path, *args, **kwargs):
        stream = original(path, *args, **kwargs)
        if path == outputs:
            opened.append(path)
            if len(opened) == 1:
                replacement = outputs.with_suffix('.replacement')
                replacement.write_bytes(b'{"untrusted": true}')
                replacement.replace(outputs)
        return stream

    monkeypatch.setattr(Path, 'open', replace_after_open)
    selected = bea_io_selection.select_codes(root, run, codes_outputs_sha256=pin)
    assert selected.outputs == expected
    assert opened == [outputs]
