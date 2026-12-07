'''Build and replay pinned national OEWS staffing diagnostics.'''

import json
import os
import platform
import sys
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from embedding_data import acs_mapping_io, manifest, paths, target_io
from embedding_data.oews_staffing_cells import classify_cells, load_codes
from embedding_data.oews_staffing_coverage import profile_grain, published_targets
from embedding_data.oews_staffing_raw import read_release
from embedding_data.published_target_contract import write_published_targets
from embedding_data.vendor_link_codes import PIN, RUN_ID

ROOT = 'derived/oews/soc-staffing'
VERSION = 'oews-staffing-v1'
TABLES = {'source_cells.parquet'} | {
    f'{kind}_naics{grain}.parquet'
    for kind in ('cell_inventory', 'staffing_targets')
    for grain in (3, 4)
}
FILES = TABLES | {'inputs.json', 'report.json'}
MODULES = (
    '__init__',
    'acs_mapping_io',
    'geography_parsers',
    'geography_references',
    'ita_catalog',
    'ita_references',
    'ita_summary',
    'manifest',
    'oews_staffing',
    'oews_staffing_bundle',
    'oews_staffing_cells',
    'oews_staffing_coverage',
    'oews_staffing_raw',
    'osha_benchmark_download',
    'osha_encoding',
    'paths',
    'published_target_contract',
    'target_contract',
    'target_io',
    'vendor_link_codes',
)
SOFTWARE_FILES = ('pyproject.toml', 'uv.lock', *(f'src/embedding_data/{m}.py' for m in MODULES))


class ReplayMismatch(ValueError):
    '''Authenticated outputs disagree with recomputation.'''


def freeze_software():
    return {
        'files': {f: manifest.sha256_file(paths.PROJECT_ROOT / f) for f in SOFTWARE_FILES},
        'python': sys.version,
        'implementation': platform.python_implementation(),
        'dependencies': {dist.metadata['Name']: dist.version for dist in distributions()},
    }


def _object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError('duplicate JSON key')
    return result


def _read(file):
    result = json.loads(file.read_bytes(), object_pairs_hook=_object)
    if not isinstance(result, dict):
        raise ValueError(f'{file.name}: expected object')
    return result


def _canonical(obj):
    return json.dumps(obj, sort_keys=True, allow_nan=False)


def _sources(data_dir, release_sha256, codes_run, codes_outputs_sha256):
    workbook, layout = read_release(data_dir, release_sha256)
    naics, soc = load_codes(data_dir, codes_run, codes_outputs_sha256)
    upstream = _read(target_io.relative_file(data_dir, f'derived/codes/{codes_run}/inputs.json'))
    target_io.verify_raw(data_dir, upstream['raw'])
    source = upstream['source_parquet']
    file = target_io.relative_file(data_dir, source['path'])
    if manifest.sha256_file(file) != source['sha256'] or file.stat().st_size != source['size']:
        raise ValueError('changed Stage 4 source parquet')
    return workbook, layout, naics, soc


def _write(directory, sources):
    workbook, layout, naics, soc = sources
    cells = classify_cells(workbook, layout, naics, soc).sort('member', 'sheet', 'excel_row')
    cells.write_parquet(directory / 'source_cells.parquet')
    grains = {}
    for grain in (3, 4):
        grid, grains[str(grain)] = profile_grain(cells, naics, soc, layout, grain)
        grid.write_parquet(directory / f'cell_inventory_naics{grain}.parquet')
        write_published_targets(
            published_targets(grid, grain), directory / f'staffing_targets_naics{grain}.parquet'
        )
    target_io.write_json(directory / 'report.json', dict(schema_version=VERSION, grains=grains))


def _pins(inputs):
    return tuple(inputs[key] for key in ('release_sha256', 'codes_run', 'codes_outputs_sha256'))


def build(
    data_dir: Path, run_id: str, release_sha256: str, codes_run: str, codes_outputs_sha256: str
) -> Path:
    root = target_io.relative_file(data_dir, ROOT)
    final, staging = target_io.stage(root, run_id, data_dir)
    identity = staging.stat()
    inputs = dict(
        schema_version=VERSION,
        run_id=run_id,
        release_sha256=release_sha256,
        codes_run=codes_run,
        codes_outputs_sha256=codes_outputs_sha256,
        software=freeze_software(),
    )
    _write(staging, _sources(data_dir, *_pins(inputs)))
    target_io.write_json(staging / 'inputs.json', inputs)
    outputs = target_io.inventory(staging, sorted(FILES))
    target_io.write_json(staging / 'outputs.json', outputs)
    _sources(data_dir, *_pins(inputs))
    if inputs['software'] != freeze_software():
        raise ValueError('software changed during build')
    _inventory(staging, manifest.sha256_file(staging / 'outputs.json'))
    if not os.path.samestat(staging.stat(), identity):
        raise ValueError('staging directory replaced')
    acs_mapping_io.publish_directory(staging, final)
    return final


def _inventory(directory, pin):
    file = target_io.relative_file(directory, 'outputs.json')
    body = file.read_bytes()
    if not PIN.fullmatch(pin) or sha256(body).hexdigest() != pin:
        raise ValueError('detached inventory checksum differs')
    outputs = json.loads(body, object_pairs_hook=_object)
    if {f.name for f in directory.iterdir()} != FILES | {'outputs.json'} or set(outputs) != FILES:
        raise ValueError('unexpected artifact set')
    if _canonical(target_io.inventory(directory, sorted(FILES))) != _canonical(outputs):
        raise ValueError('artifact inventory differs')


def _load(data_dir, run_id, pin):
    if not RUN_ID.fullmatch(run_id):
        raise ValueError('unsafe run ID')
    directory = target_io.relative_file(data_dir, f'{ROOT}/{run_id}')
    _inventory(directory, pin)
    inputs = _read(directory / 'inputs.json')
    if (
        set(inputs)
        != {
            'schema_version',
            'run_id',
            'release_sha256',
            'codes_run',
            'codes_outputs_sha256',
            'software',
        }
        or inputs['run_id'] != run_id
        or inputs['schema_version'] != VERSION
        or not RUN_ID.fullmatch(inputs['codes_run'])
        or not all(PIN.fullmatch(inputs[k]) for k in ('release_sha256', 'codes_outputs_sha256'))
    ):
        raise ValueError('invalid bundle inputs')
    return directory, inputs


def _differences(left, right):
    differences = []
    for name in sorted(TABLES):
        first, second = (pl.read_parquet(d / name) for d in (left, right))
        if list(first.schema.items()) != list(second.schema.items()) or not first.equals(second):
            differences.append(name)
    if _canonical(_read(left / 'report.json')) != _canonical(_read(right / 'report.json')):
        differences.append('report.json')
    return differences


def verify_bundle(data_dir: Path, run_id: str, outputs_sha256: str) -> dict:
    directory, inputs = _load(data_dir, run_id, outputs_sha256)
    if inputs['software'] != freeze_software():
        raise ValueError('software differs from build')
    with TemporaryDirectory(prefix='oews-replay-') as tmp:
        scratch = Path(tmp)
        _write(scratch, _sources(data_dir, *_pins(inputs)))
        differences = _differences(directory, scratch)
    if differences:
        raise ReplayMismatch(f'replay differs: {differences}')
    _inventory(directory, outputs_sha256)
    return {'verified': True, 'run_id': run_id, 'outputs_sha256': outputs_sha256}


def compare_runs(
    data_dir: Path, left_id: str, left_sha256: str, right_id: str, right_sha256: str
) -> dict:
    left, first = _load(data_dir, left_id, left_sha256)
    right, second = _load(data_dir, right_id, right_sha256)
    differences = _differences(left, right)
    for inputs in (first, second):
        del inputs['run_id']
    if _canonical(first) != _canonical(second):
        differences.append('inputs.json')
    _inventory(left, left_sha256)
    _inventory(right, right_sha256)
    return {'equal': not differences, 'differences': differences}
