'''The Stage 9 guard (`scripts/stage9_guard.py`): measurement primitives.

Every data root, manifest, phase log and git repository is synthetic and lives under
`tmp_path`. No test reads the real host's free space: `free_bytes` runs against a fake
`os.statvfs`. The memory tests start short `python -c` children whose command lines match no
part of the Stage 9 `pgrep` pattern, and every child is killed in a `finally`. Git helpers drop
git's repository-local variables, because the commit hook runs these tests with
`GIT_INDEX_FILE` set to this worktree's index.
'''

import hashlib
import json
import os
import select
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = str(PROJECT_ROOT / 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import stage9_guard as guard  # noqa: E402

MiB = 1024 ** 2
NEW_RUN = 'stage9_acs_targets_20261124_r4'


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
