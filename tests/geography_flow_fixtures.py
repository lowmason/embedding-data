'''Synthetic Stage 9 aggregate files with independently supplied selection pins.'''

from dataclasses import asdict
from pathlib import Path

import polars as pl

from embedding_data import target_io
from embedding_data.acs_target_contract import (
    PRODUCTS,
    REPLICATE_SCHEMA,
    SCHEMA_VERSION,
    SUPPORT_SCHEMA,
    UNIT_SCHEMA,
)
from embedding_data.geography_flow_evidence import EvidenceSelection
from embedding_data.manifest import sha256_file
from embedding_data.target_contract import TARGET_SCHEMA

FIXTURE_RUN = 'fixture-geography-flow'
TABLE_SCHEMAS = {
    'targets_observed.parquet': TARGET_SCHEMA,
    'target_support.parquet': SUPPORT_SCHEMA,
    'target_units.parquet': UNIT_SCHEMA,
    'replicate_estimates.parquet': REPLICATE_SCHEMA,
}


def write_evidence(root: Path) -> EvidenceSelection:
    root = root.resolve()
    directory = root / 'derived/acs/targets' / FIXTURE_RUN
    directory.mkdir(parents=True)
    for name, schema in TABLE_SCHEMAS.items():
        pl.DataFrame(schema=schema).write_parquet(directory / name)
    inventory = {name: target_io.file_record(directory / name) for name in TABLE_SCHEMAS}
    target_io.write_json(directory / 'report.json', {
        'schema_version': SCHEMA_VERSION,
        'run_id': FIXTURE_RUN,
        'products': [{'product': asdict(product), 'target_rows': 0} for product in PRODUCTS],
        'tables': {Path(name).stem: record for name, record in inventory.items()},
    })
    inventory['report.json'] = target_io.file_record(directory / 'report.json')
    manifest_path = directory / 'outputs.json'
    target_io.write_json(manifest_path, inventory)
    member_pins = {name: record['sha256'] for name, record in inventory.items()}
    return EvidenceSelection(root, FIXTURE_RUN, sha256_file(manifest_path), member_pins)
