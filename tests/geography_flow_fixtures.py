'''Synthetic Stage 9 aggregate files with independently supplied selection pins.'''

import json
import math
from dataclasses import asdict, replace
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
from embedding_data.acs_target_units import puma_unit
from embedding_data.geography_flow_evidence import EvidenceSelection
from embedding_data.geography_flow_prediction import PredictionSelection
from embedding_data.manifest import sha256_file
from embedding_data.target_contract import TARGET_SCHEMA

FIXTURE_RUN = 'fixture-geography-flow'
TABLE_SCHEMAS = {
    'targets_observed.parquet': TARGET_SCHEMA,
    'target_support.parquet': SUPPORT_SCHEMA,
    'target_units.parquet': UNIT_SCHEMA,
    'replicate_estimates.parquet': REPLICATE_SCHEMA,
}


PRODUCT_ID = '8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a'
PRODUCT = next(product for product in PRODUCTS if product.product_id == PRODUCT_ID)


def _unit(area_type, state):
    kind, unit = puma_unit(area_type, state, '00001')
    return {
        'unit_type': kind, 'unit': unit, 'kind': 'native_area', 'area_type': area_type,
        'state_fips': state, 'area_code': '00001', 'puma_vintage': 2020,
        'roles': ['residence'] if area_type == 'residence' else ['migration', 'workplace'],
        'area_lookup_ids': ['fixture-lookup'], 'factor_keys': ['fixture-factor'],
    }


def _aggregate_rows(flows):
    origins = sorted({row[0] for row in flows})
    destinations = sorted({row[1] for row in flows})
    origin_units = {state: _unit('residence', state) for state in origins}
    destination_units = {state: _unit('work_migration', state) for state in destinations}
    units = [*origin_units.values(), *destination_units.values()]
    observed, support, replicates = [], [], []
    for origin, dest, count, exact, denominator in flows:
        source, destination = origin_units[origin], destination_units[dest]
        for measure in ('forward_share', 'annual_average_total'):
            key = {
                'view': 'observed', 'source': 'acs', 'family': 'commuting_flow',
                'sample_set': PRODUCT.sample_set, 'vintage': PRODUCT.vintage,
                'universe': 'civilian_employed:strict', 'measure': measure,
                'unit_a_type': source['unit_type'], 'unit_a': source['unit'],
                'unit_b_type': destination['unit_type'], 'unit_b': destination['unit'],
            }
            mass, denom = float(exact) / 2, float(denominator) / 2
            value = mass / denom if measure == 'forward_share' else mass
            common = {'n_unweighted': count, 'flags': ['size_gate_pending']}
            observed.append(key | common | {'value': value, 'se': 0., 'se_method': 'replicate',
                                             'n_weighted': mass})
            pooled = key | common | {
                'point_status': 'defined', 'record_kind': 'cell', 'component_year': 0,
                'product_id': PRODUCT_ID, 'pool_divisor': 2, 'denominator_mass': denom,
                'cell_mass': mass, 'cell_weight_sum_exact': exact,
                'denominator_weight_sum_exact': denominator,
            }
            support.extend([pooled, pooled | {'component_year': 2023}])
            replicates.extend(key | {'product_id': PRODUCT_ID, 'replicate': k, 'estimate': value,
                                     'status': 'defined', 'pool_divisor': 2}
                              for k in range(1, 81))
    sibling = next(p for p in PRODUCTS if p.family == PRODUCT.family
                   and p.base_universe == PRODUCT.base_universe
                   and p.evidence_policy == 'sensitivity')
    other = {'universe': 'civilian_employed:sensitivity'}
    observed.append(observed[0] | other)
    support.append(support[0] | other | {'product_id': sibling.product_id})
    replicates.append(replicates[0] | other | {'product_id': sibling.product_id})
    return dict(zip(TABLE_SCHEMAS, (observed, support, units, replicates), strict=True))


def repin_evidence(selection: EvidenceSelection, *, update_tables: bool = True):
    directory = selection.data_root / 'derived/acs/targets' / selection.run_id
    inventory = {name: target_io.file_record(directory / name) for name in TABLE_SCHEMAS}
    if update_tables:
        report = json.loads((directory / 'report.json').read_text())
        report['tables'] = {
            Path(name).stem: {key: record[key] for key in ('rows', 'columns', 'schema')}
            for name, record in inventory.items()
        }
        target_io.write_json(directory / 'report.json', report)
    inventory['report.json'] = target_io.file_record(directory / 'report.json')
    manifest_path = directory / 'outputs.json'
    target_io.write_json(manifest_path, inventory)
    return replace(selection, outputs_sha256=sha256_file(manifest_path),
                   member_pins={name: record['sha256'] for name, record in inventory.items()})


DEFAULT_FLOWS = (
    ('01', '01', 31, '32', '128'), ('01', '02', 32, '96', '128'),
    ('02', '01', 40, '0.2', '0.2'),
)


def write_evidence(root: Path, *, flows=DEFAULT_FLOWS) -> EvidenceSelection:
    root = root.resolve()
    directory = root / 'derived/acs/targets' / FIXTURE_RUN
    directory.mkdir(parents=True)
    rows = _aggregate_rows(flows)
    for name, schema in TABLE_SCHEMAS.items():
        pl.DataFrame(rows[name], schema=schema).write_parquet(directory / name)
    target_io.write_json(directory / 'report.json', {
        'schema_version': SCHEMA_VERSION, 'run_id': FIXTURE_RUN,
        'products': [{'product': asdict(PRODUCT), 'target_rows': 2 * len(flows)}],
    })
    return repin_evidence(EvidenceSelection(root, FIXTURE_RUN, '', {}))


NATIVE_SCHEMA = {
    'unit_type': pl.String, 'state_fips': pl.String, 'area_code': pl.String,
    'puma_vintage': pl.Int64,
}
PREDICTION_SCHEMAS = {
    'frame.parquet': NATIVE_SCHEMA,
    'endpoint_map.parquet': NATIVE_SCHEMA | {
        'role': pl.String, 'feature_id': pl.String, 'unresolved_reason': pl.String,
    },
    'features.parquet': NATIVE_SCHEMA | {
        'role': pl.String, 'feature_id': pl.String, 'latitude_deg': pl.Float64,
        'longitude_deg': pl.Float64, 'jobs': pl.Float64, 'vector': pl.List(pl.Float64),
    },
}


def repin_predictors(selection: PredictionSelection) -> PredictionSelection:
    path = selection.root / 'package.json'
    envelope = json.loads(path.read_bytes())
    envelope['files'] = {
        name: {'size': (selection.root / name).stat().st_size,
               'sha256': sha256_file(selection.root / name)} for name in PREDICTION_SCHEMAS
    }
    target_io.write_json(path, envelope)
    return replace(selection, package_sha256=sha256_file(path))


def write_predictors(root: Path, *, extra_origins=()) -> PredictionSelection:
    root = root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    frame, maps, features = [], [], []
    for role, state, vector in [
        ('origin', '01', [1, 0]), ('origin', '02', [0, 1]),
        *(('origin', state, [1, 1]) for state in extra_origins),
        ('workplace', '01', [0, math.log(4), 1]),
        ('workplace', '02', [math.log(2), 0, 1]),
        ('workplace', '04', [math.log(4), math.log(2), 1]),
    ]:
        native = {
            'unit_type': 'residence_puma' if role == 'origin' else 'work_migration_puma',
            'state_fips': state, 'area_code': '00001', 'puma_vintage': 2020,
        }
        record = native | {'role': role, 'feature_id': f'{role}-{state}'}
        maps.append(record | {'unresolved_reason': None})
        features.append(record | {
            'latitude_deg': 0., 'longitude_deg': 0., 'jobs': 0. if role == 'workplace' else None,
            'vector': list(map(float, vector)),
        })
        if role == 'workplace':
            frame.append(native)
    for (name, schema), rows in zip(PREDICTION_SCHEMAS.items(),
                                    (frame[::-1], maps, features), strict=True):
        pl.DataFrame(rows, schema=schema).write_parquet(root / name)
    target_io.write_json(root / 'package.json', {
        'schema_version': 'geography-flow-fixture-v1', 'package_id': 'fixture-predictions',
        'package_version': '1', 'artifact_id': 'fixture-native-vectors', 'artifact_version': '1',
        'artifact_sha256': 'a' * 64, 'feature_sources': ['synthetic role features'],
        'training_lineage': 'synthetic vectors constructed independently of targets',
        'frame_id': 'fixture-domestic-workplaces', 'frame_version': '1',
        'eligibility_evidence': 'synthetic at-work non-home domestic workplace domain',
        'map_version': '1', 'predictor_version': '1', 'preprocessing_sha256': 'b' * 64,
        'prediction_code_sha256': 'c' * 64, 'reference_receipt': 'fixture distance-jobs fit',
        'point_receipt': 'fixture role points', 'jobs_receipt': 'fixture job counts',
        'calibration_receipt': {
            'source': 'independent synthetic OD counts', 'scope': 'matching native choice frame',
            'objective': 'conditional_likelihood', 'fit_order': ['reference', 'W'],
            'reference_version': '1', 'candidate_version': '1',
            'independence_evidence': 'independently constructed synthetic calibration inputs',
            'descriptive_overlap_evidence': 'no inputs from descriptive uses',
        },
        'alpha': 1., 'beta': 1., 'W': [[1., 0., 0.], [0., 1., 0.]],
    })
    return repin_predictors(PredictionSelection(root, ''))


# The below-floor destinations close the original denominators for the scoring example.
SCORE_FLOWS = (
    ('01', '01', 32, '2', '4'), ('01', '04', 31, '2', '4'),
    ('02', '01', 40, '1', '4'), ('02', '02', 80, '2', '4'), ('02', '04', 31, '1', '4'),
)


def write_opening(root: Path, *, flows=SCORE_FLOWS):
    return (write_evidence(root / 'evidence', flows=flows),
            write_predictors(root / 'predictors'), root / 'opening.jsonl')
