'''Build, authenticate and compare immutable BEA input-output bundles.'''

import json
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import tempfile
from datetime import UTC, date, datetime
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path

import polars as pl

from embedding_data import (
    bea_io_code_table,
    bea_io_layout,
    bea_io_raw,
    bea_io_reader,
    bea_io_targets,
    manifest,
    paths,
    target_io,
)
from embedding_data.bea_io_layout import Layout
from embedding_data.bea_io_selection import PIN, RUN_ID, SelectedCodes, select_codes
from embedding_data.bea_io_verifier_compat import REPAIRED_BUNDLE_FILE
from embedding_data.geography_references import occupied, safe_path
from embedding_data.published_target_contract import write_published_targets
from embedding_data.target_contract import TARGET_KEY_COLUMNS

TABLES = ('bea_io_use_targets', 'bea_io_codes', 'bea_io_totals')
FILES = (*(table + '.parquet' for table in TABLES), 'inputs.json', 'report.json')
CONTRACTS = {
    'codes': 'bea-io-codes-v1',
    'totals': 'bea-io-totals-v1',
    'targets': 'targets-published-v1',
    'layout': 'bea-io-layout-v1',
}
BUNDLE_SOURCE = 'src/embedding_data/bea_io_bundle.py'
VERIFIER_COMPAT_SOURCE = 'src/embedding_data/bea_io_verifier_compat.py'
LEGACY_BUNDLE_FILE = {
    'sha256': '28e2f835f95190dcdc85e2ca34ff901180c842706823c35bcb75c1c443adf4e9',
    'size': 20635,
}
SOFTWARE_FILES: tuple[str, ...] = (
    'pyproject.toml',
    'src/embedding_data/__init__.py',
    BUNDLE_SOURCE,
    'src/embedding_data/bea_io_code_table.py',
    'src/embedding_data/bea_io_layout.json',
    'src/embedding_data/bea_io_layout.py',
    'src/embedding_data/bea_io_raw.py',
    'src/embedding_data/bea_io_reader.py',
    'src/embedding_data/bea_io_selection.py',
    'src/embedding_data/bea_io_tables.py',
    'src/embedding_data/bea_io_targets.py',
    VERIFIER_COMPAT_SOURCE,
    'src/embedding_data/geography_parsers.py',
    'src/embedding_data/geography_references.py',
    'src/embedding_data/ita_catalog.py',
    'src/embedding_data/ita_references.py',
    'src/embedding_data/ita_summary.py',
    'src/embedding_data/manifest.py',
    'src/embedding_data/osha_benchmark_download.py',
    'src/embedding_data/osha_encoding.py',
    'src/embedding_data/paths.py',
    'src/embedding_data/published_target_contract.py',
    'src/embedding_data/target_contract.py',
    'src/embedding_data/target_io.py',
    'uv.lock',
)
SOFTWARE_ROOT = paths.PROJECT_ROOT
INPUT_FIELDS = {
    'run_id', 'contracts', 'codes', 'raw', 'snapshot', 'layout', 'rules', 'software',
    'execution',
}
GIT_COMMIT = re.compile(r'[0-9a-f]{40}(?:[0-9a-f]{24})?')
RULES = {
    'estimand': (
        'Input share divides the Use cell by the published industry intermediate total, and '
        'customer share divides it by the published commodity intermediate total.'
    ),
    'zero_cells': (
        'Blank cells and numeric zeros are counted separately and omitted from sparse targets.'
    ),
    'rounding_bound': (
        'The hard bound in millions of dollars is 0.5 × (k + 1) for k numeric interior cells, '
        'including numeric zeros and excluding blanks.'
    ),
    'naics_candidates': (
        'NAICS 2017 and 2022 candidates are unweighted, with published BEA values staying on '
        'the BEA commodity and industry axes.'
    ),
}
LIMITS = [
    'BEA values are estimates for the whole economy, not records. They carry no sampling error '
    'that BEA publishes, and no count.',
    'The table is at industry level, not firm level.',
    "The basis is commodity by industry. Each detail commodity carries its main industry's "
    'code, but an industry also makes secondary products. Before redefinitions, those stay in '
    'the industry that made them.',
    'At producer prices, trade and transport margins appear as purchases of trade and transport '
    'commodities. Wholesale, retail and transport therefore supply almost every industry.',
    'One BEA code often stands for several NAICS industries. A relation between two BEA codes is '
    'not a relation between any two of their NAICS members.',
    'The 2017 benchmark predates NAICS 2022. Its codes reach NAICS 2022 only through two '
    'concordances.',
    'Supply chain and look-alike read one table. For held-out judging they are one family. '
    'If one trains, the other cannot judge.',
    'The family is non-headline (owner, 2026-11-16).',
]


def run_directory(data_dir: Path, run_id: str) -> Path:
    '''Return the data-relative location of a valid run ID.'''
    if not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise ValueError('unsafe run ID')
    return paths.derived_dir(Path(data_dir), 'bea') / 'input-output' / run_id


def freeze_software() -> dict:
    '''Record source files, the Python identity and installed distributions.'''
    return {
        'files': {name: target_io.file_record(SOFTWARE_ROOT / name) for name in SOFTWARE_FILES},
        'python': platform.python_version(),
        'python_full': sys.version,
        'implementation': platform.python_implementation(),
        'dependencies': dict(sorted((dist.metadata['Name'], dist.version)
                                    for dist in distributions())),
        'uv_lock_sha256': manifest.sha256_file(SOFTWARE_ROOT / 'uv.lock'),
    }


def _replay_software(recorded: object) -> dict:
    '''Match the full software record, with one reviewed verifier replacement.'''
    current = freeze_software()
    frozen = _canonical(recorded)
    if frozen == _canonical(current):
        return current
    files = current['files']
    if files[BUNDLE_SOURCE] == REPAIRED_BUNDLE_FILE:
        historical_files = files | {BUNDLE_SOURCE: LEGACY_BUNDLE_FILE}
        del historical_files[VERIFIER_COMPAT_SOURCE]
        historical = current | {'files': historical_files}
        if frozen == _canonical(historical):
            return historical
    raise ValueError('executing software differs from the build')


def ordered_equal(first: pl.LazyFrame, second: pl.LazyFrame) -> dict:
    '''Compare schema order, row counts and values at each physical row position.'''
    schema = list(first.collect_schema().items())
    schema_equal = schema == list(second.collect_schema().items())
    first_rows = first.select(pl.len()).collect().item()
    second_rows = second.select(pl.len()).collect().item()
    values_equal = False
    if schema_equal and first_rows == second_rows:
        joined = first.with_row_index('_position').join(
            second.with_row_index('_position'), on='_position', how='full', coalesce=True,
            suffix='_second', validate='1:1',
        )
        different = pl.any_horizontal(
            [pl.col(name).ne_missing(pl.col(name + '_second')) for name, _ in schema],
        )
        values_equal = not joined.select(different.any()).collect().item()
    return {'schema_equal': schema_equal, 'values_equal': values_equal,
            'first_rows': first_rows, 'second_rows': second_rows}


def _same(comparison: dict) -> bool:
    return (comparison['schema_equal'] and comparison['values_equal']
            and comparison['first_rows'] == comparison['second_rows'])


def _execution() -> dict:
    def git(*args):
        return subprocess.check_output(
            ['git', *args], cwd=SOFTWARE_ROOT, text=True, stderr=subprocess.PIPE).strip()

    return {'commit': git('rev-parse', 'HEAD'),
            'dirty': bool(git('status', '--porcelain', '--untracked-files=normal')),
            'created_at': datetime.now(UTC).isoformat()}


def _canonical(value: object) -> str:
    return json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n'


def _unique_object(pairs: list) -> dict:
    if len({key for key, _ in pairs}) != len(pairs):
        raise ValueError('duplicate JSON key')
    return dict(pairs)


def _reject_constant(name: str) -> None:
    raise ValueError('non-finite JSON number')


def _read_object(file: Path, contents: bytes | None = None) -> tuple[dict, str]:
    if contents is None:
        if not file.is_file():
            raise ValueError(f'{file.name}: bundle JSON file is missing')
        contents = file.read_bytes()
    body = contents.decode('utf-8')
    try:
        value = json.loads(body, object_pairs_hook=_unique_object, parse_constant=_reject_constant)
    except json.JSONDecodeError:
        raise ValueError(f'{file.name}: not valid JSON') from None
    if not isinstance(value, dict):
        raise ValueError(f'{file.name}: not a JSON object')
    return value, body


def _read_json(file: Path) -> dict:
    value, body = _read_object(file)
    if body != _canonical(value):
        raise ValueError(f'{file.name}: not canonical JSON')
    return value


def _require_file_set(directory: Path) -> None:
    if {file.name for file in directory.iterdir()} != {*FILES, 'outputs.json'}:
        raise ValueError('bundle file set differs')


def _read_inventory(directory: Path, outputs_file: Path, contents: bytes | None = None) -> dict:
    _require_file_set(directory)
    inventory, body = _read_object(outputs_file, contents)
    if any(not isinstance(record, dict) for record in inventory.values()):
        raise ValueError('output inventory records are malformed')
    target_io.verify_inventory(directory, inventory, set(FILES))
    if _canonical(inventory) != _canonical(target_io.inventory(directory, list(FILES))):
        raise ValueError('output inventory records differ')
    if body != _canonical(inventory):
        raise ValueError('outputs.json: not canonical JSON')
    return inventory


def _compute(
    directory: Path, files: dict[str, Path], selected: SelectedCodes, layout: Layout,
    snapshot: date,
) -> dict:
    '''Compute, validate and serialize the tables and return their replayable report.'''
    use = bea_io_reader.read_use(files['use-detail'], layout.use)
    concordance = bea_io_reader.read_concordance(files['concordance'], layout.concordance)
    gaps = bea_io_reader.line_gaps(use, layout.use)
    bea_io_targets.check_gaps(gaps)
    codes = bea_io_code_table.build_code_table(
        use, concordance, selected, partial_marker=layout.concordance.partial_marker,
    )
    bea_io_code_table.validate_code_table(codes)
    targets = bea_io_targets.build_targets(use, layout.use, codes, snapshot=snapshot)
    totals = bea_io_targets.build_totals(use)
    bea_io_targets.validate_products(targets, codes, totals, use)

    frames = (targets.sort(TARGET_KEY_COLUMNS), codes, totals)
    table_files = [directory / (name + '.parquet') for name in TABLES]
    records = [write_published_targets(targets, table_files[0])]
    for frame, file in zip(frames[1:], table_files[1:], strict=True):
        frame.write_parquet(file)
        records.append(target_io.file_record(file))

    serialized = [pl.read_parquet(file) for file in table_files]
    bea_io_targets.validate_products(*serialized, use)
    for name, before, after in zip(TABLES, frames, serialized, strict=True):
        if not _same(ordered_equal(before.lazy(), after.lazy())):
            raise ValueError(f'{name}: serialized table differs from the computed table')

    return {
        'contracts': CONTRACTS,
        'snapshot': snapshot.isoformat(),
        'codes': bea_io_code_table.code_table_report(codes, use, concordance),
        'use': bea_io_targets.targets_report(use, codes, targets, gaps),
        'tables': dict(zip(TABLES, records, strict=True)),
        'limits': LIMITS,
        'universe': bea_io_targets.universe(snapshot),
        'headline': 'non_headline',
    }


def _inputs(
    run_id: str, selected: SelectedCodes, raw: list[dict], snapshot: date, layout: Layout,
    software: dict, execution: dict,
) -> dict:
    return {
        'run_id': run_id,
        'contracts': CONTRACTS,
        'codes': selected.provenance(),
        'raw': raw,
        'snapshot': snapshot.isoformat(),
        'layout': bea_io_layout.layout_json(layout),
        'rules': RULES,
        'software': software,
        'execution': execution,
    }


def _directory_identity(directory: Path) -> tuple[int, int] | None:
    try:
        info = directory.lstat()
    except FileNotFoundError:
        return None
    if not stat.S_ISDIR(info.st_mode):
        return None
    return info.st_dev, info.st_ino


def _require_owned_stage(staging: Path, identity: tuple[int, int]) -> None:
    if _directory_identity(staging) != identity:
        raise ValueError('staging directory changed')


def _write_stage_json(staging_fd: int, name: str, value: object) -> None:
    descriptor = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666, dir_fd=staging_fd)
    with os.fdopen(descriptor, 'w', encoding='utf-8') as file:
        file.write(_canonical(value))


def build(
    data_dir: Path, run_id: str, *, codes_run: str, codes_outputs_sha256: str, snapshot: date,
    layout: Layout | None = None,
) -> dict:
    '''Publish a new run after all checks and return its detached inventory pin.'''
    data_dir = Path(data_dir)
    final, staging = target_io.stage(run_directory(data_dir, run_id).parent, run_id, data_dir)
    identity = _directory_identity(staging)
    if identity is None:
        raise ValueError('staging directory changed')
    staging_fd = None
    try:
        software = freeze_software()
        layout = bea_io_layout.load_layout() if layout is None else layout
        selected = select_codes(data_dir, codes_run, codes_outputs_sha256=codes_outputs_sha256)
        files = bea_io_raw.select_files(data_dir, snapshot)
        raw = bea_io_raw.citations(data_dir, files)
        report = _compute(staging, files, selected, layout, snapshot)
        inputs = _inputs(run_id, selected, raw, snapshot, layout, software, _execution())
        _require_owned_stage(staging, identity)
        staging_fd = os.open(staging, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        opened = os.fstat(staging_fd)
        if (opened.st_dev, opened.st_ino) != identity:
            raise ValueError('staging directory changed')
        _write_stage_json(staging_fd, 'inputs.json', inputs)
        _write_stage_json(staging_fd, 'report.json', report)

        selected.verify()
        if freeze_software() != software:
            raise ValueError('executing software changed before publication')
        current_files = bea_io_raw.select_files(data_dir, snapshot)
        if bea_io_raw.citations(data_dir, current_files) != raw:
            raise ValueError('cited raw provenance changed before publication')

        _require_owned_stage(staging, identity)
        outputs_file = staging / 'outputs.json'
        _write_stage_json(staging_fd, 'outputs.json', target_io.inventory(staging, list(FILES)))
        _require_owned_stage(staging, identity)
        _require_file_set(staging)
        safe_path(final, data_dir)
        if occupied(final):
            raise ValueError('final run name already exists')
        pin = manifest.sha256_file(outputs_file)
        _require_owned_stage(staging, identity)
        staging.rename(final)
        return {'run_id': run_id, 'directory': str(final), 'outputs_sha256': pin}
    finally:
        if staging_fd is not None:
            os.close(staging_fd)
        if _directory_identity(staging) == identity:
            safe_path(staging, data_dir)
            shutil.rmtree(staging)


def _validate_execution(execution: object) -> None:
    if not isinstance(execution, dict) or set(execution) != {'commit', 'dirty', 'created_at'}:
        raise ValueError('recorded execution is malformed')
    commit = execution['commit']
    if not isinstance(commit, str) or GIT_COMMIT.fullmatch(commit) is None:
        raise ValueError('recorded execution commit is malformed')
    if not isinstance(execution['dirty'], bool):
        raise ValueError('recorded execution dirty status is malformed')
    try:
        created_at = datetime.fromisoformat(execution['created_at'])
    except (TypeError, ValueError):
        raise ValueError('recorded execution creation timestamp is malformed') from None
    if created_at.utcoffset() is None:
        raise ValueError('recorded execution creation timestamp has no time zone')


def _recorded(inputs: dict) -> tuple[str, str, date]:
    if set(inputs) != INPUT_FIELDS:
        raise ValueError('recorded inputs are malformed')
    try:
        codes_run = inputs['codes']['run_id']
        codes_pin = inputs['codes']['outputs_sha256']
        snapshot = date.fromisoformat(inputs['snapshot'])
    except (KeyError, TypeError, ValueError):
        raise ValueError('recorded inputs are malformed') from None
    if not isinstance(codes_run, str) or not isinstance(codes_pin, str):
        raise ValueError('recorded inputs are malformed')
    if not isinstance(inputs['raw'], list) or any(
        not isinstance(record, dict) or not isinstance(record.get('path'), str)
        for record in inputs['raw']
    ):
        raise ValueError('recorded raw citations are malformed')
    _validate_execution(inputs['execution'])
    return codes_run, codes_pin, snapshot


def verify_bundle(
    directory: Path, data_dir: Path, *, expected_outputs_sha256: str,
    layout: Layout | None = None,
) -> dict:
    '''Authenticate a published run with its detached pin and replay the selection offline.'''
    directory, data_dir = Path(directory), Path(data_dir)
    if directory.name.endswith('.part'):
        raise ValueError('an interrupted bundle is not published')
    if not isinstance(expected_outputs_sha256, str) or not PIN.fullmatch(expected_outputs_sha256):
        raise ValueError('invalid detached checksum')
    outputs_file = target_io.relative_file(directory, 'outputs.json')
    if not outputs_file.is_file():
        raise ValueError('detached inventory checksum differs')
    contents = outputs_file.read_bytes()
    if sha256(contents).hexdigest() != expected_outputs_sha256:
        raise ValueError('detached inventory checksum differs')
    inventory = _read_inventory(directory, outputs_file, contents)
    inputs = _read_json(directory / 'inputs.json')
    report = _read_json(directory / 'report.json')
    if inputs.get('run_id') != directory.name or not RUN_ID.fullmatch(directory.name):
        raise ValueError('recorded run ID differs from the directory')
    if inputs.get('contracts') != CONTRACTS or report.get('contracts') != CONTRACTS:
        raise ValueError('contract versions differ')
    layout = bea_io_layout.load_layout() if layout is None else layout
    if _canonical(inputs.get('layout')) != _canonical(bea_io_layout.layout_json(layout)):
        raise ValueError('recorded layout differs from the supplied layout')
    software = _replay_software(inputs.get('software'))
    codes_run, codes_pin, snapshot = _recorded(inputs)
    target_io.verify_raw(data_dir, inputs['raw'])

    with tempfile.TemporaryDirectory() as temporary:
        scratch = Path(temporary)
        selected = select_codes(data_dir, codes_run, codes_outputs_sha256=codes_pin)
        files = bea_io_raw.select_files(data_dir, snapshot)
        raw = bea_io_raw.citations(data_dir, files)
        rebuilt = _compute(scratch, files, selected, layout, snapshot)
        for name in TABLES:
            filename = name + '.parquet'
            published = pl.scan_parquet(directory / filename)
            replay = pl.scan_parquet(scratch / filename)
            if not _same(ordered_equal(published, replay)):
                raise ValueError(f'{name}: published table differs from the recomputation')
            # The report describes the authenticated published encoding.
            record = inventory[filename]
            rebuilt['tables'][name].update(sha256=record['sha256'], size=record['size'])
        if _canonical(rebuilt) != _canonical(report):
            raise ValueError('published report differs from the recomputation')
        expected = _inputs(directory.name, selected, raw, snapshot, layout, software,
                           inputs['execution'])
        if _canonical(expected) != _canonical(inputs):
            raise ValueError('recorded inputs differ from the recomputation')
    return {
        'run_id': directory.name,
        'outputs_sha256': expected_outputs_sha256,
        'snapshot': snapshot.isoformat(),
        'rows': {name: report['tables'][name]['rows'] for name in TABLES},
    }


def compare_runs(first: Path, second: Path) -> dict:
    '''Check logical equality in physical row order without a detached pin.'''
    first, second = Path(first), Path(second)
    for directory in (first, second):
        if directory.name.endswith('.part') or not directory.is_dir():
            raise ValueError('compared bundles must be published')
        _read_inventory(directory, target_io.relative_file(directory, 'outputs.json'))
    tables = {
        name: ordered_equal(pl.scan_parquet(first / (name + '.parquet')),
                            pl.scan_parquet(second / (name + '.parquet')))
        for name in TABLES
    }
    report_equal = (_canonical(_read_json(first / 'report.json'))
                    == _canonical(_read_json(second / 'report.json')))
    first_inputs, second_inputs = (_read_json(path / 'inputs.json') for path in (first, second))
    for inputs in (first_inputs, second_inputs):
        inputs.pop('run_id', None)
        inputs.pop('execution', None)
    inputs_equal = _canonical(first_inputs) == _canonical(second_inputs)
    return {
        'equal': inputs_equal and report_equal and all(_same(item) for item in tables.values()),
        'tables': tables,
        'report_equal': report_equal,
        'inputs_equal': inputs_equal,
        'trust_established': False,
    }
