'''The Stage 9 guard (`scripts/stage9_guard.py`): measurement primitives, the guarded child and
the supervisor.

Every data root, manifest, phase log, control directory and git repository is synthetic and
lives under `tmp_path`. No test reads the real host's free space: `free_bytes` runs against a
fake `os.statvfs`, and every supervisor, preflight and CLI test injects a `free_bytes` probe
that answers only for the data root and the temporary directory. Git helpers drop git's
repository-local variables, because the commit hook runs these tests with `GIT_INDEX_FILE` set
to this worktree's index.

The supervisor runs in the test process. Every supervisor call runs under `time_limit`, a
SIGALRM timer, so a broken stop rule fails the test instead of hanging it, and every stand-in
whose command line names the run's control directory is killed in a `finally`. Stops that
would race the stand-in's start (a disk floor, the deadline) fire only once the stand-in's
`ready` marker exists, through gated probes.

Children: the memory tests start short `python -c` children, the child tests start the stand-ins
of `tests/stage9_guard_children.py` with `TEST_TOKEN`, and `run_child` runs only in a fresh
interpreter, because it installs process-wide signal handlers, hooks, `faulthandler` dumps and a
watch thread. Its spec travels in a file, so no token appears on its command line. Only
`test_live_child_command_line_is_visible` starts a child with `CHILD_TOKEN`, for one `ps` check,
and kills it at once. Every child is killed in a `finally`, and every wait has a time limit.

The dry run at the end supervises the real `build` and `verify` on the synthetic V12 fixture
chain. A module-scoped fixture seeds the chain once. The fixture patches reference registries in
this process, so the child is `tests/stage9_guard_fixture_child.py`, which restores them and then
calls `run_child` with `TEST_TOKEN`. Each dry-run test runs a real build, and together they take
about 3 minutes, so `tests/conftest.py` marks them slow.
'''

import dataclasses
import errno
import hashlib
import itertools
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = str(PROJECT_ROOT / 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import stage9_guard as guard  # noqa: E402

MiB = 1024 ** 2
NEW_RUN = 'stage9_acs_targets_20261124_r4'
CHILDREN = str(PROJECT_ROOT / 'tests' / 'stage9_guard_children.py')
GUARD_SCRIPT = str(PROJECT_ROOT / 'scripts' / 'stage9_guard.py')
SENTINEL = 'SENTINEL-4f1c-value'
FAILURE_KEYS = {'class', 'errno', 'frames', 'chain'}


# Shared helpers.

def clean_git_environment():
    local = subprocess.check_output(['git', 'rev-parse', '--local-env-vars'], text=True).split()
    return {key: value for key, value in os.environ.items() if key not in local}


def git(repository, *args):
    command = ['git', '-c', 'user.name=Guard Test', '-c', 'user.email=guard@example.invalid',
               '-c', 'core.hooksPath=/dev/null', '-c', 'commit.gpgsign=false', *args]
    return subprocess.run(command, cwd=repository, env=clean_git_environment(), check=True,
                          capture_output=True, text=True).stdout


def make_repository(path, content='tracked\n'):
    path.mkdir()
    git(path, 'init', '-q')
    (path / 'tracked.txt').write_text(content)
    git(path, 'add', 'tracked.txt')
    git(path, 'commit', '-qm', 'Initial')
    return path


@contextmanager
def standin(code, *args):
    '''Start `python -c code` with piped stdin and stdout, and kill it on the way out.'''
    process = subprocess.Popen([sys.executable, '-c', code, *args], stdin=subprocess.PIPE,
                               stdout=subprocess.PIPE, text=True)
    try:
        yield process
    finally:
        process.kill()
        process.wait()


def read_line(process, timeout=60.0):
    ready, _, _ = select.select([process.stdout], [], [], timeout)
    assert ready, 'the stand-in child did not answer in time'
    return process.stdout.readline().strip()


def signal_child(process):
    process.stdin.write('\n')
    process.stdin.flush()


def resident_bytes(pid):
    return int(subprocess.check_output(['ps', '-o', 'rss=', '-p', str(pid)], text=True)) * 1024


def write_tree(root, files):
    '''Write `{relative path: bytes}` under `root`; a value of `None` makes a directory.'''
    for relative, content in files.items():
        path = root / relative
        if content is None:
            path.mkdir(parents=True, exist_ok=True)
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)


# Constants.

def test_constants_name_the_preserved_runs_and_controls():
    assert guard.GiB == 1024 ** 3
    assert guard.OLD_RUN_IDS == (
        'stage9_acs_targets_20261019_r1',
        'stage9_acs_targets_20261021_r2',
        'stage9_acs_targets_20261021_r3',
    )
    assert guard.OLD_CONTROL_IDS == (
        'stage9_acceptance_20261019_r1',
        'stage9_acceptance_20261021_r2',
        'stage9_acceptance_20261021_r3',
    )


# Standard library only.

IMPORT_GUARD = """
import json, sys
sys.path.insert(0, sys.argv[1])
import stage9_guard
print(json.dumps(sorted(sys.modules)))
"""


def test_importing_the_guard_loads_no_polars_or_embedding_data():
    output = subprocess.run([sys.executable, '-I', '-c', IMPORT_GUARD, SCRIPTS], check=True,
                            capture_output=True, text=True, timeout=60).stdout
    modules = json.loads(output)
    assert 'stage9_guard' in modules
    assert not [name for name in modules if name == 'polars' or name.startswith('polars.')]
    assert not [name for name in modules
                if name == 'embedding_data' or name.startswith('embedding_data.')]


# Physical footprint.

ALLOCATE = """
import sys
print('ready', flush=True)
sys.stdin.readline()
block = b'\\x01' * (512 * 1024 ** 2)
print('allocated', flush=True)
sys.stdin.readline()
"""

MAP_FILE = """
import mmap, sys
print('ready', flush=True)
sys.stdin.readline()
with open(sys.argv[1], 'rb') as file:
    view = mmap.mmap(file.fileno(), 0, prot=mmap.PROT_READ)
total = sum(view[offset] for offset in range(0, len(view), mmap.PAGESIZE))
print('mapped', flush=True)
sys.stdin.readline()
"""


def test_footprint_grows_with_allocation():
    with standin(ALLOCATE) as process:
        assert read_line(process) == 'ready'
        before = guard.phys_footprint(process.pid)
        signal_child(process)
        assert read_line(process) == 'allocated'
        after = guard.phys_footprint(process.pid)
    assert after - before >= 400 * 1024 ** 2


def test_footprint_excludes_clean_file_backed_pages(tmp_path):
    '''Resident size grows when a mapped file is read; the physical footprint does not.'''
    sparse = tmp_path / 'sparse.bin'
    with sparse.open('wb') as file:
        file.truncate(256 * MiB)
    with standin(MAP_FILE, str(sparse)) as process:
        assert read_line(process) == 'ready'
        footprint_before = guard.phys_footprint(process.pid)
        resident_before = resident_bytes(process.pid)
        signal_child(process)
        assert read_line(process) == 'mapped'
        footprint_after = guard.phys_footprint(process.pid)
        resident_after = resident_bytes(process.pid)
    assert resident_after - resident_before >= 128 * MiB
    assert footprint_after - footprint_before < 64 * MiB


def test_footprint_of_own_process_is_a_positive_int():
    footprint = guard.phys_footprint(os.getpid())
    assert type(footprint) is int and footprint > 0


def test_footprint_of_reaped_pid_raises():
    process = subprocess.Popen([sys.executable, '-c', 'pass'])
    process.wait()
    reaped_pid = process.pid
    with pytest.raises(ProcessLookupError):
        guard.phys_footprint(reaped_pid)


# Free disk and watched volumes.

def test_free_bytes_is_available_blocks_times_fragment_size(monkeypatch, tmp_path):
    seen = []

    def fake_statvfs(path):
        seen.append(Path(path))
        # f_bsize, f_frsize, f_blocks, f_bfree, f_bavail, f_files, f_ffree, f_favail, ...
        return os.statvfs_result((8192, 4096, 1000, 700, 600, 50, 40, 30, 0, 255))

    monkeypatch.setattr(os, 'statvfs', fake_statvfs)
    assert guard.free_bytes(tmp_path) == 600 * 4096
    assert seen == [tmp_path]


def test_watched_volumes_records_both(tmp_path):
    assert set(guard.watched_volumes(tmp_path, Path(tempfile.gettempdir()))) == {
        'data', 'temp', 'same_device'}


def test_watched_volumes_resolves_both_paths_on_one_device(tmp_path):
    temp = Path(tempfile.gettempdir())
    assert os.stat(tmp_path).st_dev == os.stat(temp).st_dev
    assert guard.watched_volumes(tmp_path, temp) == {
        'data': os.path.realpath(tmp_path),
        'temp': os.path.realpath(temp),
        'same_device': True,
    }


def test_watched_volumes_tells_two_devices_apart(tmp_path):
    other = Path('/dev')
    assert os.stat(tmp_path).st_dev != os.stat(other).st_dev
    assert guard.watched_volumes(tmp_path, other)['same_device'] is False


# Git state.

def test_git_state_of_a_clean_repository(tmp_path):
    repository = make_repository(tmp_path / 'repository')
    head = git(repository, 'rev-parse', 'HEAD').strip()
    assert guard.git_state(repository) == {'head': head, 'porcelain': ''}


def test_git_state_lists_changes_even_when_untracked_files_are_hidden(tmp_path):
    repository = make_repository(tmp_path / 'repository')
    git(repository, 'config', 'status.showUntrackedFiles', 'no')
    (repository / 'tracked.txt').write_text('changed\n')
    (repository / 'loose.txt').write_text('loose\n')
    state = guard.git_state(repository)
    assert state['porcelain'] == ' M tracked.txt\n?? loose.txt\n'


def test_git_state_ignores_a_hook_repository_environment(tmp_path, monkeypatch):
    outer = make_repository(tmp_path / 'outer', content='outer\n')
    (outer / 'outer-loose.txt').write_text('loose\n')
    inner = make_repository(tmp_path / 'inner', content='inner\n')
    inner_head = git(inner, 'rev-parse', 'HEAD').strip()
    assert inner_head != git(outer, 'rev-parse', 'HEAD').strip()
    monkeypatch.setenv('GIT_DIR', str(outer / '.git'))
    monkeypatch.setenv('GIT_WORK_TREE', str(outer))
    monkeypatch.setenv('GIT_INDEX_FILE', str(outer / '.git' / 'index'))
    assert guard.git_state(inner) == {'head': inner_head, 'porcelain': ''}


def test_git_state_does_not_rewrite_the_index(tmp_path):
    repository = make_repository(tmp_path / 'repository')
    tracked = repository / 'tracked.txt'
    later = tracked.stat().st_mtime + 10
    os.utime(tracked, (later, later))
    index = repository / '.git' / 'index'
    before = index.read_bytes()
    assert guard.git_state(repository)['porcelain'] == ''
    assert index.read_bytes() == before


# Raw manifest prefix.

def entry(path):
    return json.dumps({'path': path, 'sha256': '0' * 64, 'size': 1}) + '\n'


BASE_ENTRIES = (entry('acs/core/usa_00001/extract.json')
                + entry('acs/core/usa_00001/usa_00001.csv.gz')
                + entry('acs/core/usa_00001/usa_00001.xml'))
WRITTEN = ['derived/acs/targets/' + NEW_RUN, 'derived/acs/target-controls/' + NEW_RUN + '-guard']


def manifest_with(tmp_path, text):
    manifest = tmp_path / 'manifest.jsonl'
    manifest.write_text(text)
    return manifest


def check(tmp_path, before, after, written=WRITTEN):
    manifest = manifest_with(tmp_path, before)
    prefix = guard.manifest_prefix(manifest)
    manifest.write_text(after)
    return guard.check_manifest_prefix(manifest, prefix, written)


def test_manifest_prefix_records_length_and_hash(tmp_path):
    manifest = manifest_with(tmp_path, BASE_ENTRIES)
    data = BASE_ENTRIES.encode()
    assert guard.manifest_prefix(manifest) == {
        'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def test_manifest_prefix_detects_rewrite_and_allows_append(tmp_path):
    appended = BASE_ENTRIES + entry('osha/summary/2025/ITA_Summary_2025.csv')
    assert check(tmp_path, BASE_ENTRIES, appended) == {
        'prefix_equal': True, 'appended_lines': 1, 'names_written_path': False}
    rewritten = 'X' + BASE_ENTRIES[1:]
    assert check(tmp_path, BASE_ENTRIES, rewritten)['prefix_equal'] is False
    names_run = BASE_ENTRIES + entry('derived/acs/targets/' + NEW_RUN + '/outputs.json')
    assert check(tmp_path, BASE_ENTRIES, names_run) == {
        'prefix_equal': True, 'appended_lines': 1, 'names_written_path': True}


def test_manifest_prefix_unchanged_has_no_appended_line(tmp_path):
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES) == {
        'prefix_equal': True, 'appended_lines': 0, 'names_written_path': False}


def test_manifest_prefix_refuses_truncation_and_a_rewritten_last_byte(tmp_path):
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES[:-1])['prefix_equal'] is False
    assert check(tmp_path, BASE_ENTRIES, '')['prefix_equal'] is False
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES[:-1] + ' ')['prefix_equal'] is False


def test_manifest_prefix_finds_a_written_path_on_any_appended_line(tmp_path):
    appended = (BASE_ENTRIES + entry('osha/a.csv')
                + entry('derived/acs/target-controls/' + NEW_RUN + '-guard/result.json')
                + entry('osha/b.csv'))
    assert check(tmp_path, BASE_ENTRIES, appended) == {
        'prefix_equal': True, 'appended_lines': 3, 'names_written_path': True}


def test_manifest_prefix_matches_a_written_prefix_only_at_the_path_start(tmp_path):
    inside = entry('acs/core/derived/acs/targets/' + NEW_RUN + '/x.csv')
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES + inside)['names_written_path'] is False
    scratch = entry('derived/acs/targets/' + NEW_RUN + '-scratch-k2x9/rows.csv')
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES + scratch)['names_written_path'] is True


def test_manifest_prefix_counts_a_partial_last_line(tmp_path):
    partial = BASE_ENTRIES + entry('osha/a.csv') + '{"path": "osha/b'
    assert check(tmp_path, BASE_ENTRIES, partial) == {
        'prefix_equal': True, 'appended_lines': 2, 'names_written_path': False}


def test_manifest_prefix_searches_a_line_without_a_path_field(tmp_path):
    broken = '{"path": "derived/acs/targets/' + NEW_RUN + '/outputs.js'
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES + broken)['names_written_path'] is True
    other = json.dumps({'note': 'derived/acs/targets/' + NEW_RUN}) + '\n'
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES + other)['names_written_path'] is True
    unrelated = json.dumps({'path': 7}) + '\n'
    assert check(tmp_path, BASE_ENTRIES, BASE_ENTRIES + unrelated)['names_written_path'] is False


# Preserved inventory of r1 to r3.

OLD_TARGET_FILES = {
    'stage9_acs_targets_20261019_r1.part': None,
    'stage9_acs_targets_20261019_r1.part/inputs.json': b'{"run": 1}',
    'stage9_acs_targets_20261019_r1.part/.scratch/rows.csv': b'a,b\n1,2\n',
    'stage9_acs_targets_20261019_r1-scratch-w7xqvgqx/part-0.parquet': b'PAR1' * 3,
    'stage9_acs_targets_20261021_r2.part': None,
    'stage9_acs_targets_20261021_r3-scratch-djfgde6y/empty': None,
    'stage9_acs_targets_20261021_r3.log': b'r3 log\n',
}
OLD_CONTROL_FILES = {
    'stage9_acceptance_20261019_r1/freeze.json': b'{"pin": "x"}',
    'stage9_acceptance_20261021_r3/nested/deep/receipt.json': b'{}',
    'stage9_acceptance_20261021_r2': None,
}
NEW_TARGET_FILES = {
    NEW_RUN + '/outputs.json': b'{}',
    NEW_RUN + '.part/inputs.json': b'{}',
    NEW_RUN + '-scratch-y/x.csv': b'x',
}
NEW_CONTROL_FILES = {
    NEW_RUN + '-guard/result.json': b'{}',
    'stage9_acceptance_20261019_r1-extra/freeze.json': b'{}',
    'stage9_acceptance_20261124_r4/freeze.json': b'{}',
}


def seed_runs(data_dir):
    targets = data_dir / 'derived/acs/targets'
    controls = data_dir / 'derived/acs/target-controls'
    write_tree(targets, OLD_TARGET_FILES | NEW_TARGET_FILES)
    write_tree(controls, OLD_CONTROL_FILES | NEW_CONTROL_FILES)


def expected_inventory(data_dir, relatives):
    return {relative: os.lstat(data_dir / relative).st_size for relative in relatives}


OLD_PATHS = [
    'derived/acs/targets/stage9_acs_targets_20261019_r1.part',
    'derived/acs/targets/stage9_acs_targets_20261019_r1.part/inputs.json',
    'derived/acs/targets/stage9_acs_targets_20261019_r1.part/.scratch',
    'derived/acs/targets/stage9_acs_targets_20261019_r1.part/.scratch/rows.csv',
    'derived/acs/targets/stage9_acs_targets_20261019_r1-scratch-w7xqvgqx',
    'derived/acs/targets/stage9_acs_targets_20261019_r1-scratch-w7xqvgqx/part-0.parquet',
    'derived/acs/targets/stage9_acs_targets_20261021_r2.part',
    'derived/acs/targets/stage9_acs_targets_20261021_r3-scratch-djfgde6y',
    'derived/acs/targets/stage9_acs_targets_20261021_r3-scratch-djfgde6y/empty',
    'derived/acs/targets/stage9_acs_targets_20261021_r3.log',
    'derived/acs/target-controls/stage9_acceptance_20261019_r1',
    'derived/acs/target-controls/stage9_acceptance_20261019_r1/freeze.json',
    'derived/acs/target-controls/stage9_acceptance_20261021_r2',
    'derived/acs/target-controls/stage9_acceptance_20261021_r3',
    'derived/acs/target-controls/stage9_acceptance_20261021_r3/nested',
    'derived/acs/target-controls/stage9_acceptance_20261021_r3/nested/deep',
    'derived/acs/target-controls/stage9_acceptance_20261021_r3/nested/deep/receipt.json',
]


def test_preserved_inventory_covers_only_old_runs(tmp_path):
    seed_runs(tmp_path)
    inventory = guard.preserved_inventory(tmp_path)
    assert set(inventory) == set(OLD_PATHS)
    assert not any(NEW_RUN in key for key in inventory)


def test_preserved_inventory_sizes_every_path_exactly(tmp_path):
    seed_runs(tmp_path)
    assert guard.preserved_inventory(tmp_path) == expected_inventory(tmp_path, OLD_PATHS)
    inputs = 'derived/acs/targets/stage9_acs_targets_20261019_r1.part/inputs.json'
    assert guard.preserved_inventory(tmp_path)[inputs] == len(b'{"run": 1}')


def test_preserved_inventory_sizes_a_link_and_does_not_follow_it(tmp_path):
    outside = tmp_path / 'outside'
    write_tree(outside, {'a.csv': b'outside rows', 'b.csv': b'more'})
    part = tmp_path / 'derived/acs/targets/stage9_acs_targets_20261021_r2.part'
    part.mkdir(parents=True)
    (part / 'link').symlink_to(outside, target_is_directory=True)
    inventory = guard.preserved_inventory(tmp_path)
    link = 'derived/acs/targets/stage9_acs_targets_20261021_r2.part/link'
    assert inventory == {
        'derived/acs/targets/stage9_acs_targets_20261021_r2.part': os.lstat(part).st_size,
        link: os.lstat(tmp_path / link).st_size,
    }


def test_preserved_inventory_of_a_root_without_runs_is_empty(tmp_path):
    assert guard.preserved_inventory(tmp_path) == {}
    (tmp_path / 'derived/acs/targets').mkdir(parents=True)
    assert guard.preserved_inventory(tmp_path) == {}


# Bundle size.

BUNDLE_SIZES = [0, 1, 10, 100, 1000, 4097, 5000, 12345, 7, 70000, 333]


def test_bundle_size_is_exact(tmp_path):
    d = tmp_path / NEW_RUN
    d.mkdir()
    for index, size in enumerate(BUNDLE_SIZES):
        (d / f'file_{index}.parquet').write_bytes(b'b' * size)
    sum_of_sizes = sum(BUNDLE_SIZES)
    assert guard.bundle_size(d) == {'files': 11, 'bytes': sum_of_sizes}


def test_bundle_size_counts_nested_files_and_no_directories(tmp_path):
    d = tmp_path / NEW_RUN
    write_tree(d, {'outputs.json': b'{"a": 1}', 'sub/inner.parquet': b'x' * 4099,
                   'empty': None, 'sub/deeper': None})
    assert guard.bundle_size(d) == {'files': 2, 'bytes': 8 + 4099}


def test_bundle_size_skips_symbolic_links(tmp_path):
    d = tmp_path / NEW_RUN
    write_tree(d, {'outputs.json': b'{"a": 1}'})
    (d / 'report.json').symlink_to(d / 'outputs.json')
    assert guard.bundle_size(d) == {'files': 1, 'bytes': 8}


def test_bundle_size_of_an_empty_directory_is_zero(tmp_path):
    (tmp_path / NEW_RUN).mkdir()
    assert guard.bundle_size(tmp_path / NEW_RUN) == {'files': 0, 'bytes': 0}


def test_bundle_size_of_a_missing_directory_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        guard.bundle_size(tmp_path / 'missing')


# Last phase from the faulthandler log.

TABLES = '/Users/x/project/src/embedding_data/acs_target_tables.py'
PROJECTION = '/Users/x/project/src/embedding_data/acs_target_projection.py'
THREADING = '/Users/x/python/lib/python3.14/threading.py'
GUARD = '/Users/x/project/scripts/stage9_guard.py'

TWO_DUMPS = f"""Timeout (0:01:00)!
Thread 0x000000016f9e3000 [Thread-1 (_watch)] (most recent call first):
  File "{THREADING}", line 373 in wait
  File "{GUARD}", line 40 in _watch

Thread 0x000000020cfe9300 (most recent call first):
  File "/Users/x/lib/polars/lazyframe/frame.py", line 2200 in collect
  File "{PROJECTION}", line 120 in project_rows
  File "{TABLES}", line 400 in derive_tables
  File "{GUARD}", line 90 in run_child
Timeout (0:01:00)!
Thread 0x000000016f9e3000 [Thread-1 (_watch)] (most recent call first):
  File "{THREADING}", line 373 in wait
  File "{GUARD}", line 40 in _watch

Thread 0x000000020cfe9300 (most recent call first):
  File "/Users/x/lib/polars/io/parquet.py", line 77 in sink
  File "{TABLES}", line 911 in derive_tables
  File "{GUARD}", line 90 in run_child
"""


def write_log(tmp_path, text):
    log = tmp_path / 'phase.log'
    log.write_text(text)
    return log


def test_last_phase_reads_the_last_dump(tmp_path):
    result = guard.last_phase(write_log(tmp_path, TWO_DUMPS))
    assert result['innermost_embedding_data'] == {
        'file': TABLES, 'line': 911, 'function': 'derive_tables'}


def test_last_phase_frames_are_the_last_block_innermost_first(tmp_path):
    result = guard.last_phase(write_log(tmp_path, TWO_DUMPS))
    assert result['frames'] == [
        {'file': '/Users/x/lib/polars/io/parquet.py', 'line': 77, 'function': 'sink'},
        {'file': TABLES, 'line': 911, 'function': 'derive_tables'},
        {'file': GUARD, 'line': 90, 'function': 'run_child'},
    ]


def test_last_phase_skips_paths_that_only_contain_the_package_name(tmp_path):
    text = f"""Timeout (0:01:00)!
Thread 0x000000020cfe9300 (most recent call first):
  File "{THREADING}", line 373 in wait
  File "/Users/x/embedding_data_tools/helpers.py", line 5 in helper
  File "/Users/x/old_embedding_data/scan.py", line 6 in scan
  File "{PROJECTION}", line 120 in project_rows
  File "{TABLES}", line 400 in derive_tables
"""
    result = guard.last_phase(write_log(tmp_path, text))
    assert result['innermost_embedding_data'] == {
        'file': PROJECTION, 'line': 120, 'function': 'project_rows'}


def test_last_phase_without_a_package_frame_in_the_last_block(tmp_path):
    text = TWO_DUMPS + f"""Timeout (0:01:00)!
Thread 0x000000020cfe9300 (most recent call first):
  File "{GUARD}", line 95 in run_child
  File "{GUARD}", line 300 in <module>
"""
    result = guard.last_phase(write_log(tmp_path, text))
    assert result == {
        'frames': [{'file': GUARD, 'line': 95, 'function': 'run_child'},
                   {'file': GUARD, 'line': 300, 'function': '<module>'}],
        'innermost_embedding_data': None,
    }


def test_last_phase_starts_a_block_at_a_named_thread_header(tmp_path):
    text = f"""Timeout (0:01:00)!
Thread 0x000000020cfe9300 (most recent call first):
  File "{TABLES}", line 911 in derive_tables

Thread 0x000000016f9e3000 [Thread-1 (_watch)] (most recent call first):
  File "{THREADING}", line 373 in wait
  File "{GUARD}", line 40 in _watch
"""
    assert guard.last_phase(write_log(tmp_path, text)) == {
        'frames': [{'file': THREADING, 'line': 373, 'function': 'wait'},
                   {'file': GUARD, 'line': 40, 'function': '_watch'}],
        'innermost_embedding_data': None,
    }


def test_last_phase_of_a_fatal_error_ignores_the_c_stack(tmp_path):
    text = f"""Fatal Python error: Segmentation fault

Thread 0x0000000170753000 [Thread-1 (_watch)] (most recent call first):
  File "{THREADING}", line 373 in wait
  File "{GUARD}", line 40 in _watch

Current thread 0x000000020cfe9300 (most recent call first):
  File "{TABLES}", line 911 in derive_tables
  File "{GUARD}", line 90 in run_child

Current thread's C stack trace (most recent call first):
  Binary file "/Users/x/python/lib/libpython3.14.dylib", at _Py_DumpStack+0x44 [0x1022c943c]
  Binary file "/usr/lib/system/libsystem_c.dylib", at raise+0x20 [0x19fd9bbbc]

Extension modules: polars (total: 1)
"""
    result = guard.last_phase(write_log(tmp_path, text))
    assert result == {
        'frames': [{'file': TABLES, 'line': 911, 'function': 'derive_tables'},
                   {'file': GUARD, 'line': 90, 'function': 'run_child'}],
        'innermost_embedding_data': {'file': TABLES, 'line': 911, 'function': 'derive_tables'},
    }


def test_last_phase_keeps_a_frame_with_an_unknown_line(tmp_path):
    text = f"""Stack (most recent call first):
  File "{TABLES}", line ??? in derive_tables
  <no Python frame>
"""
    result = guard.last_phase(write_log(tmp_path, text))
    assert result['frames'] == [{'file': TABLES, 'line': None, 'function': 'derive_tables'}]
    assert result['innermost_embedding_data'] == result['frames'][0]


def test_last_phase_without_a_dump_is_none(tmp_path):
    assert guard.last_phase(tmp_path / 'missing.log') is None
    assert guard.last_phase(write_log(tmp_path, '')) is None
    orphan = f'Timeout (0:01:00)!\n  File "{TABLES}", line 911 in derive_tables\n'
    assert guard.last_phase(write_log(tmp_path, orphan)) is None


PHASE_MODULE = """import faulthandler
import time


def project_rows(log):
    faulthandler.dump_traceback_later(0.05, file=log)
    time.sleep(1.0)


def derive_tables(log):
    faulthandler.dump_traceback_later(0.05, file=log)
    time.sleep(1.0)
"""

PHASE_RUNNER = """import importlib.util
import sys
import threading

spec = importlib.util.spec_from_file_location('phase', sys.argv[1])
phase = importlib.util.module_from_spec(spec)
spec.loader.exec_module(phase)
stop = threading.Event()
threading.Thread(target=stop.wait, name='watch', daemon=True).start()
with open(sys.argv[2], 'w') as log:
    phase.project_rows(log)
    phase.derive_tables(log)
"""


def test_last_phase_reads_a_real_faulthandler_dump(tmp_path):
    module = tmp_path / 'src' / 'embedding_data' / 'phase.py'
    module.parent.mkdir(parents=True)
    module.write_text(PHASE_MODULE)
    runner = tmp_path / 'runner.py'
    runner.write_text(PHASE_RUNNER)
    log = tmp_path / 'phase.log'
    subprocess.run([sys.executable, str(runner), str(module), str(log)], check=True,
                   timeout=60)
    assert log.read_text().count('Timeout (') == 2
    sleep_line = PHASE_MODULE.splitlines().index('    time.sleep(1.0)', 8) + 1
    result = guard.last_phase(log)
    assert result['innermost_embedding_data'] == {
        'file': str(module), 'line': sleep_line, 'function': 'derive_tables'}
    assert result['frames'][0] == result['innermost_embedding_data']
    assert result['frames'][-1]['function'] == '<module>'


# The guarded child: shared helpers.

Outcome = namedtuple('Outcome', 'code stdout stderr modules')


@contextmanager
def child_process(argv, **options):
    '''Start `argv` and kill it on the way out, whatever the test did.'''
    process = subprocess.Popen(argv, **options)
    try:
        yield process
    finally:
        process.kill()
        process.wait()


def wait_for(condition, process, timeout=30.0):
    '''Poll `condition` until it holds. Fail at once if `process` exits first.'''
    deadline = time.monotonic() + timeout
    while not condition():
        assert process.poll() is None, 'the child exited before the condition held'
        assert time.monotonic() < deadline, 'the condition did not hold in time'
        time.sleep(0.02)


def control_directory(tmp_path):
    control = tmp_path / 'control'
    control.mkdir()
    return control


def read_failure(control):
    return json.loads((control / 'failure.json').read_text())


def standin_argv(control, mode, *arguments, token=None):
    '''A stand-in's argv: its mode and arguments, then the guard's child argv.'''
    return guard.child_argv([sys.executable, CHILDREN, mode, *arguments], 'build', ['r4'],
                            control_dir=control, repository=control, parent_pid=os.getpid(),
                            phase_interval=60.0, token=token or guard.TEST_TOKEN)


def no_scratch_left(directory):
    return not (directory / 'x.part').exists() and list(directory.glob('tmp*')) == []


@pytest.fixture
def child_root(tmp_path):
    '''A control directory and, beside it, a clean git repository.'''
    return SimpleNamespace(tmp=tmp_path, control=control_directory(tmp_path),
                           repository=make_repository(tmp_path / 'repository'))


def run_child_argv(root, *, token, parent_pid=None, phase_interval=60.0):
    '''`run_child`'s argv: everything after `child` in the guard's child argv.'''
    argv = guard.child_argv([], 'build', ['r4', '--data-dir', str(root.tmp / 'data')],
                            control_dir=root.control, repository=root.repository,
                            parent_pid=os.getpid() if parent_pid is None else parent_pid,
                            phase_interval=phase_interval, token=token)
    assert argv[0] == 'child'
    return argv[1:]


RUN_CHILD = """
import faulthandler
import inspect
import json
import os
import signal
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import stage9_guard as guard

spec = json.loads(Path(sys.argv[2]).read_text())
step = spec['operation']
fatal = []


def tick(seconds):
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        time.sleep(0.05)


def recurse(depth):
    return depth if depth < 1 else recurse(depth - 1) + 1


def operation():
    if step['kind'] == 'result':
        return step['value']
    if step['kind'] == 'nan':
        return {'value': float('nan')}
    if step['kind'] == 'sleep':
        Path(step['ready']).write_text('')
        tick(step['seconds'])
        return {'slept': step['seconds']}
    if step['kind'] == 'busy':
        deadline = time.monotonic() + step['seconds']
        while time.monotonic() < deadline:
            recurse(30)
        return {'busy': step['seconds']}
    if step['kind'] == 'exit':
        raise SystemExit(0)
    if step['kind'] == 'late_stop':
        threading.Timer(step['delay'], os.kill, (os.getpid(), signal.SIGTERM)).start()
        return {'late': True}
    if step['kind'] == 'fatal':
        os.kill(os.getpid(), signal.SIGSEGV)
        tick(0.2)
        return {'fatal_signals': fatal, 'faulthandler': faulthandler.is_enabled()}
    Path(step['marker']).write_text('called')
    raise AssertionError('the operation ran')


watches = []
start_parent_watch = guard.start_parent_watch


def recorded_watch(*args, **kwargs):
    bound = inspect.signature(start_parent_watch).bind(*args, **kwargs)
    bound.apply_defaults()
    watches.append([bound.arguments['parent_pid'], bound.arguments['interval']])
    return start_parent_watch(*args, **kwargs)


# faulthandler chains to this handler after its dump, so a signalled SIGSEGV does not crash.
signal.signal(signal.SIGSEGV, lambda number, frame: fatal.append(number))
guard.start_parent_watch = recorded_watch
if step is not None:
    guard.parse_operation = lambda command, options: operation
code = guard.run_child(spec['argv'], expected_token=spec['expected_token'])
Path(spec['modules']).write_text(json.dumps(sorted(sys.modules)))
Path(spec['watches']).write_text(json.dumps(watches))
if spec['settle']:
    log = guard.parse_child_argv(spec['argv']).control_dir / 'phase.log'
    sizes = [log.stat().st_size]
    time.sleep(spec['settle'])
    sizes.append(log.stat().st_size)
    Path(spec['sizes']).write_text(json.dumps(sizes))
sys.exit(code)
"""


@contextmanager
def child_driver(root, argv, *, expected_token, operation, settle=0.0):
    '''Run `run_child(argv, expected_token=...)` in a fresh interpreter.

    `operation` replaces `parse_operation`'s closure: `None` keeps the real one. With `settle`,
    the driver records the phase log's size when `run_child` returns and `settle` seconds later
    in `sizes.json`. Each `start_parent_watch` call's parent pid and effective interval go to
    `watches.json`.
    '''
    spec = root.tmp / 'driver.json'
    spec.write_text(json.dumps({'argv': argv, 'expected_token': expected_token,
                                'operation': operation,
                                'modules': str(root.tmp / 'modules.json'),
                                'watches': str(root.tmp / 'watches.json'),
                                'settle': settle, 'sizes': str(root.tmp / 'sizes.json')}))
    with child_process([sys.executable, '-I', '-c', RUN_CHILD, SCRIPTS, str(spec)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        yield process


def run_driver(root, argv, *, expected_token, operation, settle=0.0):
    with child_driver(root, argv, expected_token=expected_token, operation=operation,
                      settle=settle) as process:
        stdout, stderr = process.communicate(timeout=60)
    modules = root.tmp / 'modules.json'
    return Outcome(process.returncode, stdout, stderr,
                   json.loads(modules.read_text()) if modules.exists() else None)


def loud(root):
    '''An operation that records that it ran and then fails.'''
    return {'kind': 'loud', 'marker': str(root.tmp / 'called')}


def package_modules(modules):
    return [name for name in modules
            if name == 'embedding_data' or name.startswith('embedding_data.')]


# The guarded child: tokens, argv and the pgrep pattern.

def test_child_tokens_and_pgrep_pattern():
    assert guard.CHILD_TOKEN == 'embedding_data.acs_targets'
    assert guard.TEST_TOKEN == 'stage9_guard_test_child'
    assert guard.PGREP_PATTERN == (
        r'embedding_data\.acs_targets|stage9_independent|reconcile_stage9')
    assert re.search(guard.PGREP_PATTERN, guard.CHILD_TOKEN)
    assert re.search(guard.PGREP_PATTERN, guard.TEST_TOKEN) is None
    assert guard.FAILURE_LINE == 'ACS target validation failed.'


def test_child_argv_matches_pgrep_pattern(tmp_path):
    argv = guard.child_argv(['/venv/bin/python', 'scripts/stage9_guard.py'], 'build',
                            ['r4', '--data-dir', str(tmp_path)], control_dir=tmp_path,
                            repository=tmp_path, parent_pid=1, phase_interval=60.0)
    assert re.search(guard.PGREP_PATTERN, ' '.join(argv))
    test_argv = guard.child_argv(['/venv/bin/python', 'scripts/stage9_guard.py'], 'build',
                                 ['r4', '--data-dir', str(tmp_path)], control_dir=tmp_path,
                                 repository=tmp_path, parent_pid=1, phase_interval=60.0,
                                 token=guard.TEST_TOKEN)
    assert not re.search(guard.PGREP_PATTERN, ' '.join(test_argv))


def test_child_argv_layout_and_its_inverse():
    argv = guard.child_argv(['/venv/bin/python', 'scripts/stage9_guard.py'], 'verify',
                            ['r4', '--data-dir', '/data', '--outputs-sha256', 'a' * 64],
                            control_dir=Path('/data/c'), repository=Path('/repo'),
                            parent_pid=4321, phase_interval=0.5)
    assert argv == [
        '/venv/bin/python', 'scripts/stage9_guard.py', 'child', 'embedding_data.acs_targets',
        'verify', 'r4', '--data-dir', '/data', '--outputs-sha256', 'a' * 64,
        '--control-dir', '/data/c', '--repository', '/repo', '--parent-pid', '4321',
        '--phase-interval', '0.5',
    ]
    parsed = guard.parse_child_argv(argv[3:])
    assert (parsed.token, parsed.command, parsed.options) == (
        'embedding_data.acs_targets', 'verify',
        ['r4', '--data-dir', '/data', '--outputs-sha256', 'a' * 64])
    assert (parsed.control_dir, parsed.repository, parsed.parent_pid, parsed.phase_interval) == (
        Path('/data/c'), Path('/repo'), 4321, 0.5)


def test_parse_child_argv_refuses_a_malformed_tail():
    good = guard.child_argv([], 'build', ['r4'], control_dir=Path('/c'), repository=Path('/r'),
                            parent_pid=7, phase_interval=1.0)[1:]
    assert guard.parse_child_argv(good).options == ['r4']
    swapped = list(good)
    swapped[3], swapped[5] = swapped[5], swapped[3]
    bad_pid = list(good)
    bad_pid[-3] = 'seven'
    for argv in ([], good[:2], good[:-1], good[:-2], swapped, bad_pid):
        with pytest.raises(guard.ChildOptionError):
            guard.parse_child_argv(argv)


def test_live_child_command_line_is_visible(tmp_path):
    '''The only test child with `CHILD_TOKEN`: one `ps` check, then it is killed at once.'''
    control = control_directory(tmp_path)
    argv = guard.child_argv([sys.executable, CHILDREN, 'sleep'], 'build', ['r4'],
                            control_dir=control, repository=control, parent_pid=os.getpid(),
                            phase_interval=60.0)
    assert argv[3:5] == ['child', guard.CHILD_TOKEN]
    with child_process(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        command = subprocess.check_output(['ps', '-o', 'command=', '-p', str(proc.pid)],
                                          text=True, timeout=30)
    assert re.search(guard.PGREP_PATTERN, command)


# The guarded child: exception classes and the failure record.

def test_guard_stop_escapes_except_exception():
    assert not issubclass(guard.GuardStop, Exception)
    assert issubclass(guard.GuardStop, BaseException)
    assert issubclass(guard.DirtyWorktree, Exception)


def raise_disk_full():
    def write_rows():
        raise OSError(errno.ENOSPC, SENTINEL)
    write_rows()


def test_failure_record_keeps_errno(tmp_path):
    try:
        raise_disk_full()
    except OSError as error:
        record = guard.failure_record(error)
    assert record['errno'] == errno.ENOSPC
    assert record['class'] == 'builtins.OSError'
    assert SENTINEL not in json.dumps(record)


def test_failure_record_lists_frames_outermost_first():
    try:
        raise_disk_full()
    except OSError as error:
        record = guard.failure_record(error)
    here = test_failure_record_lists_frames_outermost_first.__code__.co_firstlineno + 2
    called = raise_disk_full.__code__.co_firstlineno + 3
    assert set(record) == FAILURE_KEYS
    assert record['frames'] == [
        {'file': __file__, 'line': here,
         'function': 'test_failure_record_lists_frames_outermost_first'},
        {'file': __file__, 'line': called, 'function': 'raise_disk_full'},
        {'file': __file__, 'line': called - 1, 'function': 'write_rows'},
    ]
    assert record['chain'] == []


def test_failure_record_follows_cause_then_context():
    try:
        try:
            try:
                raise KeyError(SENTINEL)
            except KeyError:
                raise OSError(errno.EIO, SENTINEL)
        except OSError as error:
            raise ValueError(SENTINEL) from error
    except ValueError as error:
        record = guard.failure_record(error)
    assert record['class'] == 'builtins.ValueError'
    assert record['errno'] is None
    assert record['chain'] == ['builtins.OSError', 'builtins.KeyError']
    assert SENTINEL not in json.dumps(record)


def test_failure_record_prefers_the_cause_and_honours_from_none():
    try:
        try:
            raise KeyError(SENTINEL)
        except KeyError:
            raise ValueError(SENTINEL) from TypeError(SENTINEL)
    except ValueError as error:
        assert guard.failure_record(error)['chain'] == ['builtins.TypeError']
    try:
        try:
            raise KeyError(SENTINEL)
        except KeyError:
            raise ValueError(SENTINEL) from None
    except ValueError as error:
        assert guard.failure_record(error)['chain'] == []


def test_failure_record_stops_at_a_context_cycle():
    first, second = ValueError(SENTINEL), KeyError(SENTINEL)
    first.__context__ = second
    second.__context__ = first
    assert guard.failure_record(first)['chain'] == ['builtins.KeyError']


class Outer:
    class Inner(Exception):
        pass


def test_failure_record_names_a_nested_class():
    try:
        raise Outer.Inner(SENTINEL)
    except Outer.Inner as error:
        record = guard.failure_record(error)
    assert record['class'] == Outer.Inner.__module__ + '.Outer.Inner'
    assert record['class'].endswith('.Outer.Inner')
    assert SENTINEL not in json.dumps(record)


class Unprintable(Exception):
    def __str__(self):
        raise AssertionError('the message was read')

    def __repr__(self):
        raise AssertionError('the representation was read')


class CarriesErrno(Exception):
    errno = errno.ENOSPC


def test_failure_record_never_reads_the_message():
    try:
        raise Unprintable(SENTINEL)
    except Unprintable as error:
        record = guard.failure_record(error)
    assert record['class'].endswith('.Unprintable')
    assert SENTINEL not in json.dumps(record)


def test_failure_record_errno_is_an_int_or_none():
    assert guard.failure_record(OSError(SENTINEL))['errno'] is None
    text_errno = guard.failure_record(OSError(SENTINEL, SENTINEL))
    assert text_errno['errno'] is None and SENTINEL not in json.dumps(text_errno)
    assert guard.failure_record(CarriesErrno(SENTINEL))['errno'] is None
    missing = guard.failure_record(FileNotFoundError(errno.ENOENT, SENTINEL))
    assert (missing['class'], missing['errno']) == ('builtins.FileNotFoundError', errno.ENOENT)
    assert missing['frames'] == []


# The guarded child: operation options and the CLI call.

def build_options(data_dir, run_id='r4'):
    return [run_id, '--data-dir', str(data_dir), '--mapping-run', 'stage8_m',
            '--mapping-outputs-sha256', '1' * 64, '--codes-run', 'stage4_c',
            '--codes-outputs-sha256', '2' * 64, '--geography-run', 'stage5_g',
            '--geography-outputs-sha256', '3' * 64, '--ipums-run', 'stage7_i',
            '--ipums-outputs-sha256', '4' * 64, '--ipums-references-sha256', '5' * 64]


def verify_options(data_dir, run_id='r4'):
    return [run_id, '--data-dir', str(data_dir), '--mapping-run', 'stage8_m',
            '--mapping-outputs-sha256', '1' * 64, '--outputs-sha256', '6' * 64]


def guard_option_names(command):
    return {action.option_strings[0] if action.option_strings else action.dest
            for action in guard.operation_parser(command)._actions}


def test_child_options_match_cli():
    import typer

    from embedding_data import acs_targets
    group = typer.main.get_command(acs_targets.app)
    for name in ('build', 'verify'):
        cli = {p.opts[0] for p in group.commands[name].params}
        assert guard_option_names(name) == cli   # read from parse_operation's parser


def test_child_makes_the_cli_call(monkeypatch, cli_runner, data_directory):
    from embedding_data import acs_target_bundle, acs_targets
    calls = []

    def recorder(name, response):
        def record(*args, **kwargs):
            calls.append((name, args, kwargs))
            return response
        return record

    monkeypatch.setattr(acs_target_bundle, 'build', recorder(
        'build', {'run_id': 'r', 'directory': 'd', 'outputs_sha256': 'a' * 64}))
    monkeypatch.setattr(acs_target_bundle, 'verify_bundle', recorder(
        'verify_bundle', {'status': 'verified'}))
    for command, options in (('build', build_options(data_directory)),
                             ('verify', verify_options(data_directory))):
        calls.clear()
        result = cli_runner.invoke(acs_targets.app, [command, *options])
        assert result.exit_code == 0
        recorded_cli_calls = list(calls)
        calls.clear()
        response = guard.parse_operation(command, options)()
        recorded_guard_calls = list(calls)
        assert len(recorded_cli_calls) == 1
        assert recorded_cli_calls == recorded_guard_calls   # positional and keyword
        assert result.stdout == json.dumps(response, sort_keys=True, allow_nan=False) + '\n'


def test_child_options_are_all_required(capsys, tmp_path):
    for command, options in (('build', build_options(tmp_path)),
                             ('verify', verify_options(tmp_path))):
        guard.parse_operation(command, options)
        for index in range(1, len(options), 2):
            with pytest.raises(guard.ChildOptionError):
                guard.parse_operation(command, options[:index] + options[index + 2:])
        with pytest.raises(guard.ChildOptionError):
            guard.parse_operation(command, options[1:])
    assert capsys.readouterr() == ('', '')


def test_child_options_refuse_abbreviations_extras_and_other_commands(capsys, tmp_path):
    options = verify_options(tmp_path)
    abbreviated = list(options)
    abbreviated[abbreviated.index('--outputs-sha256')] = '--outputs'
    for argv in (abbreviated, options + ['--extra', SENTINEL], options + [SENTINEL]):
        with pytest.raises(guard.ChildOptionError):
            guard.parse_operation('verify', argv)
    for command in ('compare-runs', 'child'):
        with pytest.raises(guard.ChildOptionError):
            guard.parse_operation(command, options)
    assert capsys.readouterr() == ('', '')


def test_child_main_expects_the_child_token(monkeypatch):
    calls = []

    def record(argv, *, expected_token):
        calls.append((argv, expected_token))
        return 7

    monkeypatch.setattr(guard, 'run_child', record)
    assert guard.child_main(['a', 'b']) == 7
    assert calls == [(['a', 'b'], guard.CHILD_TOKEN)]


# The guarded child: run_child in a fresh interpreter.

def test_run_child_refuses_a_wrong_token(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.CHILD_TOKEN, operation=loud(child_root))
    assert outcome.code == 2


def test_wrong_token_is_recorded_before_any_import(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.CHILD_TOKEN, operation=loud(child_root))
    assert (outcome.code, outcome.stdout, outcome.stderr) == (2, '', guard.FAILURE_LINE + '\n')
    assert read_failure(child_root.control)['class'] == 'stage9_guard.WrongChildToken'
    assert not (child_root.tmp / 'called').exists()
    assert package_modules(outcome.modules) == []


def test_child_refuses_dirty_repository(child_root):
    (child_root.repository / 'loose.txt').write_text('loose\n')
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN, operation=loud(child_root))
    assert outcome.code == 2
    failure = read_failure(child_root.control)
    assert failure['class'].endswith('DirtyWorktree')
    assert not (child_root.tmp / 'called').exists()
    assert package_modules(outcome.modules) == []


def test_run_child_prints_the_sorted_response(child_root):
    value = {'b': [1, 2.5, None], 'a': {'z': 'x', 'y': True}}
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'result', 'value': value})
    assert outcome.code == 0
    assert outcome.stdout == json.dumps(value, sort_keys=True, allow_nan=False) + '\n'
    assert guard.FAILURE_LINE not in outcome.stderr
    assert not (child_root.control / 'failure.json').exists()
    assert 'embedding_data.acs_target_bundle' in outcome.modules


def test_run_child_refuses_a_nan_response(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN, operation={'kind': 'nan'})
    assert (outcome.code, outcome.stdout, outcome.stderr) == (2, '', guard.FAILURE_LINE + '\n')
    assert read_failure(child_root.control)['class'] == 'builtins.ValueError'


def test_run_child_without_child_options_writes_no_record(child_root):
    outcome = run_driver(child_root, [guard.TEST_TOKEN, 'build', 'r4'],
                         expected_token=guard.TEST_TOKEN, operation=loud(child_root))
    assert (outcome.code, outcome.stdout, outcome.stderr) == (2, '', guard.FAILURE_LINE + '\n')
    assert list(child_root.tmp.rglob('failure.json')) == []
    assert not (child_root.tmp / 'called').exists()


def test_sigterm_during_the_operation_stops_cleanly(child_root):
    ready = child_root.tmp / 'operation-ready'
    with child_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                      expected_token=guard.TEST_TOKEN,
                      operation={'kind': 'sleep', 'seconds': 30, 'ready': str(ready)}) as proc:
        wait_for(ready.exists, proc, timeout=60)
        proc.send_signal(signal.SIGTERM)
        stdout, stderr = proc.communicate(timeout=60)
    assert (proc.returncode, stdout, stderr) == (2, '', guard.FAILURE_LINE + '\n')
    failure = read_failure(child_root.control)
    assert failure['class'] == 'stage9_guard.GuardStop'
    assert 'operation' in [frame['function'] for frame in failure['frames']]


def test_run_child_watches_its_parent_every_five_seconds(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'result', 'value': {'a': 1}})
    assert outcome.code == 0
    watches = json.loads((child_root.tmp / 'watches.json').read_text())
    assert watches == [[os.getpid(), 5.0]]


def test_run_child_watches_the_named_parent(child_root):
    '''pid 1 is never the driver's parent, so the watch stops the child at its first look.'''
    ready = child_root.tmp / 'operation-ready'
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN,
                                                    parent_pid=1),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'sleep', 'seconds': 20, 'ready': str(ready)})
    assert (outcome.code, outcome.stdout) == (2, '')
    assert read_failure(child_root.control)['class'] == 'stage9_guard.GuardStop'


def test_run_child_dumps_phases_into_the_control_directory(child_root):
    ready = child_root.tmp / 'operation-ready'
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN,
                                                    phase_interval=0.2),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'sleep', 'seconds': 1.0, 'ready': str(ready)})
    assert outcome.code == 0
    log = child_root.control / 'phase.log'
    text = log.read_text()
    assert text.count('Phase dump after ') >= 2
    assert re.search(r'File "<string>", line \d+ in operation', text)
    assert 'Phase dump' not in outcome.stderr
    last = guard.last_phase(log)['frames']
    assert last[-1]['function'] == '<module>'
    assert 'dump' not in [frame['function'] for frame in last]


def test_phase_dumps_survive_busy_python_code(child_root):
    '''`faulthandler.dump_traceback_later` hangs here: its watchdog reads running frames.'''
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN,
                                                    phase_interval=0.002),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'busy', 'seconds': 1.0})
    assert (outcome.code, outcome.stdout) == (0, '{"busy": 1.0}\n')
    assert (child_root.control / 'phase.log').read_text().count('Phase dump after ') >= 10


def test_phase_dumps_stop_when_the_run_ends(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN,
                                                    phase_interval=0.05),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'busy', 'seconds': 0.5}, settle=0.5)
    assert outcome.code == 0
    before, after = json.loads((child_root.tmp / 'sizes.json').read_text())
    assert before > 0 and after == before


def test_run_child_sends_fatal_errors_to_the_phase_log(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN, operation={'kind': 'fatal'})
    assert outcome.code == 0
    assert json.loads(outcome.stdout) == {'fatal_signals': [signal.SIGSEGV],
                                          'faulthandler': True}
    text = (child_root.control / 'phase.log').read_text()
    assert 'Fatal Python error: Segmentation fault' in text
    assert re.search(r'File "<string>", line \d+ in operation', text)
    assert 'Fatal Python error' not in outcome.stderr


def test_script_dispatches_child_to_child_main(child_root):
    argv = run_child_argv(child_root, token=guard.TEST_TOKEN)
    completed = subprocess.run([sys.executable, GUARD_SCRIPT, 'child', *argv],
                               capture_output=True, text=True, timeout=120)
    assert (completed.returncode, completed.stdout, completed.stderr) == (
        2, '', guard.FAILURE_LINE + '\n')
    assert read_failure(child_root.control)['class'] == '__main__.WrongChildToken'


def test_script_without_a_command_prints_usage():
    completed = subprocess.run([sys.executable, GUARD_SCRIPT], capture_output=True, text=True,
                               timeout=60)
    assert completed.returncode == 2
    assert completed.stdout == '' and completed.stderr.startswith('usage: ')


# The guarded child: the stop handler and the quiet hooks.

STOP_ONCE = """
import os
import signal
import sys
import time

sys.path.insert(0, sys.argv[1])
import stage9_guard as guard

guard.install_stop_handler()
stops = 0
for number in (signal.SIGINT, signal.SIGHUP, signal.SIGTERM, signal.SIGTERM, signal.SIGINT,
               signal.SIGHUP, signal.SIGTERM):
    try:
        os.kill(os.getpid(), number)
        for _ in range(10):
            time.sleep(0.01)
    except guard.GuardStop:
        stops += 1
print(stops, flush=True)
"""


def test_stop_handler_raises_once_and_ignores_every_later_signal():
    completed = subprocess.run([sys.executable, '-I', '-c', STOP_ONCE, SCRIPTS],
                               capture_output=True, text=True, timeout=60)
    assert (completed.returncode, completed.stdout, completed.stderr) == (0, '1\n', '')


QUIET = """
import sys
import threading
import warnings

sys.path.insert(0, sys.argv[1])
import stage9_guard as guard

sentinel = sys.argv[2]
guard.install_quiet_hooks()
warnings.simplefilter('always')
warnings.warn('warned ' + sentinel)


def fail():
    raise KeyError(sentinel)


thread = threading.Thread(target=fail)
thread.start()
thread.join()


class Noisy:
    def __del__(self):
        raise OSError(sentinel)


noisy = Noisy()
del noisy
raise LookupError(sentinel)
"""


def test_quiet_hooks_write_only_class_names():
    completed = subprocess.run([sys.executable, '-I', '-c', QUIET, SCRIPTS, SENTINEL],
                               capture_output=True, text=True, timeout=60)
    warned = QUIET.splitlines().index("warnings.warn('warned ' + sentinel)") + 1
    assert completed.returncode == 1
    assert completed.stdout == ''
    assert completed.stderr == (
        f'warning: builtins.UserWarning at <string>:{warned}\n'
        'thread exception: builtins.KeyError\n'
        'unraisable exception: builtins.OSError\n'
        'uncaught exception: builtins.LookupError\n'
    )


# The guarded child: stand-ins under stops.

def test_second_sigterm_does_not_interrupt_cleanup(tmp_path):
    control = control_directory(tmp_path)
    with child_process(standin_argv(control, 'scratch', str(tmp_path)),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        wait_for((control / 'ready').exists, proc)
        proc.send_signal(signal.SIGTERM)
        time.sleep(0.1)
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=30) == 2
    assert not (tmp_path / 'x.part').exists() and list(tmp_path.glob('tmp*')) == []
    failure = control / 'failure.json'
    assert json.loads(failure.read_text())['class'].endswith('GuardStop')


def test_signals_during_cleanup_are_ignored(tmp_path):
    '''The later signals arrive while the stand-in is inside its slow cleanup.'''
    control = control_directory(tmp_path)
    with child_process(standin_argv(control, 'scratch', str(tmp_path)),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        wait_for((control / 'ready').exists, proc)
        proc.send_signal(signal.SIGTERM)
        wait_for((control / 'cleaning').exists, proc)
        for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP, signal.SIGTERM):
            proc.send_signal(number)
        stdout, stderr = proc.communicate(timeout=30)
    assert (proc.returncode, stdout, stderr) == (2, '', guard.FAILURE_LINE + '\n')
    assert no_scratch_left(tmp_path)
    assert read_failure(control)['class'] == 'stage9_guard.GuardStop'


def test_sigint_and_sighup_do_not_stop_the_child(tmp_path):
    control = control_directory(tmp_path)
    with child_process(standin_argv(control, 'scratch', str(tmp_path)),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        wait_for((control / 'ready').exists, proc)
        proc.send_signal(signal.SIGINT)
        proc.send_signal(signal.SIGHUP)
        time.sleep(0.5)
        assert proc.poll() is None
        assert not (control / 'cleaning').exists()
        assert not (control / 'failure.json').exists()
        proc.send_signal(signal.SIGTERM)
        assert proc.wait(timeout=30) == 2
    assert no_scratch_left(tmp_path)
    assert read_failure(control)['class'] == 'stage9_guard.GuardStop'


INTERMEDIATE = """
import os
import subprocess
import sys

argv = sys.argv[3:]
argv[argv.index('--parent-pid') + 1] = str(os.getpid())
with open(sys.argv[1], 'w') as stdout, open(sys.argv[2], 'w') as stderr:
    child = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=stderr)
print(child.pid, flush=True)
child.wait()
"""


def running(pid):
    '''Whether `pid` is a live process, a zombie counting as gone.'''
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    state = subprocess.run(['ps', '-o', 'stat=', '-p', str(pid)], capture_output=True,
                           text=True, timeout=30).stdout.strip()
    return bool(state) and not state.startswith('Z')


def child_gone_within(pid, seconds):
    deadline = time.monotonic() + seconds
    while running(pid):
        if time.monotonic() >= deadline:
            return False
        time.sleep(0.05)
    return True


def test_child_stops_cleanly_when_supervisor_dies(tmp_path):
    control = control_directory(tmp_path)
    argv = [sys.executable, '-c', INTERMEDIATE, str(tmp_path / 'child.stdout'),
            str(tmp_path / 'child.stderr'), *standin_argv(control, 'scratch', str(tmp_path))]
    with child_process(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       text=True) as intermediate:
        grandchild = int(read_line(intermediate, timeout=30))
        try:
            deadline = time.monotonic() + 30
            while not (control / 'ready').exists():
                assert running(grandchild) and time.monotonic() < deadline
                time.sleep(0.02)
            intermediate.kill()
            intermediate.wait(timeout=30)
            assert child_gone_within(grandchild, 15)
        finally:
            if running(grandchild):
                os.kill(grandchild, signal.SIGKILL)
    assert not (tmp_path / 'x.part').exists() and list(tmp_path.glob('tmp*')) == []
    assert read_failure(control)['class'] == 'stage9_guard.GuardStop'
    assert (tmp_path / 'child.stderr').read_text() == guard.FAILURE_LINE + '\n'


# The guarded child: no message text in any output.

def run_child_leak(tmp_path, sentinel):
    repository = make_repository(tmp_path / 'repository')
    with child_process([sys.executable, CHILDREN, 'child-leak', sentinel, str(tmp_path),
                        str(repository)], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                       text=True) as process:
        stdout, stderr = process.communicate(timeout=120)
    return process.returncode, stdout, stderr


def test_no_message_text_reaches_any_output(tmp_path):
    sentinel = 'SENTINEL-4f1c-value'
    _, stdout, stderr = run_child_leak(tmp_path, sentinel)
    assert sentinel not in stdout + stderr
    assert all(sentinel not in f.read_text(errors='replace')
               for f in tmp_path.rglob('*') if f.is_file())
    assert set(json.loads((tmp_path / 'failure.json').read_text())) == {
        'class', 'errno', 'frames', 'chain'}


def test_every_leak_path_fired_and_wrote_only_its_class(tmp_path):
    code, stdout, stderr = run_child_leak(tmp_path, SENTINEL)
    lines = stderr.splitlines()
    warning = [line for line in lines if line.startswith('warning: builtins.UserWarning at ')]
    assert (code, stdout) == (2, '')
    assert len(warning) == 1 and warning[0].split(' at ')[1].startswith(CHILDREN + ':')
    assert 'thread exception: builtins.RuntimeError' in lines
    assert 'unraisable exception: builtins.LookupError' in lines
    assert lines[-1] == guard.FAILURE_LINE
    failure = json.loads((tmp_path / 'failure.json').read_text())
    assert (failure['class'], failure['errno'], failure['chain']) == (
        'builtins.ValueError', None, [])
    assert 'operation' in [frame['function'] for frame in failure['frames']]
    assert (tmp_path / 'phase.log').read_text().count('Phase dump after ') >= 1


# The guarded child: the other stand-ins.

def test_ok_standin_prints_its_json(tmp_path):
    control = control_directory(tmp_path)
    with child_process(standin_argv(control, 'ok', '{"b": 1, "a": 2}'),
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as proc:
        stdout, stderr = proc.communicate(timeout=60)
    assert (proc.returncode, stdout, stderr) == (0, '{"b": 1, "a": 2}\n', '')


def test_stubborn_standin_outlasts_a_stop(tmp_path):
    control = control_directory(tmp_path)
    with child_process(standin_argv(control, 'stubborn'), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL) as proc:
        wait_for((control / 'ready').exists, proc)
        proc.send_signal(signal.SIGTERM)
        wait_for((control / 'stopped').exists, proc)
        time.sleep(0.3)
        assert proc.poll() is None


def test_alloc_standin_holds_its_bytes(tmp_path):
    control = control_directory(tmp_path)
    with child_process(standin_argv(control, 'alloc', str(256 * MiB)),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as proc:
        wait_for((control / 'ready').exists, proc)
        assert guard.phys_footprint(proc.pid) >= 256 * MiB


# The guarded child: further input shapes.

def test_run_child_records_an_exit_from_the_operation(child_root):
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN, operation={'kind': 'exit'})
    assert (outcome.code, outcome.stdout, outcome.stderr) == (2, '', guard.FAILURE_LINE + '\n')
    assert read_failure(child_root.control)['class'] == 'builtins.SystemExit'


def test_run_child_without_a_control_directory_still_fails_quietly(child_root):
    root = SimpleNamespace(tmp=child_root.tmp, control=child_root.tmp / 'missing',
                           repository=child_root.repository)
    outcome = run_driver(child_root, run_child_argv(root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN, operation=loud(child_root))
    assert (outcome.code, outcome.stdout, outcome.stderr) == (2, '', guard.FAILURE_LINE + '\n')
    assert not root.control.exists()
    assert not (child_root.tmp / 'called').exists()


def test_a_stop_after_the_run_ended_is_ignored(child_root):
    '''A first SIGTERM that lands once the run has ended finds nothing to stop.'''
    outcome = run_driver(child_root, run_child_argv(child_root, token=guard.TEST_TOKEN),
                         expected_token=guard.TEST_TOKEN,
                         operation={'kind': 'late_stop', 'delay': 0.3}, settle=1.0)
    assert (outcome.code, outcome.stdout, outcome.stderr) == (0, '{"late": true}\n', '')
    assert not (child_root.control / 'failure.json').exists()


REAL_CHILD = """
import json
import runpy
import sys
from pathlib import Path

spec = json.loads(Path(sys.argv[1]).read_text())
sys.argv = [spec['script'], *spec['argv']]
runpy.run_path(spec['script'], run_name='__main__')
"""


def test_script_runs_the_real_verify_call_under_the_child_token(child_root):
    '''The production path: `child_main` takes `CHILD_TOKEN`, and the real closure calls
    `verify_bundle`, which refuses a run that does not exist. The token travels in a file, so
    it never reaches a command line.'''
    argv = guard.child_argv([], 'verify', verify_options(child_root.tmp / 'data'),
                            control_dir=child_root.control, repository=child_root.repository,
                            parent_pid=os.getpid(), phase_interval=60.0)
    spec = child_root.tmp / 'real.json'
    spec.write_text(json.dumps({'script': GUARD_SCRIPT, 'argv': argv}))
    with child_process([sys.executable, '-I', '-c', REAL_CHILD, str(spec)],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) as process:
        stdout, stderr = process.communicate(timeout=60)
    assert (process.returncode, stdout, stderr) == (2, '', guard.FAILURE_LINE + '\n')
    failure = read_failure(child_root.control)
    assert (failure['class'], failure['errno']) == ('builtins.FileNotFoundError', errno.ENOENT)
    functions = [(Path(frame['file']).name, frame['function']) for frame in failure['frames']]
    assert ('acs_target_bundle.py', 'verify_bundle') in functions
    assert not (child_root.tmp / 'data').exists()


WATCH = """
import os
import signal
import sys
import time

sys.path.insert(0, sys.argv[1])
import stage9_guard as guard

received = []
signal.signal(signal.SIGTERM, lambda number, frame: received.append(number))
kept = guard.start_parent_watch(os.getppid(), interval=0.02)
lost = guard.start_parent_watch(1, interval=0.02)
time.sleep(0.5)
print(len(received), kept.daemon, kept.is_alive(), lost.daemon, lost.is_alive(), flush=True)
"""


def test_parent_watch_is_a_daemon_that_signals_once():
    completed = subprocess.run([sys.executable, '-I', '-c', WATCH, SCRIPTS],
                               capture_output=True, text=True, timeout=10)
    assert (completed.returncode, completed.stdout, completed.stderr) == (
        0, '1 True True True False\n', '')


def test_child_stops_within_its_watch_interval_after_the_supervisor_dies(tmp_path):
    '''The stand-ins watch every 0.5 s: with a 1 s cleanup, the child is gone well before
    the default 5 s interval would even look again.'''
    control = control_directory(tmp_path)
    argv = [sys.executable, '-c', INTERMEDIATE, str(tmp_path / 'child.stdout'),
            str(tmp_path / 'child.stderr'), *standin_argv(control, 'scratch', str(tmp_path))]
    with child_process(argv, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                       text=True) as intermediate:
        grandchild = int(read_line(intermediate, timeout=30))
        try:
            deadline = time.monotonic() + 30
            while not (control / 'ready').exists():
                assert running(grandchild) and time.monotonic() < deadline
                time.sleep(0.02)
            intermediate.kill()
            intermediate.wait(timeout=30)
            assert child_gone_within(grandchild, 4.5)
        finally:
            if running(grandchild):
                os.kill(grandchild, signal.SIGKILL)
    assert no_scratch_left(tmp_path)


# The supervisor: shared helpers.

TiB = 1024 ** 4
GiB = 1024 ** 3
TIME_LIMIT = 30.0
TEMP = Path(tempfile.gettempdir())
QUIET_LIMITS = {'launch_floor_bytes': 0, 'disk_soft_bytes': 0, 'disk_hard_bytes': 0,
         'footprint_interval': 0.02, 'disk_interval': 0.05}
QUIET_FLAGS = ['--launch-floor-bytes', '0', '--disk-soft-bytes', '0', '--disk-hard-bytes', '0',
               '--footprint-interval', '0.02', '--disk-interval', '0.05']
STARTED = "import pathlib, sys; pathlib.Path(sys.argv[1]).write_text('started')"
VERIFIED = '{"status": "verified"}'
RESULT_KEYS = {
    'command', 'run_id', 'data_dir', 'repository', 'launch_git', 'exit_git', 'python', 'profile',
    'limits', 'volumes', 'started_at', 'ended_at', 'wall_seconds', 'max_rss_bytes',
    'peak_footprint_bytes', 'disk_low_bytes', 'exit_status', 'signal', 'stop_reason',
    'kill_reason', 'escalated', 'footprint_probe_failures', 'last_phase', 'failure',
    'manifest_prefix',
    'preserved_inventory_sha256', 'response', 'outputs_sha256', 'bundle', 'verify_status', 'ok',
}


def quiet_limits(**changes):
    '''Short intervals and no launch floor or disk floor, unless `changes` sets one.'''
    return guard.Limits(**(QUIET_LIMITS | changes))


@contextmanager
def time_limit(seconds=TIME_LIMIT):
    '''Raise `TimeoutError` in the main thread once the block has run for `seconds`.'''
    def expire(number, frame):
        raise TimeoutError('the supervisor did not return in time')

    previous = signal.signal(signal.SIGALRM, expire)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def kill_children_of(control):
    '''SIGKILL every process whose command line names the control directory `control`.'''
    listing = subprocess.run(['ps', '-axo', 'pid=,command='], capture_output=True, text=True,
                             timeout=30).stdout
    for line in listing.splitlines():
        pid, _, command = line.strip().partition(' ')
        if str(control) in command and int(pid) != os.getpid():
            try:
                os.kill(int(pid), signal.SIGKILL)
            except ProcessLookupError:
                pass


def snapshot(root):
    '''Every path under `root`, `root` included, with its `lstat` size and modification time.'''
    status = root.lstat()
    entries = {'.': (status.st_size, status.st_mtime_ns)}
    for current, directories, files in os.walk(root):
        for name in directories + files:
            path = Path(current, name)
            status = path.lstat()
            entries[path.relative_to(root).as_posix()] = (status.st_size, status.st_mtime_ns)
    return entries


@pytest.fixture
def guarded(tmp_path):
    '''A data root with a raw manifest and, beside it, a clean repository, both under `root/`.

    `marker` lies outside `root/`: the refusal tests' child prefix writes it if a child starts.
    '''
    root = tmp_path / 'root'
    data = root / 'data'
    write_tree(data, {'raw/manifest.jsonl': BASE_ENTRIES.encode(), 'derived/acs/targets': None,
                      'scratch': None})
    return SimpleNamespace(tmp=tmp_path, root=root, data=data,
                           targets=data / 'derived/acs/targets',
                           controls=data / 'derived/acs/target-controls',
                           scratch=data / 'scratch', manifest=data / 'raw/manifest.jsonl',
                           repository=make_repository(root / 'repository'),
                           marker=tmp_path / 'started')


@pytest.fixture
def venv_repository(tmp_path):
    '''A clean repository with this guard script and an ignored `.venv/bin/python`.'''
    repository = tmp_path / 'root' / 'venv-repository'
    (repository / 'scripts').mkdir(parents=True)
    git(repository, 'init', '-q')
    (repository / '.gitignore').write_text('.venv/\n')
    shutil.copyfile(GUARD_SCRIPT, repository / 'scripts' / 'stage9_guard.py')
    git(repository, 'add', '.gitignore', 'scripts/stage9_guard.py')
    git(repository, 'commit', '-qm', 'Guard')
    python = repository / '.venv' / 'bin' / 'python'
    python.parent.mkdir(parents=True)
    python.symlink_to(sys.executable)
    return repository


def started_prefix(guarded):
    '''A child prefix whose only effect is to write `guarded.marker`.'''
    return [sys.executable, '-c', STARTED, str(guarded.marker)]


def ready(control):
    return (control / 'ready').exists()


def gated(condition, before, after):
    '''A value of `before` until `condition()` holds, then of `after`.'''
    return lambda: after if condition() else before


def jumping_clock(condition, seconds):
    '''The monotonic clock, `seconds` ahead once `condition()` holds.'''
    return lambda: time.monotonic() + (seconds if condition() else 0.0)


def staged_clock(*stages):
    '''A frozen clock: 0.0, or the value of the last `(condition, value)` stage that holds.'''
    def clock():
        value = 0.0
        for condition, stage_value in stages:
            if condition():
                value = stage_value
        return value
    return clock


def disk(guarded, data=TiB, temp=TiB):
    '''A `free_bytes` probe that answers only for the data root and the temporary directory.'''
    def read(value):
        return value() if callable(value) else value

    def free(path):
        if Path(path) == guarded.data:
            return read(data)
        if Path(path) == TEMP:
            return read(temp)
        raise AssertionError('free space asked for an unwatched path')
    return free


def probes(guarded, *, data=TiB, temp=TiB, footprint=None, clock=None):
    return guard.Probes(footprint or guard.phys_footprint, disk(guarded, data, temp),
                        clock or time.monotonic)


def command_options(command, data_dir, run_id=NEW_RUN):
    return (build_options if command == 'build' else verify_options)(data_dir, run_id)


def control_of(guarded, command='build', run_id=NEW_RUN):
    return guard.control_directory(guarded.data, run_id, command)


def supervise_standin(guarded, mode, *arguments, command='build', limits=None, data=TiB,
                      temp=TiB, footprint=None, clock=None, run_id=NEW_RUN):
    '''Supervise one stand-in under `time_limit`, and kill what is left of it afterwards.'''
    control = control_of(guarded, command, run_id)
    try:
        with time_limit():
            return guard.supervise(
                command, command_options(command, guarded.data, run_id), data_dir=guarded.data,
                repository=guarded.repository, limits=limits or quiet_limits(),
                probes=probes(guarded, data=data, temp=temp, footprint=footprint, clock=clock),
                child_prefix=[sys.executable, CHILDREN, mode, *arguments],
                token=guard.TEST_TOKEN)
    finally:
        kill_children_of(control)


def run_cli(guarded, argv, *, control, prefix=None, data=TiB):
    '''Run the guard's CLI in this process with fake free space and the test token.'''
    try:
        with time_limit():
            return guard.main(argv, child_prefix=prefix, token=guard.TEST_TOKEN,
                              probes=probes(guarded, data=data))
    finally:
        kill_children_of(control)


def no_part_or_scratch_left(directory):
    return no_scratch_left(directory)


def read_samples(control):
    return [json.loads(line) for line in (control / 'samples.jsonl').read_text().splitlines()]


def sha256_of(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


# The supervisor: profile, limits, probes and names.

def test_run_profile_limits_and_probes():
    assert guard.RUN_PROFILE == {'POLARS_MAX_THREADS': '1', 'POLARS_IDEAL_MORSEL_SIZE': '8192'}
    assert dataclasses.asdict(guard.Limits()) == {
        'footprint_bytes': 24 * GiB, 'disk_soft_bytes': 50 * GiB, 'disk_hard_bytes': 20 * GiB,
        'deadline_seconds': 48 * 3600, 'grace_seconds': 2 * 3600,
        'launch_floor_bytes': 350 * GiB, 'footprint_interval': 0.25, 'disk_interval': 30.0,
        'phase_interval': 60.0,
    }
    default = guard.Probes.default()
    assert (default.footprint, default.free_bytes, default.clock) == (
        guard.phys_footprint, guard.free_bytes, time.monotonic)
    with pytest.raises(dataclasses.FrozenInstanceError):
        guard.Limits().footprint_bytes = 1
    with pytest.raises(dataclasses.FrozenInstanceError):
        default.clock = time.time
    assert issubclass(guard.GuardRefusal, Exception)
    assert guard.GuardRefusal('a fixed reason').reason == 'a fixed reason'


@pytest.mark.parametrize('change', [
    {'footprint_bytes': -1}, {'disk_soft_bytes': float('nan')}, {'disk_hard_bytes': -1},
    {'deadline_seconds': -0.5}, {'grace_seconds': float('inf')}, {'launch_floor_bytes': -1},
    {'footprint_interval': 0}, {'disk_interval': 0}, {'phase_interval': 0},
])
def test_limits_refuse_values_that_cannot_hold(change):
    with pytest.raises(ValueError):
        guard.Limits(**change)


def test_limits_accept_zero_floors_and_times():
    limits = guard.Limits(footprint_bytes=0, disk_soft_bytes=0, disk_hard_bytes=0,
                          deadline_seconds=0, grace_seconds=0, launch_floor_bytes=0)
    assert (limits.disk_hard_bytes, limits.grace_seconds) == (0, 0)


def test_control_directory_names(tmp_path):
    controls = tmp_path / 'derived' / 'acs' / 'target-controls'
    assert guard.control_directory(tmp_path, NEW_RUN, 'build') == controls / (NEW_RUN + '-guard')
    assert guard.control_directory(tmp_path, NEW_RUN, 'verify') == (
        controls / (NEW_RUN + '-verify-guard'))
    with pytest.raises(guard.GuardRefusal):
        guard.control_directory(tmp_path, NEW_RUN, 'compare-runs')


def test_default_child_prefix_is_the_venv_python_and_the_repository_script():
    assert guard.default_child_prefix(Path('/runs/stage-9-run')) == [
        '/runs/stage-9-run/.venv/bin/python', '/runs/stage-9-run/scripts/stage9_guard.py']
    assert guard.REPOSITORY_ROOT == PROJECT_ROOT


# The supervisor: preflight.

def test_preflight_reports_free_space_volumes_and_git(guarded):
    before = snapshot(guarded.root)
    report = guard.preflight('build', NEW_RUN, guarded.data, guarded.repository, quiet_limits(),
                             probes(guarded, data=7 * GiB, temp=5 * GiB),
                             child_prefix=started_prefix(guarded))
    assert report == {
        'free_bytes': {'data': 7 * GiB, 'temp': 5 * GiB},
        'volumes': guard.watched_volumes(guarded.data, TEMP),
        'git': guard.git_state(guarded.repository),
    }
    assert report['git']['porcelain'] == ''
    assert snapshot(guarded.root) == before


REFUSALS = {
    'old_run_id': 'run ID of a preserved run',
    'occupied_run': 'run directory exists',
    'occupied_part': 'staging directory exists',
    'occupied_scratch': 'scratch directory exists',
    'occupied_control': 'control directory exists',
    'missing_data_dir': 'the command line does not parse',
    'unsafe_run_id': 'unsafe run ID',
    'dirty_repository': 'worktree not clean',
    'below_launch_floor': 'below the launch floor',
}


@pytest.mark.parametrize('case', ['old_run_id', 'occupied_run', 'occupied_part',
    'occupied_scratch', 'occupied_control', 'missing_data_dir', 'unsafe_run_id',
    'dirty_repository', 'below_launch_floor'])
def test_refusals_write_nothing(guarded, case, capsys):
    run_id, limits, free = NEW_RUN, quiet_limits(), TiB
    if case == 'old_run_id':
        run_id = guard.OLD_RUN_IDS[1]
    elif case == 'occupied_run':
        (guarded.targets / NEW_RUN).mkdir()
    elif case == 'occupied_part':
        (guarded.targets / (NEW_RUN + '.part')).mkdir()
    elif case == 'occupied_scratch':
        (guarded.targets / (NEW_RUN + '-scratch-k2x9')).mkdir()
    elif case == 'occupied_control':
        control_of(guarded).mkdir(parents=True)
    elif case == 'unsafe_run_id':
        run_id = 'r4/../escape'
    elif case == 'dirty_repository':
        (guarded.repository / 'loose.txt').write_text('loose\n')
    elif case == 'below_launch_floor':
        limits, free = quiet_limits(launch_floor_bytes=350 * GiB), 349 * GiB
    before = snapshot(guarded.root)
    if case == 'missing_data_dir':
        options = build_options(guarded.data, run_id)
        argv = ['build', options[0], *options[3:], '--repository', str(guarded.repository)]
        code = run_cli(guarded, argv, control=control_of(guarded), prefix=started_prefix(guarded))
        assert (code, *capsys.readouterr()) == (
            2, '', 'Stage 9 guard refused: ' + REFUSALS[case] + '\n')
    else:
        with pytest.raises(guard.GuardRefusal) as refusal, time_limit():
            guard.supervise('build', build_options(guarded.data, run_id), data_dir=guarded.data,
                            repository=guarded.repository, limits=limits,
                            probes=probes(guarded, data=free),
                            child_prefix=started_prefix(guarded), token=guard.TEST_TOKEN)
        assert refusal.value.reason == REFUSALS[case]
    assert snapshot(guarded.root) == before and not guarded.marker.exists()


MORE_REFUSALS = {
    'verify_missing_run': 'run directory missing',
    'missing_python': 'venv python missing',
    'absent_data_dir': 'data directory missing',
    'missing_manifest': 'raw manifest missing',
    'unknown_command': 'unknown command',
    'other_data_dir': 'options name another data directory',
    'bad_options': 'options do not parse',
    'preserved_prefix': 'run ID of a preserved run',
    'not_a_repository': 'git state unreadable',
}


@pytest.mark.parametrize('case', sorted(MORE_REFUSALS))
def test_more_refusals_write_nothing(guarded, case):
    command, run_id, data_dir, repository = 'build', NEW_RUN, guarded.data, guarded.repository
    prefix, options_dir = started_prefix(guarded), None
    if case == 'verify_missing_run':
        command = 'verify'
    elif case == 'missing_python':
        prefix = None
    elif case == 'absent_data_dir':
        data_dir = guarded.root / 'absent'
    elif case == 'missing_manifest':
        guarded.manifest.unlink()
    elif case == 'unknown_command':
        command = 'compare-runs'
    elif case == 'other_data_dir':
        options_dir = guarded.root / 'other'
    elif case == 'preserved_prefix':
        run_id = guard.OLD_RUN_IDS[0] + '_retry'
    elif case == 'not_a_repository':
        repository = guarded.root / 'plain'
        repository.mkdir()
    options = (build_options if command == 'build' else verify_options)(
        options_dir or data_dir, run_id)
    if case == 'bad_options':
        index = options.index('--codes-run')
        del options[index:index + 2]
    before = snapshot(guarded.root)
    with pytest.raises(guard.GuardRefusal) as refusal, time_limit():
        guard.supervise(command, options, data_dir=data_dir, repository=repository,
                        limits=quiet_limits(), probes=probes(guarded), child_prefix=prefix,
                        token=guard.TEST_TOKEN)
    assert refusal.value.reason == MORE_REFUSALS[case]
    assert snapshot(guarded.root) == before and not guarded.marker.exists()


def test_build_preflight_accepts_names_that_only_resemble_the_run(guarded):
    for name in (NEW_RUN + 'x', NEW_RUN + '-scratchy', NEW_RUN + '_part', 'x' + NEW_RUN + '.part'):
        (guarded.targets / name).mkdir()
    control_of(guarded, 'verify').mkdir(parents=True)
    report = guard.preflight('build', NEW_RUN, guarded.data, guarded.repository, quiet_limits(),
                             probes(guarded), child_prefix=started_prefix(guarded))
    assert report['git']['porcelain'] == ''


def test_verify_preflight_ignores_staging_scratch_and_the_launch_floor(guarded):
    for name in (NEW_RUN, NEW_RUN + '.part', NEW_RUN + '-scratch-k2x9'):
        (guarded.targets / name).mkdir()
    control_of(guarded, 'build').mkdir(parents=True)
    report = guard.preflight('verify', NEW_RUN, guarded.data, guarded.repository,
                             quiet_limits(launch_floor_bytes=350 * GiB),
                             probes(guarded, data=GiB, temp=GiB),
                             child_prefix=started_prefix(guarded))
    assert report['free_bytes'] == {'data': GiB, 'temp': GiB}


def test_launch_floor_is_inclusive_and_reads_the_data_volume(guarded):
    limits = quiet_limits(launch_floor_bytes=350 * GiB)
    report = guard.preflight('build', NEW_RUN, guarded.data, guarded.repository, limits,
                             probes(guarded, data=350 * GiB, temp=GiB),
                             child_prefix=started_prefix(guarded))
    assert report['free_bytes'] == {'data': 350 * GiB, 'temp': GiB}
    with pytest.raises(guard.GuardRefusal) as refusal:
        guard.preflight('build', NEW_RUN, guarded.data, guarded.repository, limits,
                        probes(guarded, data=350 * GiB - 1, temp=TiB),
                        child_prefix=started_prefix(guarded))
    assert refusal.value.reason == 'below the launch floor'


def test_preflight_needs_the_venv_python_only_without_a_prefix(guarded, venv_repository):
    with pytest.raises(guard.GuardRefusal) as refusal:
        guard.preflight('build', NEW_RUN, guarded.data, guarded.repository, quiet_limits(),
                        probes(guarded))
    assert refusal.value.reason == 'venv python missing'
    guard.preflight('build', NEW_RUN, guarded.data, guarded.repository, quiet_limits(),
                    probes(guarded), child_prefix=started_prefix(guarded))
    guard.preflight('build', NEW_RUN, guarded.data, venv_repository, quiet_limits(),
                    probes(guarded))


# The supervisor: stop rules.

def test_footprint_limit_kills_at_once(guarded):
    result = supervise_standin(guarded, 'alloc', str(512 * 1024 ** 2),
                               limits=quiet_limits(footprint_bytes=256 * 1024 ** 2))
    assert result['signal'] == signal.SIGKILL and result['stop_reason'] == 'footprint'
    assert result['peak_footprint_bytes'] >= 256 * 1024 ** 2 and not result['escalated']


def test_soft_disk_floor_sigterms_and_cleans(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'scratch', str(guarded.scratch),
                               limits=quiet_limits(disk_soft_bytes=50 * GiB),
                               data=gated(lambda: ready(control), TiB, 40 * GiB))
    assert result['stop_reason'] == 'disk_soft' and result['signal'] is None
    assert result['failure']['class'].endswith('GuardStop')
    assert no_part_or_scratch_left(guarded.scratch)


def test_hard_disk_floor_kills(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'scratch', str(guarded.scratch),
                               limits=quiet_limits(disk_soft_bytes=50 * GiB,
                                                   disk_hard_bytes=20 * GiB),
                               data=gated(lambda: ready(control), TiB, 10 * GiB))
    assert result['signal'] == signal.SIGKILL and result['stop_reason'] == 'disk_hard'


def test_a_kill_leaves_the_scratch_in_place(guarded):
    '''The supervisor never deletes: after a SIGKILL, the stand-in's `.part` and scratch stay.'''
    control = control_of(guarded)
    result = supervise_standin(guarded, 'scratch', str(guarded.scratch),
                               limits=quiet_limits(disk_hard_bytes=20 * GiB),
                               data=gated(lambda: ready(control), TiB, 10 * GiB))
    assert (result['kill_reason'], result['escalated'], result['failure']) == (
        'disk_hard', False, None)
    assert (guarded.scratch / 'x.part').is_dir()
    assert [path.name for path in guarded.scratch.glob('tmp*/*')] == ['rows.csv']


def test_deadline_sigterms(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(deadline_seconds=1),
                               clock=jumping_clock(lambda: ready(control), 1.0))
    assert result['stop_reason'] == 'deadline' and result['signal'] is None
    assert result['exit_status'] == 2 and result['failure']['class'].endswith('GuardStop')


def test_grace_expiry_escalates_to_kill(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'stubborn',
                               limits=quiet_limits(deadline_seconds=1, grace_seconds=1),
                               clock=jumping_clock(lambda: ready(control), 1.0))
    assert result['signal'] == signal.SIGKILL and result['stop_reason'] == 'deadline'
    assert result['escalated'] is True


def test_grace_expiry_records_its_kill_after_the_child_caught_the_stop(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'stubborn',
                               limits=quiet_limits(deadline_seconds=1, grace_seconds=1),
                               clock=jumping_clock(lambda: ready(control), 1.0))
    assert (control / 'stopped').exists()
    assert (result['kill_reason'], result['exit_status'], result['failure']) == (
        'grace', None, None)
    assert result['wall_seconds'] >= 2.0


def test_disk_floor_watches_the_temp_volume(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB),
                               temp=gated(lambda: ready(control), TiB, 40 * GiB))
    assert result['stop_reason'] == 'disk_soft'
    assert result['disk_low_bytes']['temp'] == 40 * GiB


def test_disk_low_point_keeps_each_volume(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB),
                               data=gated(lambda: ready(control), 60 * GiB, 70 * GiB),
                               temp=gated(lambda: ready(control), TiB, 40 * GiB))
    assert result['disk_low_bytes'] == {'data': 60 * GiB, 'temp': 40 * GiB}


def test_hard_disk_floor_watches_the_temp_volume(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(disk_hard_bytes=20 * GiB),
                               temp=gated(lambda: ready(control), TiB, 10 * GiB))
    assert (result['stop_reason'], result['signal']) == ('disk_hard', signal.SIGKILL)


class Latch:
    '''Turns on at the first look after the stand-in is ready, and stays on.'''

    def __init__(self, control):
        self.control, self.on = control, False

    def look(self):
        self.on = self.on or ready(self.control)
        return self.on


def test_footprint_is_checked_before_the_disk_floors(guarded):
    control = control_of(guarded)
    latch = Latch(control)
    result = supervise_standin(
        guarded, 'sleep',
        limits=quiet_limits(footprint_bytes=100 * MiB, disk_hard_bytes=20 * GiB,
                            disk_interval=1e-6),
        footprint=lambda pid: 100 * MiB if latch.look() else MiB,
        data=lambda: 10 * GiB if latch.on else TiB)
    assert (result['stop_reason'], result['kill_reason']) == ('footprint', 'footprint')


def test_soft_disk_floor_is_checked_before_the_deadline(guarded):
    control = control_of(guarded)
    latch = Latch(control)
    result = supervise_standin(
        guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB, deadline_seconds=1),
        clock=lambda: time.monotonic() + (1.0 if latch.look() else 0.0),
        data=lambda: 40 * GiB if latch.on else TiB)
    assert result['stop_reason'] == 'disk_soft'


def test_footprint_at_the_limit_kills(guarded):
    control = control_of(guarded)
    result = supervise_standin(
        guarded, 'sleep', limits=quiet_limits(footprint_bytes=100 * MiB),
        footprint=lambda pid: 100 * MiB if ready(control) else 100 * MiB - 1)
    assert (result['stop_reason'], result['signal']) == ('footprint', signal.SIGKILL)
    assert result['peak_footprint_bytes'] == 100 * MiB


def test_free_space_at_the_hard_floor_is_a_soft_stop(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep',
                               limits=quiet_limits(disk_soft_bytes=50 * GiB,
                                                   disk_hard_bytes=20 * GiB),
                               data=gated(lambda: ready(control), TiB, 20 * GiB))
    assert (result['stop_reason'], result['signal'], result['exit_status']) == (
        'disk_soft', None, 2)


def test_free_space_at_the_soft_floor_does_not_stop(guarded):
    control = control_of(guarded)
    latch = Latch(control)
    result = supervise_standin(
        guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB, deadline_seconds=1),
        clock=lambda: time.monotonic() + (1.0 if latch.look() else 0.0),
        data=lambda: 50 * GiB if latch.on else TiB)
    assert result['stop_reason'] == 'deadline'


def test_the_deadline_is_reached_at_its_exact_value(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(deadline_seconds=1),
                               clock=staged_clock((lambda: ready(control), 1.0)))
    assert (result['stop_reason'], result['signal']) == ('deadline', None)
    assert result['wall_seconds'] == 1.0


def test_the_grace_period_ends_at_its_exact_value(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'stubborn',
                               limits=quiet_limits(deadline_seconds=1, grace_seconds=2),
                               clock=staged_clock((lambda: ready(control), 1.0),
                                                  (lambda: (control / 'stopped').exists(), 3.0)))
    assert (result['stop_reason'], result['kill_reason'], result['escalated']) == (
        'deadline', 'grace', True)


def test_footprint_check_continues_during_the_grace_period(guarded):
    control = control_of(guarded)
    result = supervise_standin(
        guarded, 'stubborn',
        limits=quiet_limits(deadline_seconds=1, footprint_bytes=100 * MiB),
        clock=jumping_clock(lambda: ready(control), 1.0),
        footprint=lambda pid: 100 * MiB if (control / 'stopped').exists() else MiB)
    assert (result['signal'], result['stop_reason'], result['kill_reason']) == (
        signal.SIGKILL, 'deadline', 'footprint')
    assert result['escalated'] is True


def test_hard_disk_check_continues_during_the_grace_period(guarded):
    control = control_of(guarded)
    result = supervise_standin(
        guarded, 'stubborn', limits=quiet_limits(deadline_seconds=1, disk_hard_bytes=20 * GiB),
        clock=jumping_clock(lambda: ready(control), 1.0),
        data=gated(lambda: (control / 'stopped').exists(), TiB, 10 * GiB))
    assert (result['signal'], result['stop_reason'], result['kill_reason']) == (
        signal.SIGKILL, 'deadline', 'disk_hard')
    assert result['escalated'] is True


def test_a_later_soft_stop_keeps_the_first_reason_and_its_grace(guarded):
    control = control_of(guarded)
    result = supervise_standin(
        guarded, 'stubborn',
        limits=quiet_limits(deadline_seconds=1, grace_seconds=1, disk_soft_bytes=50 * GiB),
        clock=jumping_clock(lambda: ready(control), 1.0),
        data=gated(lambda: (control / 'stopped').exists(), TiB, 40 * GiB))
    assert (result['stop_reason'], result['kill_reason'], result['escalated']) == (
        'deadline', 'grace', True)


# The supervisor: the launch record, samples and the result.

def capture_launch(control, seen):
    '''A free-space value: once the stand-in is ready, record the control files, then stop.'''
    def free_space():
        if not ready(control):
            return TiB
        if not seen:
            seen['launch'] = json.loads((control / 'launch.json').read_text())
            seen['files'] = sorted(path.name for path in control.iterdir())
        return 40 * GiB
    return free_space


def test_launch_record_exists_while_the_child_runs(guarded):
    control = control_of(guarded)
    manifest_size_before_launch = guarded.manifest.stat().st_size
    seen = {}
    supervise_standin(guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB),
                      data=capture_launch(control, seen))
    launch = seen['launch']
    assert launch['manifest_prefix']['bytes'] == manifest_size_before_launch
    assert launch['launch_git']['porcelain'] == ''


def test_launch_record_names_the_child_its_limits_and_its_volumes(guarded):
    control = control_of(guarded)
    limits = quiet_limits(disk_soft_bytes=50 * GiB, phase_interval=7.5)
    seen = {}
    result = supervise_standin(guarded, 'sleep', limits=limits, data=capture_launch(control, seen))
    launch = seen['launch']
    assert launch == {
        'manifest_prefix': guard.manifest_prefix(guarded.manifest),
        'launch_git': guard.git_state(guarded.repository),
        'limits': dataclasses.asdict(limits),
        'profile': guard.RUN_PROFILE,
        'volumes': guard.watched_volumes(guarded.data, TEMP),
        'argv': guard.child_argv([sys.executable, CHILDREN, 'sleep'], 'build',
                                 build_options(guarded.data, NEW_RUN), control_dir=control,
                                 repository=guarded.repository, parent_pid=os.getpid(),
                                 phase_interval=7.5, token=guard.TEST_TOKEN),
        'started_at': launch['started_at'],
    }
    started = datetime.fromisoformat(launch['started_at'])
    assert started.utcoffset() == timedelta(0)
    assert started <= datetime.fromisoformat(result['ended_at'])
    assert seen['files'] == ['child.stderr', 'child.stdout', 'launch.json', 'phase.log',
                             'preserved-before.json', 'ready', 'samples.jsonl']
    assert result['manifest_prefix'] == launch['manifest_prefix']


def test_result_records_measurements_and_git(guarded, monkeypatch):
    monkeypatch.setenv('POLARS_MAX_THREADS', '7')
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    result = supervise_standin(guarded, 'profile', VERIFIED, command='verify')
    assert result['ok'] is True and result['wall_seconds'] > 0 and result['max_rss_bytes'] > 0
    assert result['launch_git'] == result['exit_git'] and result['launch_git']['porcelain'] == ''
    assert result['response']['env'] == guard.RUN_PROFILE
    assert (control / 'samples.jsonl').exists() and (control / 'child.stderr').exists()


def test_result_json_holds_the_whole_result(guarded):
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    limits = quiet_limits()
    result = supervise_standin(guarded, 'ok', VERIFIED, command='verify', limits=limits)
    assert set(result) == RESULT_KEYS
    assert json.loads((control / 'result.json').read_text()) == result
    assert sorted(path.name for path in control.iterdir()) == [
        'child.stderr', 'child.stdout', 'launch.json', 'phase.log', 'result.json',
        'samples.jsonl']
    assert {key: result[key] for key in (
        'command', 'run_id', 'data_dir', 'repository', 'python', 'profile', 'limits',
        'volumes', 'exit_status', 'signal', 'stop_reason', 'kill_reason', 'escalated',
        'failure', 'response', 'verify_status', 'outputs_sha256', 'bundle',
        'preserved_inventory_sha256', 'ok', 'last_phase', 'disk_low_bytes')} == {
        'command': 'verify', 'run_id': NEW_RUN, 'data_dir': str(guarded.data),
        'repository': str(guarded.repository), 'python': sys.executable,
        'profile': guard.RUN_PROFILE, 'limits': dataclasses.asdict(limits),
        'volumes': guard.watched_volumes(guarded.data, TEMP), 'exit_status': 0,
        'signal': None, 'stop_reason': None, 'kill_reason': None, 'escalated': False,
        'failure': None, 'response': {'status': 'verified'}, 'verify_status': 'verified',
        'outputs_sha256': None, 'bundle': None, 'preserved_inventory_sha256': None, 'ok': True,
        'last_phase': None, 'disk_low_bytes': {'data': TiB, 'temp': TiB},
    }
    assert result['manifest_prefix'] == guard.manifest_prefix(guarded.manifest)
    assert result['exit_git'] == guard.git_state(guarded.repository)
    assert type(result['peak_footprint_bytes']) is int
    assert datetime.fromisoformat(result['started_at']) <= datetime.fromisoformat(
        result['ended_at'])


def test_result_reads_the_failure_and_the_last_phase(guarded):
    control = control_of(guarded)
    result = supervise_standin(guarded, 'fail', limits=quiet_limits(phase_interval=0.05))
    assert (result['exit_status'], result['signal'], result['stop_reason'], result['ok']) == (
        2, None, None, False)
    assert result['failure'] == read_failure(control)
    assert (result['failure']['class'], result['failure']['errno']) == (
        'builtins.OSError', errno.ENOSPC)
    assert (control / 'phase.log').read_text().count('Phase dump after ') >= 2
    assert result['last_phase'] == guard.last_phase(control / 'phase.log')
    assert result['last_phase']['frames'] and result['response'] is None


def test_samples_record_each_disk_interval(guarded):
    '''A clock that moves one second a tick makes each line cover exactly five footprint
    samples. Every five samples after the first hold one of 3 MiB, the rest are 1 MiB.'''
    control = control_of(guarded)
    counter, samples, looks = itertools.count(), itertools.count(1), []

    def footprint(pid):
        index = next(samples)
        return 5 * MiB if index == 1 else 3 * MiB if (index - 2) % 5 == 1 else MiB

    def free_space():
        looks.append(1)
        return 40 * GiB if ready(control) and len(looks) > 4 else TiB

    result = supervise_standin(
        guarded, 'sleep',
        limits=quiet_limits(disk_soft_bytes=50 * GiB, disk_interval=5.0,
                            footprint_interval=0.01),
        clock=lambda: float(next(counter)), footprint=footprint, data=free_space)
    lines = read_samples(control)
    assert len(lines) >= 4
    assert all(set(line) == {'t', 'footprint_max', 'footprint_last', 'free'} for line in lines)
    assert (lines[0]['footprint_max'], lines[0]['footprint_last']) == (5 * MiB, 5 * MiB)
    assert {(line['footprint_max'], line['footprint_last']) for line in lines[1:]} == {
        (3 * MiB, MiB)}
    times = [line['t'] for line in lines]
    assert times[0] >= 0 and all(later - earlier >= 4.0 for earlier, later in zip(times,
                                                                                 times[1:]))
    data = [line['free']['data'] for line in lines]
    first_low = data.index(40 * GiB)
    assert set(data[:first_low]) == {TiB} and set(data[first_low:]) == {40 * GiB}
    assert {line['free']['temp'] for line in lines} == {TiB}
    assert result['peak_footprint_bytes'] == 5 * MiB
    assert result['disk_low_bytes'] == {'data': 40 * GiB, 'temp': TiB}


def test_child_environment_adds_the_run_profile(guarded, monkeypatch):
    monkeypatch.setenv('POLARS_MAX_THREADS', '7')
    monkeypatch.setenv('POLARS_IDEAL_MORSEL_SIZE', '99')
    monkeypatch.setenv('STAGE9_GUARD_TEST_VARIABLE', 'kept')
    (guarded.targets / NEW_RUN).mkdir()
    result = supervise_standin(guarded, 'profile', VERIFIED, command='verify')
    assert result['response']['env'] == {'POLARS_MAX_THREADS': '1',
                                         'POLARS_IDEAL_MORSEL_SIZE': '8192'}
    assert os.environ['POLARS_MAX_THREADS'] == '7'


def test_supervise_without_a_prefix_runs_the_repository_script(guarded, venv_repository):
    '''The default prefix starts `<repository>/.venv/bin/python <repository>/scripts/...`. The
    test token makes the real `child_main` refuse at once, so no `CHILD_TOKEN` child runs.'''
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    try:
        with time_limit():
            result = guard.supervise('verify', verify_options(guarded.data, NEW_RUN),
                                     data_dir=guarded.data, repository=venv_repository,
                                     limits=quiet_limits(), probes=probes(guarded),
                                     token=guard.TEST_TOKEN)
    finally:
        kill_children_of(control)
    python = venv_repository / '.venv' / 'bin' / 'python'
    launch = json.loads((control / 'launch.json').read_text())
    assert launch['argv'][:4] == [str(python), str(venv_repository / 'scripts/stage9_guard.py'),
                                  'child', guard.TEST_TOKEN]
    assert result['python'] == str(python)
    assert (result['exit_status'], result['failure']['class']) == (2, '__main__.WrongChildToken')


# The supervisor: what makes a run ok.

def test_build_pin_is_the_supervisors_own_hash(guarded, capsys):
    run_dir = guarded.targets / NEW_RUN
    result = supervise_standin(guarded, 'publish', str(run_dir), '11', 'right', 'ok')
    outputs = run_dir / 'outputs.json'
    assert result['outputs_sha256'] == hashlib.sha256(outputs.read_bytes()).hexdigest()
    assert result['ok'] is True and result['bundle'] == guard.bundle_size(run_dir)
    # A second case prints a wrong outputs_sha256: result['ok'] is False, exit 1.
    second = NEW_RUN + 'b'
    second_dir = guarded.targets / second
    control = control_of(guarded, run_id=second)
    capsys.readouterr()
    argv = ['build', *build_options(guarded.data, second), '--repository',
            str(guarded.repository), *QUIET_FLAGS]
    code = run_cli(guarded, argv, control=control,
                   prefix=[sys.executable, CHILDREN, 'publish', str(second_dir), '11', '0' * 64,
                           'ok'])
    printed = capsys.readouterr().out
    wrong = json.loads(printed)
    assert code == 1 and wrong['ok'] is False and printed.count('\n') == 1
    assert wrong['response']['outputs_sha256'] == '0' * 64
    assert wrong['outputs_sha256'] == sha256_of(second_dir / 'outputs.json')
    assert wrong == json.loads((control / 'result.json').read_text())


@pytest.mark.parametrize('count, exit_mode', [('10', 'ok'), ('12', 'ok'), ('11', 'fail')])
def test_build_ok_needs_eleven_files_and_a_clean_exit(guarded, count, exit_mode):
    run_dir = guarded.targets / NEW_RUN
    result = supervise_standin(guarded, 'publish', str(run_dir), count, 'right', exit_mode)
    assert result['bundle']['files'] == int(count)
    assert result['response']['outputs_sha256'] == result['outputs_sha256']
    assert result['outputs_sha256'] == sha256_of(run_dir / 'outputs.json')
    assert result['ok'] is False


def test_build_without_a_bundle_records_none(guarded):
    result = supervise_standin(guarded, 'fail')
    assert (result['outputs_sha256'], result['bundle'], result['verify_status']) == (
        None, None, None)


@pytest.mark.parametrize('mode, answer, status', [
    ('ok', '{"status": "refused"}', 'refused'),
    ('print-fail', VERIFIED, 'verified'),
])
def test_verify_ok_needs_a_clean_exit_and_the_verified_status(guarded, mode, answer, status):
    (guarded.targets / NEW_RUN).mkdir()
    result = supervise_standin(guarded, mode, answer, command='verify')
    assert (result['verify_status'], result['ok']) == (status, False)


def test_build_records_the_preserved_inventory_it_saw_at_launch(guarded):
    write_tree(guarded.targets, OLD_TARGET_FILES)
    write_tree(guarded.controls, OLD_CONTROL_FILES)
    result = supervise_standin(guarded, 'publish', str(guarded.targets / NEW_RUN), '11',
                               'right', 'ok')
    preserved = control_of(guarded) / 'preserved-before.json'
    assert json.loads(preserved.read_text()) == guard.preserved_inventory(guarded.data)
    assert len(json.loads(preserved.read_text())) == len(OLD_PATHS)
    assert result['preserved_inventory_sha256'] == sha256_of(preserved)


# The supervisor: post-checks.

def built_run(guarded):
    '''A stand-in build of `NEW_RUN` beside the r1 to r3 paths.'''
    write_tree(guarded.targets, OLD_TARGET_FILES)
    write_tree(guarded.controls, OLD_CONTROL_FILES)
    result = supervise_standin(guarded, 'publish', str(guarded.targets / NEW_RUN), '11',
                               'right', 'ok')
    assert result['ok'] is True
    return result


def append_to(manifest, text):
    with manifest.open('a') as stream:
        stream.write(text)


def test_post_checks_detect_manifest_rewrite_and_preservation_change(guarded):
    built_run(guarded)
    assert guard.post_checks(NEW_RUN, guarded.data) == {
        'prefix_equal': True, 'appended_lines': 0, 'names_written_path': False,
        'preserved_equal': True}
    append_to(guarded.manifest, entry('osha/summary/2025/ITA_Summary_2025.csv'))
    checks = guard.post_checks(NEW_RUN, guarded.data)
    assert checks['prefix_equal'] is True and checks['preserved_equal'] is True
    assert checks['appended_lines'] == 1
    part_file = guarded.targets / 'stage9_acs_targets_20261019_r1.part' / 'inputs.json'
    part_file.write_bytes(part_file.read_bytes() + b' ')
    assert guard.post_checks(NEW_RUN, guarded.data)['preserved_equal'] is False


def test_post_checks_detect_a_rewritten_manifest(guarded):
    built_run(guarded)
    guarded.manifest.write_text('X' + BASE_ENTRIES[1:])
    assert guard.post_checks(NEW_RUN, guarded.data)['prefix_equal'] is False


@pytest.mark.parametrize('path, named', [
    ('derived/acs/targets/' + NEW_RUN + '/outputs.json', True),
    ('derived/acs/targets/' + NEW_RUN + '.part/inputs.json', True),
    ('derived/acs/targets/' + NEW_RUN + '-scratch-k2x9/rows.csv', True),
    ('derived/acs/target-controls/' + NEW_RUN + '-guard/result.json', True),
    ('derived/acs/target-controls/' + NEW_RUN + '-verify-guard/result.json', True),
    ('derived/acs/targets/stage9_acs_targets_20261021_r3.part/x', False),
    ('raw/derived/acs/targets/' + NEW_RUN + '/x', False),
    ('osha/summary/2025/ITA_Summary_2025.csv', False),
])
def test_post_checks_name_each_path_the_run_wrote(guarded, path, named):
    built_run(guarded)
    append_to(guarded.manifest, entry(path))
    checks = guard.post_checks(NEW_RUN, guarded.data)
    assert (checks['names_written_path'], checks['appended_lines']) == (named, 1)


def test_post_checks_write_nothing(guarded):
    built_run(guarded)
    before = snapshot(guarded.root)
    guard.post_checks(NEW_RUN, guarded.data)
    assert snapshot(guarded.root) == before


def test_post_checks_refuse_a_missing_build_control_and_an_unsafe_id(guarded):
    (guarded.targets / NEW_RUN).mkdir()
    supervise_standin(guarded, 'ok', VERIFIED, command='verify')
    for run_id, reason in ((NEW_RUN, 'build control unreadable'),
                           ('r4/../escape', 'unsafe run ID')):
        with pytest.raises(guard.GuardRefusal) as refusal:
            guard.post_checks(run_id, guarded.data)
        assert refusal.value.reason == reason


# The supervisor: the command line.

LIMIT_FLAGS = {
    'footprint_bytes': '101', 'disk_soft_bytes': '102', 'disk_hard_bytes': '103',
    'deadline_seconds': '104.5', 'grace_seconds': '105.5', 'launch_floor_bytes': '106',
    'footprint_interval': '0.5', 'disk_interval': '1.5', 'phase_interval': '2.5',
}


def recording_supervise(monkeypatch, answer):
    calls = []

    def record(command, options, **keywords):
        calls.append((command, options, keywords))
        return answer

    monkeypatch.setattr(guard, 'supervise', record)
    return calls


def test_cli_passes_the_operation_and_one_flag_per_limit(guarded, monkeypatch, capsys):
    assert list(LIMIT_FLAGS) == [field.name for field in dataclasses.fields(guard.Limits)]
    calls = recording_supervise(monkeypatch, {'ok': True, 'b': 2, 'a': 1})
    fake = probes(guarded)
    options = build_options(guarded.data, NEW_RUN)
    pairs = [options[index:index + 2] for index in range(1, len(options), 2)]
    flags = [part for name, value in LIMIT_FLAGS.items()
             for part in ('--' + name.replace('_', '-'), value)]
    argv = ['build', '--repository', str(guarded.repository), *flags[:6], options[0],
            *[part for pair in reversed(pairs) for part in pair], *flags[6:]]
    assert guard.main(argv, probes=fake) == 0
    assert capsys.readouterr() == ('{"a": 1, "b": 2, "ok": true}\n', '')
    limits = guard.Limits(footprint_bytes=101, disk_soft_bytes=102, disk_hard_bytes=103,
                          deadline_seconds=104.5, grace_seconds=105.5, launch_floor_bytes=106,
                          footprint_interval=0.5, disk_interval=1.5, phase_interval=2.5)
    assert calls == [('build', options, {
        'data_dir': guarded.data, 'repository': guarded.repository, 'limits': limits,
        'probes': fake, 'child_prefix': None, 'token': guard.CHILD_TOKEN})]
    assert type(calls[0][2]['limits'].footprint_bytes) is int


def test_cli_defaults_to_the_spec_limits_this_repository_and_real_probes(guarded, monkeypatch,
                                                                        capsys):
    calls = recording_supervise(monkeypatch, {'ok': False})
    sentinel = object()
    monkeypatch.setattr(guard.Probes, 'default', staticmethod(lambda: sentinel))
    assert guard.main(['verify', *verify_options(guarded.data, NEW_RUN)]) == 1
    assert capsys.readouterr() == ('{"ok": false}\n', '')
    command, options, keywords = calls[0]
    assert (command, options) == ('verify', verify_options(guarded.data, NEW_RUN))
    assert keywords == {'data_dir': guarded.data, 'repository': PROJECT_ROOT,
                        'limits': guard.Limits(), 'probes': sentinel, 'child_prefix': None,
                        'token': guard.CHILD_TOKEN}


def test_cli_preflight_only_prints_and_writes_nothing(guarded, venv_repository, capsys):
    before = snapshot(guarded.root)
    fake = probes(guarded, data=400 * GiB, temp=300 * GiB)
    argv = ['build', *build_options(guarded.data, NEW_RUN), '--repository', str(venv_repository),
            '--preflight-only']
    assert guard.main(argv, probes=fake) == 0
    expected = guard.preflight('build', NEW_RUN, guarded.data, venv_repository, guard.Limits(),
                               fake)
    assert capsys.readouterr() == (json.dumps(expected, sort_keys=True) + '\n', '')
    assert snapshot(guarded.root) == before


@pytest.mark.parametrize('case, reason', [
    ('old_run_id', 'run ID of a preserved run'),
    ('word_for_a_number', 'the command line does not parse'),
    ('abbreviated_flag', 'the command line does not parse'),
    ('zero_interval', 'limits are not valid'),
    ('preflight_below_floor', 'below the launch floor'),
    ('post_checks_without_control', 'build control unreadable'),
])
def test_cli_refusals_print_one_line_and_exit_2(guarded, capsys, case, reason):
    run_id, extra = NEW_RUN, []
    if case == 'old_run_id':
        run_id = guard.OLD_RUN_IDS[2]
    elif case == 'word_for_a_number':
        extra = ['--deadline-seconds', 'soon']
    elif case == 'abbreviated_flag':
        extra = ['--footprint', '1']
    elif case == 'zero_interval':
        extra = ['--disk-interval', '0']
    elif case == 'preflight_below_floor':
        extra = ['--launch-floor-bytes', str(TiB + 1), '--preflight-only']
    argv = ['build', *build_options(guarded.data, run_id), '--repository',
            str(guarded.repository), *extra]
    if case == 'post_checks_without_control':
        argv = ['post-checks', NEW_RUN, '--data-dir', str(guarded.data)]
    before = snapshot(guarded.root)
    code = run_cli(guarded, argv, control=control_of(guarded, run_id=run_id),
                   prefix=started_prefix(guarded))
    assert (code, *capsys.readouterr()) == (2, '', 'Stage 9 guard refused: ' + reason + '\n')
    assert snapshot(guarded.root) == before and not guarded.marker.exists()


def test_cli_post_checks_print_one_line_and_exit_by_the_checks(guarded, capsys):
    built_run(guarded)
    argv = ['post-checks', NEW_RUN, '--data-dir', str(guarded.data)]
    capsys.readouterr()
    assert guard.main(argv) == 0
    printed = capsys.readouterr().out
    assert printed.count('\n') == 1
    assert json.loads(printed) == guard.post_checks(NEW_RUN, guarded.data)
    append_to(guarded.manifest, entry('osha/summary/2025/ITA_Summary_2025.csv'))
    assert guard.main(argv) == 0
    append_to(guarded.manifest, entry('derived/acs/targets/' + NEW_RUN + '/outputs.json'))
    assert guard.main(argv) == 1
    assert json.loads(capsys.readouterr().out.splitlines()[-1])['names_written_path'] is True


def test_cli_post_checks_exit_1_on_a_preservation_change(guarded, capsys):
    built_run(guarded)
    (guarded.controls / 'stage9_acceptance_20261021_r2' / 'new.json').write_text('{}')
    assert guard.main(['post-checks', NEW_RUN, '--data-dir', str(guarded.data)]) == 1
    assert json.loads(capsys.readouterr().out.splitlines()[-1])['preserved_equal'] is False


def test_cli_without_a_known_command_prints_usage(capsys):
    assert guard.main(['compare-runs', NEW_RUN]) == 2
    out, err = capsys.readouterr()
    assert out == '' and err.startswith('usage: ')
    forms = [line.split('stage9_guard.py ', 1)[1].split()[0] for line in err.splitlines()]
    assert forms == ['{build,verify}', 'post-checks', 'child']


SUPERVISOR_WRAPPER = """
import atexit
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, sys.argv[1])
import stage9_guard as guard

spec = json.loads(Path(sys.argv[2]).read_text())
atexit.register(lambda: Path(spec['modules']).write_text(json.dumps(sorted(sys.modules))))
probes = guard.Probes(guard.phys_footprint, lambda path: spec['free'], time.monotonic)
sys.exit(guard.main(spec['argv'], child_prefix=spec['prefix'], token=guard.TEST_TOKEN,
                    probes=probes))
"""


def test_supervisor_never_imports_polars(guarded):
    '''The supervisor CLI, run in a subprocess on an `ok` stand-in, loads neither package.'''
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    spec, modules = guarded.tmp / 'wrapper.json', guarded.tmp / 'modules.json'
    spec.write_text(json.dumps({
        'argv': ['verify', *verify_options(guarded.data, NEW_RUN), '--repository',
                 str(guarded.repository), *QUIET_FLAGS],
        'prefix': [sys.executable, CHILDREN, 'ok', VERIFIED], 'free': TiB,
        'modules': str(modules)}))
    try:
        completed = subprocess.run([sys.executable, '-c', SUPERVISOR_WRAPPER, SCRIPTS, str(spec)],
                                   capture_output=True, text=True, timeout=60)
    finally:
        kill_children_of(control)
    assert (completed.returncode, completed.stderr) == (0, '')
    assert completed.stdout.count('\n') == 1
    assert json.loads(completed.stdout) == json.loads((control / 'result.json').read_text())
    top_level_modules = {name.partition('.')[0] for name in json.loads(modules.read_text())}
    assert 'stage9_guard' in top_level_modules
    assert not {'polars', 'embedding_data'} & top_level_modules


# The supervisor: further input shapes.

def test_child_output_lands_in_the_control_directory(guarded):
    control = control_of(guarded)
    supervise_standin(guarded, 'print-fail', VERIFIED)
    assert (control / 'child.stdout').read_text() == '{"status": "verified"}\n'
    assert (control / 'child.stderr').read_text() == guard.FAILURE_LINE + '\n'


def test_samples_are_on_disk_while_the_child_runs(guarded):
    control = control_of(guarded)
    seen = []

    def free_space():
        if ready(control):
            seen[:] = [read_samples(control)]
        return 40 * GiB if seen and len(seen[0]) >= 2 else TiB

    supervise_standin(guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB),
                      data=free_space)
    assert len(seen[0]) >= 2 and all(set(line) == {'t', 'footprint_max', 'footprint_last',
                                                  'free'} for line in seen[0])


def test_sample_times_count_from_the_child_start(guarded):
    control = control_of(guarded)
    counter = itertools.count()

    def free_space():
        return 40 * GiB if ready(control) else TiB

    supervise_standin(guarded, 'sleep',
                      limits=quiet_limits(disk_soft_bytes=50 * GiB, disk_interval=5.0),
                      clock=lambda: 1000.0 + next(counter), data=free_space)
    assert read_samples(control)[0]['t'] == 1.0


def test_max_rss_is_in_bytes(guarded):
    result = supervise_standin(guarded, 'alloc', str(512 * MiB),
                               limits=quiet_limits(footprint_bytes=256 * MiB))
    assert result['max_rss_bytes'] >= 128 * MiB


def test_git_state_is_taken_at_launch_and_again_at_exit(guarded):
    control = control_of(guarded)
    loose = guarded.repository / 'loose.txt'

    def free_space():
        if ready(control) and not loose.exists():
            loose.write_text('loose\n')
        return 40 * GiB if loose.exists() else TiB

    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(disk_soft_bytes=50 * GiB),
                               data=free_space)
    assert result['launch_git']['porcelain'] == ''
    assert result['exit_git'] == {'head': result['launch_git']['head'],
                                  'porcelain': '?? loose.txt\n'}


def test_result_start_time_is_the_launch_record_time(guarded):
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    result = supervise_standin(guarded, 'ok', VERIFIED, command='verify')
    launch = json.loads((control / 'launch.json').read_text())
    assert result['started_at'] == launch['started_at']
    assert datetime.fromisoformat(result['started_at']) < datetime.fromisoformat(
        result['ended_at'])


def test_a_failing_supervisor_stops_the_child_cleanly(guarded):
    '''If a probe fails while the child runs, the supervisor sends SIGTERM before it raises.'''
    control = control_of(guarded)

    def footprint(pid):
        if ready(control):
            raise RuntimeError('the probe failed')
        return MiB

    try:
        with pytest.raises(RuntimeError), time_limit():
            guard.supervise('build', build_options(guarded.data, NEW_RUN), data_dir=guarded.data,
                            repository=guarded.repository, limits=quiet_limits(),
                            probes=probes(guarded, footprint=footprint),
                            child_prefix=[sys.executable, CHILDREN, 'scratch',
                                          str(guarded.scratch)],
                            token=guard.TEST_TOKEN)
        deadline = time.monotonic() + 15
        while not (control / 'failure.json').exists() and time.monotonic() < deadline:
            time.sleep(0.05)
    finally:
        kill_children_of(control)
    assert read_failure(control)['class'].endswith('GuardStop')
    assert no_part_or_scratch_left(guarded.scratch)
    assert not (control / 'result.json').exists()


# The supervisor: survivors of the mutant screen.

@pytest.mark.parametrize('command', ['build', 'verify'])
def test_preflight_alone_refuses_an_existing_control_directory(guarded, command):
    '''`--preflight-only` has no exclusive `mkdir` behind it, so preflight must refuse.'''
    if command == 'verify':
        (guarded.targets / NEW_RUN).mkdir()
    control_of(guarded, command).mkdir(parents=True)
    with pytest.raises(guard.GuardRefusal) as refusal:
        guard.preflight(command, NEW_RUN, guarded.data, guarded.repository, quiet_limits(),
                        probes(guarded), child_prefix=started_prefix(guarded))
    assert refusal.value.reason == 'control directory exists'


def test_max_rss_is_not_scaled_up(guarded):
    result = supervise_standin(guarded, 'alloc', str(512 * MiB),
                               limits=quiet_limits(footprint_bytes=256 * MiB))
    assert result['max_rss_bytes'] <= 4 * GiB


def test_cli_refuses_an_unambiguous_abbreviation(guarded, capsys):
    argv = ['build', *build_options(guarded.data, NEW_RUN), '--repository',
            str(guarded.repository), '--grace', '1']
    before = snapshot(guarded.root)
    code = run_cli(guarded, argv, control=control_of(guarded), prefix=started_prefix(guarded))
    assert (code, *capsys.readouterr()) == (
        2, '', 'Stage 9 guard refused: the command line does not parse\n')
    assert snapshot(guarded.root) == before and not guarded.marker.exists()


def test_supervise_passes_its_token_to_the_child_argv(guarded, monkeypatch):
    '''The token reaches `child_argv`. The recorder still starts the stand-in with the test
    token, so no child carries another token on its command line.'''
    tokens = []
    original = guard.child_argv

    def record(*args, token, **keywords):
        tokens.append(token)
        return original(*args, token=guard.TEST_TOKEN, **keywords)

    monkeypatch.setattr(guard, 'child_argv', record)
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    try:
        with time_limit():
            result = guard.supervise('verify', verify_options(guarded.data, NEW_RUN),
                                     data_dir=guarded.data, repository=guarded.repository,
                                     limits=quiet_limits(), probes=probes(guarded),
                                     child_prefix=[sys.executable, CHILDREN, 'ok', VERIFIED],
                                     token='stage9_guard_named_token')
    finally:
        kill_children_of(control)
    assert tokens == ['stage9_guard_named_token'] and result['ok'] is True


def test_a_non_finite_answer_is_no_answer(guarded):
    '''A `NaN` in the child's stdout is not an answer, and `result.json` is still written.'''
    (guarded.targets / NEW_RUN).mkdir()
    control = control_of(guarded, 'verify')
    result = supervise_standin(guarded, 'ok', '{"status": NaN}', command='verify')
    assert (result['response'], result['verify_status'], result['ok']) == (None, None, False)
    assert (control / 'child.stdout').read_text() == '{"status": NaN}\n'
    assert json.loads((control / 'result.json').read_text()) == result


# The supervisor: a footprint probe that fails.

def refusing_footprint(condition):
    '''The real footprint until `condition()` holds, then `PermissionError` on every call.'''
    def footprint(pid):
        if condition():
            raise PermissionError(errno.EPERM, 'probe refused')
        return guard.phys_footprint(pid)
    return footprint


def test_a_footprint_probe_that_keeps_failing_stops_the_child(guarded):
    '''Without the probe the footprint limit cannot hold, so the supervisor stops the child
    cleanly. The error is not `ProcessLookupError`: the child is alive.'''
    control = control_of(guarded)
    result = supervise_standin(guarded, 'sleep',
                               footprint=refusing_footprint(lambda: ready(control)))
    assert (result['stop_reason'], result['kill_reason'], result['escalated'],
            result['signal']) == ('footprint_probe', None, False, None)
    assert result['exit_status'] == 2 and result['failure']['class'].endswith('GuardStop')
    assert result['footprint_probe_failures'] >= guard.FOOTPRINT_PROBE_LIMIT


@pytest.mark.parametrize('extra, reason', [(-1, 'deadline'), (0, 'footprint_probe')])
def test_the_footprint_probe_stops_after_its_limit_of_failures_in_a_row(guarded, extra,
                                                                        reason):
    '''Failures in a row, then one success, over and over: one short of the limit never stops
    the child, so the deadline does. A success resets the run.'''
    control = control_of(guarded)
    in_a_row = guard.FOOTPRINT_PROBE_LIMIT + extra
    calls = []

    def footprint(pid):
        if not ready(control):
            return guard.phys_footprint(pid)
        calls.append(pid)
        if len(calls) % (in_a_row + 1):
            raise PermissionError(errno.EPERM, 'probe refused')
        return guard.phys_footprint(pid)

    result = supervise_standin(guarded, 'sleep', limits=quiet_limits(deadline_seconds=1),
                               footprint=footprint,
                               clock=jumping_clock(lambda: len(calls) >= 4 * (in_a_row + 1),
                                                   1.0))
    assert (result['stop_reason'], result['signal']) == (reason, None)
    assert result['footprint_probe_failures'] >= in_a_row


def test_a_failing_footprint_probe_keeps_an_earlier_stop_reason(guarded):
    '''The probe fails only after the child caught a deadline stop: the reason and the grace
    period stay the deadline's.'''
    control = control_of(guarded)
    result = supervise_standin(
        guarded, 'stubborn', limits=quiet_limits(deadline_seconds=1, grace_seconds=1),
        footprint=refusing_footprint(lambda: (control / 'stopped').exists()),
        clock=jumping_clock(lambda: ready(control), 1.0))
    assert (result['stop_reason'], result['kill_reason'], result['escalated']) == (
        'deadline', 'grace', True)
    assert result['footprint_probe_failures'] >= guard.FOOTPRINT_PROBE_LIMIT


def test_a_footprint_probe_that_works_records_no_failure(guarded):
    result = supervise_standin(guarded, 'ok', VERIFIED)
    assert (result['footprint_probe_failures'], result['stop_reason']) == (0, None)


# The supervisor: review answers.

@pytest.mark.parametrize('stop', ['disk_hard', 'footprint'])
def test_a_kill_leaves_the_runs_part_and_scratch(guarded, stop):
    '''Preflight refuses `<run>.part` and `<run>-scratch-*` before launch, so they appear once
    the child is ready. After a SIGKILL both stay, contents and all: removal needs the owner.'''
    control = control_of(guarded)
    part = guarded.targets / (NEW_RUN + '.part')
    scratch = guarded.targets / (NEW_RUN + '-scratch-x')

    def placed():
        if ready(control) and not scratch.exists():
            part.mkdir()
            (part / 'inputs.json').write_text('{}\n')
            scratch.mkdir()
            (scratch / 'rows.csv').write_text('a,b\n')
        return scratch.exists()

    if stop == 'disk_hard':
        result = supervise_standin(guarded, 'sleep',
                                   limits=quiet_limits(disk_hard_bytes=20 * GiB),
                                   data=gated(placed, TiB, 10 * GiB))
    else:
        result = supervise_standin(
            guarded, 'sleep',
            footprint=lambda pid: 25 * GiB if placed() else guard.phys_footprint(pid))
    assert (result['kill_reason'], result['signal']) == (stop, signal.SIGKILL)
    assert sorted(path.relative_to(guarded.targets).as_posix()
                  for path in guarded.targets.rglob('*')) == [
        NEW_RUN + '-scratch-x', NEW_RUN + '-scratch-x/rows.csv',
        NEW_RUN + '.part', NEW_RUN + '.part/inputs.json']


def test_grace_expiry_after_a_soft_disk_stop_kills(guarded):
    '''A child that outlasts a soft-disk SIGTERM is killed when the grace period ends.'''
    control = control_of(guarded)
    result = supervise_standin(guarded, 'stubborn',
                               limits=quiet_limits(disk_soft_bytes=50 * GiB, grace_seconds=1),
                               data=gated(lambda: ready(control), TiB, 40 * GiB))
    assert (result['stop_reason'], result['kill_reason'], result['escalated']) == (
        'disk_soft', 'grace', True)
    assert result['signal'] == signal.SIGKILL


@pytest.mark.parametrize('run_id', ['_r4', '-r4'])
def test_a_run_id_must_start_with_a_letter_or_digit(guarded, run_id):
    before = snapshot(guarded.root)
    for check in (lambda: guard.preflight('build', run_id, guarded.data, guarded.repository,
                                          quiet_limits(), probes(guarded),
                                          child_prefix=started_prefix(guarded)),
                  lambda: guard.post_checks(run_id, guarded.data)):
        with pytest.raises(guard.GuardRefusal) as refusal:
            check()
        assert refusal.value.reason == 'unsafe run ID'
    assert snapshot(guarded.root) == before and not guarded.marker.exists()


# The dry run on the synthetic V12 fixture chain.

FIXTURE_CHILD = str(PROJECT_ROOT / 'tests' / 'stage9_guard_fixture_child.py')
DRY_RUN_TIME_LIMIT = 1800.0
TRIGGER_SECONDS = 2.0
REGISTRY_ATTRIBUTES = ('REGISTRY', 'CT_REGISTRY')
FIXTURE_REGISTRIES = {
    ('embedding_data.acs_mapping_references', 'REGISTRY'),
    ('embedding_data.acs_mapping_references', 'CT_REGISTRY'),
    ('embedding_data.code_references', 'REGISTRY'),
    ('embedding_data.geography_references', 'REGISTRY'),
    ('embedding_data.ipums_references', 'REGISTRY'),
}
DRY_LIMITS = {'launch_floor_bytes': 0, 'disk_soft_bytes': 0, 'disk_hard_bytes': 0,
              'phase_interval': 0.5}
# A forced disk or deadline stop is seen at the next disk sample, 30 s apart in production.
FORCED_LIMITS = DRY_LIMITS | {'disk_interval': 0.5}
DISK_FLOORS = {'disk_soft_bytes': 50 * GiB, 'disk_hard_bytes': 20 * GiB}


def registry_state():
    '''Every `REGISTRY` and `CT_REGISTRY` of each loaded `embedding_data` module, by name.'''
    return {(name, attribute): getattr(module, attribute)
            for name, module in sorted(sys.modules.items())
            if name.startswith('embedding_data.') and module is not None
            for attribute in REGISTRY_ATTRIBUTES if hasattr(module, attribute)}


@pytest.fixture(scope='module')
def seeded(tmp_path_factory):
    '''The synthetic V12 chain through the Stage 8 mapping, seeded once for the module.

    The chain's registry patches hold only in this process, so their values go to a pickle for
    the fixture child, and the patches end before the tests run. The pickle holds plain data
    (`dumps_registries`), because an earlier test in this process may have reloaded a registry's
    module. The data root also holds stand-ins of the preserved r1 to r3 paths, so
    `preserved_equal` compares real entries, and the teardown checks that no dry run changed
    them. The pickle and the clean throwaway repository lie outside the data root.
    '''
    from acs_target_fixtures import authenticated_mapping, prepare_target_delivery
    from stage9_guard_fixture_child import dumps_registries

    root = tmp_path_factory.mktemp('guard-dry-run')
    with pytest.MonkeyPatch.context() as patch:
        fixture = authenticated_mapping(root, patch, prepare_acs=prepare_target_delivery)
        state = registry_state()
    assert FIXTURE_REGISTRIES <= set(state)
    state_pickle = root / 'registries.pickle'
    state_pickle.write_bytes(dumps_registries(state))
    data_dir = Path(fixture['data_dir'])
    write_tree(data_dir / guard.TARGETS_PATH, OLD_TARGET_FILES)
    write_tree(data_dir / guard.CONTROLS_PATH, OLD_CONTROL_FILES)
    preserved = guard.preserved_inventory(data_dir)
    assert preserved
    yield SimpleNamespace(data_dir=data_dir, targets=data_dir / guard.TARGETS_PATH,
                          request=fixture['request'],
                          mapping_pin=fixture['mapping_outputs_sha256'],
                          state_pickle=state_pickle,
                          repository=make_repository(root / 'repository'))
    assert guard.preserved_inventory(data_dir) == preserved


def test_fixture_child_rebuilds_registries_from_the_current_classes(tmp_path, monkeypatch):
    '''A reloaded module leaves its registry holding instances of a stale class, which `pickle`
    refuses. The fixture child's payload holds names and fields, and the restore builds each
    entry from the module's current class.'''
    import dataclasses
    import pickle

    from stage9_guard_fixture_child import dumps_registries, restore_registries

    from embedding_data import ipums_references

    current = ipums_references.Reference
    stale = dataclasses.make_dataclass(
        'Reference', [(field.name, field.type) for field in dataclasses.fields(current)],
        frozen=True)
    stale.__module__ = current.__module__
    expected = {kind: dataclasses.asdict(reference)
                for kind, reference in ipums_references.REGISTRY.items()}
    state = {('embedding_data.ipums_references', 'REGISTRY'):
             {kind: stale(**fields) for kind, fields in expected.items()}}
    with pytest.raises(pickle.PicklingError):
        pickle.dumps(state)
    state_pickle = tmp_path / 'registries.pickle'
    state_pickle.write_bytes(dumps_registries(state))
    monkeypatch.setattr(ipums_references, 'REGISTRY', ipums_references.REGISTRY)
    restore_registries(state_pickle)
    restored = ipums_references.REGISTRY
    assert {type(reference) for reference in restored.values()} == {current}
    assert {kind: dataclasses.asdict(reference) for kind, reference in restored.items()} == (
        expected)


def dry_build_options(seeded, run_id):
    request = seeded.request
    return [run_id, '--data-dir', str(seeded.data_dir), '--mapping-run', 'mapping',
            '--mapping-outputs-sha256', seeded.mapping_pin,
            '--codes-run', request.codes_run,
            '--codes-outputs-sha256', request.codes_outputs_sha256,
            '--geography-run', request.geography_run,
            '--geography-outputs-sha256', request.geography_outputs_sha256,
            '--ipums-run', request.ipums_run,
            '--ipums-outputs-sha256', request.ipums_outputs_sha256,
            '--ipums-references-sha256', request.ipums_references_receipt_sha256]


def dry_verify_options(seeded, run_id, pin):
    return [run_id, '--data-dir', str(seeded.data_dir), '--mapping-run', 'mapping',
            '--mapping-outputs-sha256', seeded.mapping_pin, '--outputs-sha256', pin]


def dry_free(seeded, data):
    '''A `free_bytes` probe: `data` (a value or a callable) on the data root, 1 TiB on temp.'''
    def free(path):
        if Path(path) == seeded.data_dir:
            return data() if callable(data) else data
        if Path(path) == TEMP:
            return TiB
        raise AssertionError('free space asked for an unwatched path')
    return free


def supervise_dry(seeded, command, options, *, limits=None, data=TiB, footprint=None,
                  clock=None):
    '''Supervise the fixture child on the seeded root, and kill what is left of it afterwards.'''
    control = guard.control_directory(seeded.data_dir, options[0], command)
    try:
        with time_limit(DRY_RUN_TIME_LIMIT):
            return guard.supervise(
                command, options, data_dir=seeded.data_dir, repository=seeded.repository,
                limits=limits or guard.Limits(**DRY_LIMITS),
                probes=guard.Probes(footprint or guard.phys_footprint, dry_free(seeded, data),
                                    clock or time.monotonic),
                child_prefix=[sys.executable, FIXTURE_CHILD, str(seeded.state_pickle)],
                token=guard.TEST_TOKEN)
    finally:
        kill_children_of(control)


def scratch_files(seeded, run_id):
    '''The regular files under the run's `<run>-scratch-*` directories, relative to targets.'''
    found = []
    for top in seeded.targets.glob(run_id + '-scratch-*'):
        for current, _, names in os.walk(top):
            found += [Path(current, name).relative_to(seeded.targets).as_posix()
                      for name in names if Path(current, name).is_file()]
    return sorted(found)


class ScratchTrigger:
    '''Turns on once the run's `.part` has existed for `TRIGGER_SECONDS` and its scratch holds a
    regular file, and stays on.

    The build makes `.part` and its scratch first, and its input evidence then writes the
    decompressed raw CSV into the scratch: the scratch that r1 left behind. At `.part` plus
    `TRIGGER_SECONDS` alone, the stop landed in input selection with an empty scratch. `files`
    keeps what the trigger saw. A clean stop removes both paths again, and the latch keeps the
    forced value from turning back.
    '''

    def __init__(self, seeded, run_id):
        self.seeded, self.run_id = seeded, run_id
        self.part = seeded.targets / (run_id + '.part')
        self.seen, self.on, self.files = None, False, []

    def __call__(self):
        if not self.on:
            if self.seen is None:
                if self.part.exists():
                    self.seen = time.monotonic()
            elif time.monotonic() - self.seen >= TRIGGER_SECONDS:
                self.files = scratch_files(self.seeded, self.run_id)
                self.on = bool(self.files)
        return self.on


def forced_stop(seeded, run_id, stop):
    '''Build `run_id` with one probe flipped past its limit once the trigger turns on.

    The footprint probe runs every tick, so it polls the trigger for every stop: the disk
    probes and the deadline check run only at disk samples. Returns the result and the trigger.
    '''
    trigger = ScratchTrigger(seeded, run_id)

    def footprint(pid):
        return 25 * GiB if trigger() and stop == 'footprint' else guard.phys_footprint(pid)

    forced = {
        'disk_soft': {'limits': FORCED_LIMITS | DISK_FLOORS,
                      'data': gated(trigger, TiB, 40 * GiB)},
        'disk_hard': {'limits': FORCED_LIMITS | DISK_FLOORS,
                      'data': gated(trigger, TiB, 10 * GiB)},
        'deadline': {'limits': FORCED_LIMITS, 'clock': jumping_clock(trigger, 49 * 3600)},
        'footprint': {'limits': FORCED_LIMITS},
    }[stop]
    result = supervise_dry(seeded, 'build', dry_build_options(seeded, run_id),
                           limits=guard.Limits(**forced.pop('limits')), footprint=footprint,
                           **forced)
    return result, trigger


def assert_post_checks(seeded, run_id):
    '''The raw manifest starts with its bytes from the run's `launch.json`, and r1 to r3 hold.'''
    checks = guard.post_checks(run_id, seeded.data_dir)
    assert checks['prefix_equal'] and not checks['names_written_path']
    assert checks['preserved_equal']


def stopped_inside_the_build(result):
    return any(guard.PACKAGE_PATH_PART in frame['file'] for frame in result['failure']['frames'])


def test_dry_run_guarded_build_and_verify(seeded):
    run_id = 'dry_r1'
    run_dir = seeded.targets / run_id
    built = supervise_dry(seeded, 'build', dry_build_options(seeded, run_id))
    assert built['ok'] is True and built['bundle']['files'] == 11
    assert built['outputs_sha256'] == sha256_of(run_dir / 'outputs.json')
    assert built['peak_footprint_bytes'] > 0 and built['max_rss_bytes'] > 0
    assert (built['stop_reason'], built['signal'], built['failure']) == (None, None, None)
    assert {path.name for path in seeded.targets.glob(run_id + '*')} == {run_id}
    checked = supervise_dry(seeded, 'verify',
                            dry_verify_options(seeded, run_id, built['outputs_sha256']))
    assert checked['ok'] is True and checked['verify_status'] == 'verified'
    assert_post_checks(seeded, run_id)


@pytest.mark.parametrize('stop', ['disk_soft', 'deadline'])
def test_dry_run_soft_stop_leaves_no_scratch(seeded, stop):
    run_id = 'dry_soft_' + stop
    result, trigger = forced_stop(seeded, run_id, stop)
    assert trigger.files   # the stop landed with the scratch populated
    assert result['stop_reason'] == stop and result['signal'] is None
    assert (result['exit_status'], result['kill_reason']) == (2, None)
    assert result['failure']['class'].endswith('GuardStop')
    assert stopped_inside_the_build(result)
    assert not list(seeded.targets.glob(run_id + '*'))   # no final, .part or -scratch-*
    assert result['last_phase']['innermost_embedding_data'] is not None
    assert_post_checks(seeded, run_id)


@pytest.mark.parametrize('stop', ['footprint', 'disk_hard'])
def test_dry_run_hard_stop_leaves_only_sigkill_paths(seeded, stop):
    run_id = 'dry_hard_' + stop
    result, trigger = forced_stop(seeded, run_id, stop)
    assert trigger.files   # the stop landed with the scratch populated
    assert result['signal'] == signal.SIGKILL and result['stop_reason'] == stop
    assert (result['kill_reason'], result['escalated'], result['failure']) == (stop, False, None)
    names = {path.name for path in seeded.targets.glob(run_id + '*')}
    scratch = {name for name in names if name.startswith(run_id + '-scratch-')}
    assert names == {run_id + '.part'} | scratch and len(scratch) == 1
    assert scratch_files(seeded, run_id)   # the killed build's scratch keeps its files
    assert not (seeded.targets / run_id).exists()
    assert result['last_phase']['innermost_embedding_data'] is not None
    assert_post_checks(seeded, run_id)
