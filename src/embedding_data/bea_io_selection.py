'''Select the pinned Stage 4 NAICS tables for the BEA input-output files.

Stage 15 reads three classification tables: `naics_native_nodes.parquet` (the NAICS 2017
nodes), `naics_concordance.parquet` (the 2017 to 2022 rows) and `naics_nodes.parquet` (the
NAICS 2022 node IDs). This selector authenticates the detached `outputs.json` pin, verifies
the bundle inventory, checks the schema version and the run identity, and reads those three
tables. It reads no ITA data and calls no Stage 10 or TRI selector.

The constants repeat Stage 4's on purpose, so that importing this module stays light.
`tests/test_bea_io_selection.py` ties each one to its Stage 4 source.
'''

import json
import re
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

import polars as pl

from embedding_data import target_io

RUN_ID = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
PIN = re.compile(r'[0-9a-f]{64}')
CODES_SCHEMA_VERSION = 'codes-ita-v1'
CODE_TABLES = ('naics_nodes', 'naics_edges', 'soc_nodes', 'soc_edges', 'naics_native_nodes',
               'naics_concordance', 'filing_rules', 'code_paths', 'filing_rule_labels',
               'filing_rule_membership', 'ita_naics_lookup', 'ita_300a_canonical')
INVENTORY_NAMES = {name + '.parquet' for name in CODE_TABLES} | {'inputs.json', 'report.json'}
NODE_SCHEMA = {'node_id': pl.String, 'system': pl.String, 'vintage': pl.Int64,
               'level': pl.String, 'code': pl.String, 'title': pl.String}
RELATION_SCHEMA = {'source_vintage': pl.Int64, 'target_vintage': pl.Int64,
                   'source_code': pl.String, 'target_code': pl.String,
                   'link_type': pl.String, 'source_file': pl.String}
NATIVE_FILE, CONCORDANCE_FILE, NODES_FILE = (
    'naics_native_nodes.parquet', 'naics_concordance.parquet', 'naics_nodes.parquet')
TABLE_FILES = (NATIVE_FILE, CONCORDANCE_FILE, NODES_FILE)
TABLE_SCHEMAS = {NATIVE_FILE: NODE_SCHEMA, CONCORDANCE_FILE: RELATION_SCHEMA,
                 NODES_FILE: NODE_SCHEMA}
LINK_TYPES = frozenset({'1:1', '1:m', 'm:1', 'm:m'})
NODE_PREFIX = 'naics:2022:national_industry:'


@dataclass(frozen=True)
class SelectedCodes:
    data_dir: Path
    codes_run: str
    codes_outputs_sha256: str
    outputs: dict
    nodes_2017: pl.DataFrame
    crosswalk: pl.DataFrame
    nodes_2022: frozenset[str]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, SelectedCodes):
            return NotImplemented
        return (self.data_dir == other.data_dir and self.codes_run == other.codes_run
                and self.codes_outputs_sha256 == other.codes_outputs_sha256
                and self.outputs == other.outputs and self.nodes_2022 == other.nodes_2022
                and self.nodes_2017.equals(other.nodes_2017)
                and self.crosswalk.equals(other.crosswalk))

    def verify(self) -> None:
        '''Reselect the pinned bundle and refuse any difference from this selection.'''
        try:
            current = select_codes(self.data_dir, self.codes_run,
                                   codes_outputs_sha256=self.codes_outputs_sha256)
        except (ValueError, OSError, pl.exceptions.PolarsError) as error:
            raise ValueError('selected codes tables changed') from error
        if current != self:
            raise ValueError('selected codes tables changed')

    def provenance(self) -> dict:
        '''The pinned run, its detached checksum and the inventory that the checksum covers.'''
        return {'run_id': self.codes_run, 'outputs_sha256': self.codes_outputs_sha256,
                'outputs': self.outputs}


def _object(value: object, label: str, *required: str) -> dict:
    if not isinstance(value, dict) or not set(required) <= set(value):
        raise ValueError(f'{label}: not an object with the required fields')
    return value


def _read_object(file: Path, *required: str) -> dict:
    return _object(json.loads(file.read_text()), file.name, *required)


def _scan(directory: Path, name: str, recorded: object) -> pl.LazyFrame:
    '''Open one table, and require its exact schema, row count and report.json record.'''
    record = _object(recorded, f'report.json {name}', 'rows', 'schema')
    frame = pl.scan_parquet(target_io.relative_file(directory, name))
    schema = frame.collect_schema()
    if list(schema.items()) != list(TABLE_SCHEMAS[name].items()):
        raise ValueError(f'{name}: ordered schema differs')
    if (record['rows'] != frame.select(pl.len()).collect().item()
            or record['schema'] != {column: str(dtype) for column, dtype in schema.items()}):
        raise ValueError(f'{name}: rows or schema differ from report.json')
    return frame


def select_codes(data_dir: Path, codes_run: str, *, codes_outputs_sha256: str) -> SelectedCodes:
    '''Authenticate the pinned codes bundle and read the NAICS tables that BEA needs.'''
    if not RUN_ID.fullmatch(codes_run):
        raise ValueError('unsafe selected run ID')
    if not PIN.fullmatch(codes_outputs_sha256):
        raise ValueError('invalid detached checksum')
    directory = target_io.relative_file(data_dir, f'derived/codes/{codes_run}')
    outputs_file = target_io.relative_file(directory, 'outputs.json')
    contents = outputs_file.read_bytes()
    if sha256(contents).hexdigest() != codes_outputs_sha256:
        raise ValueError('detached inventory checksum differs')
    outputs = json.loads(contents.decode('utf-8'))
    target_io.verify_inventory(directory, outputs, INVENTORY_NAMES)
    inputs = _read_object(directory / 'inputs.json', 'schema_version', 'run_id')
    report = _read_object(directory / 'report.json', 'schema_version', 'tables')
    if inputs['schema_version'] != CODES_SCHEMA_VERSION:
        raise ValueError('inputs.json: schema version differs')
    if report['schema_version'] != CODES_SCHEMA_VERSION:
        raise ValueError('report.json: schema version differs')
    if inputs['run_id'] != codes_run:
        raise ValueError('inputs.json: run identity differs')
    tables = _object(report['tables'], 'report.json tables', *TABLE_FILES)
    native, concordance, nodes = (_scan(directory, name, tables[name]) for name in TABLE_FILES)
    nodes_2017 = (native
                  .filter((pl.col('system') == 'naics') & (pl.col('vintage') == 2017))
                  .select('node_id', 'level', 'code').sort('code', 'level').collect())
    crosswalk = (concordance
                 .filter((pl.col('source_vintage') == 2017) & (pl.col('target_vintage') == 2022))
                 .select('source_code', 'target_code', 'link_type')
                 .sort('source_code', 'target_code', 'link_type').collect())
    ids = (nodes
           .filter((pl.col('system') == 'naics') & (pl.col('vintage') == 2022)
                   & (pl.col('level') == 'national_industry'))
           .select('node_id').collect().to_series().to_list())
    if not all(node_id is not None and node_id.startswith(NODE_PREFIX) for node_id in ids):
        raise ValueError(f'{NODES_FILE}: a node ID lacks the prefix')
    if not set(crosswalk['link_type']) <= LINK_TYPES:
        raise ValueError(f'{CONCORDANCE_FILE}: a 2017 to 2022 link type is not one of '
                         + ', '.join(sorted(LINK_TYPES)))
    leaf_codes = {node_id.removeprefix(NODE_PREFIX) for node_id in ids}
    if not set(crosswalk['target_code']) <= leaf_codes:
        raise ValueError(f'{CONCORDANCE_FILE}: a 2017 to 2022 target code has no 2022 node')
    return SelectedCodes(data_dir, codes_run, codes_outputs_sha256, outputs, nodes_2017,
                         crosswalk, frozenset(ids))
