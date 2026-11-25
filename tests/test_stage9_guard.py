'''The Stage 9 guard (`scripts/stage9_guard.py`): measurement primitives and the guarded child.

Every data root, manifest, phase log, control directory and git repository is synthetic and
lives under `tmp_path`. No test reads the real host's free space: `free_bytes` runs against a
fake `os.statvfs`. Git helpers drop git's repository-local variables, because the commit hook
runs these tests with `GIT_INDEX_FILE` set to this worktree's index.

Children: the memory tests start short `python -c` children, the child tests start the stand-ins
of `tests/stage9_guard_children.py` with `TEST_TOKEN`, and `run_child` runs only in a fresh
interpreter, because it installs process-wide signal handlers, hooks, `faulthandler` dumps and a
watch thread. Its spec travels in a file, so no token appears on its command line. Only
`test_live_child_command_line_is_visible` starts a child with `CHILD_TOKEN`, for one `ps` check,
and kills it at once. Every child is killed in a `finally`, and every wait has a time limit.
'''

import errno
import hashlib
import json
import os
import re
import select
import signal
import subprocess
import sys
import tempfile
import time
from collections import namedtuple
from contextlib import contextmanager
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

def build_options(data_dir):
    return ['r4', '--data-dir', str(data_dir), '--mapping-run', 'stage8_m',
            '--mapping-outputs-sha256', '1' * 64, '--codes-run', 'stage4_c',
            '--codes-outputs-sha256', '2' * 64, '--geography-run', 'stage5_g',
            '--geography-outputs-sha256', '3' * 64, '--ipums-run', 'stage7_i',
            '--ipums-outputs-sha256', '4' * 64, '--ipums-references-sha256', '5' * 64]


def verify_options(data_dir):
    return ['r4', '--data-dir', str(data_dir), '--mapping-run', 'stage8_m',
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
