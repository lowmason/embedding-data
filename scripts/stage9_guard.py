'''Stage 9 guard: run one ACS target `build` or `verify` under supervision and measure it.

The guard runs the unchanged `acs_targets build` or `acs_targets verify` call in a child
process. A supervisor samples the child's physical footprint, the free space of the data and
temporary volumes and the wall clock, and stops the child when a limit is reached
(`specs/acs-targets-first-build.md`, section 2). The whole script uses the standard library
only, and the supervisor never imports Polars or `embedding_data`.

This part holds the measurement primitives:

- `phys_footprint`: the macOS physical footprint of a process, the metric the r2 and r3
  guards used.
- `free_bytes` and `watched_volumes`: free space and the two volumes the disk floors watch.
- `git_state`: `HEAD` and `git status --porcelain` of the executing worktree.
- `manifest_prefix` and `check_manifest_prefix`: the append-only raw manifest still starts
  with the bytes it had at launch, and no appended line names a path the run wrote.
- `preserved_inventory`: every path of the failed runs r1 to r3 and of their controls.
- `bundle_size`: the file count and exact byte sum of a published bundle.
- `last_phase`: the innermost `embedding_data` frame of the child's last `faulthandler` dump.

No primitive writes or deletes a file.
'''

import ctypes
import ctypes.util
import functools
import hashlib
import json
import os
import re
import stat
import subprocess
from pathlib import Path

GiB = 1024 ** 3

OLD_RUN_IDS: tuple[str, ...] = (
    'stage9_acs_targets_20261019_r1',
    'stage9_acs_targets_20261021_r2',
    'stage9_acs_targets_20261021_r3',
)
OLD_CONTROL_IDS: tuple[str, ...] = (
    'stage9_acceptance_20261019_r1',
    'stage9_acceptance_20261021_r2',
    'stage9_acceptance_20261021_r3',
)

TARGETS_PATH = 'derived/acs/targets'
CONTROLS_PATH = 'derived/acs/target-controls'
PACKAGE_PATH_PART = '/embedding_data/'


# Physical footprint.

RUSAGE_INFO_V2 = 2


class RusageInfoV2(ctypes.Structure):
    '''`struct rusage_info_v2` from the macOS SDK's `<sys/resource.h>`, field for field.'''

    _fields_ = [
        ('ri_uuid', ctypes.c_uint8 * 16),
        ('ri_user_time', ctypes.c_uint64),
        ('ri_system_time', ctypes.c_uint64),
        ('ri_pkg_idle_wkups', ctypes.c_uint64),
        ('ri_interrupt_wkups', ctypes.c_uint64),
        ('ri_pageins', ctypes.c_uint64),
        ('ri_wired_size', ctypes.c_uint64),
        ('ri_resident_size', ctypes.c_uint64),
        ('ri_phys_footprint', ctypes.c_uint64),
        ('ri_proc_start_abstime', ctypes.c_uint64),
        ('ri_proc_exit_abstime', ctypes.c_uint64),
        ('ri_child_user_time', ctypes.c_uint64),
        ('ri_child_system_time', ctypes.c_uint64),
        ('ri_child_pkg_idle_wkups', ctypes.c_uint64),
        ('ri_child_interrupt_wkups', ctypes.c_uint64),
        ('ri_child_pageins', ctypes.c_uint64),
        ('ri_child_elapsed_abstime', ctypes.c_uint64),
        ('ri_diskio_bytesread', ctypes.c_uint64),
        ('ri_diskio_byteswritten', ctypes.c_uint64),
    ]


@functools.cache
def _proc_pid_rusage():
    '''Load `proc_pid_rusage` from libproc once, with its C signature.'''
    library = ctypes.CDLL(ctypes.util.find_library('proc'), use_errno=True)
    function = library.proc_pid_rusage
    function.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.POINTER(RusageInfoV2)]
    function.restype = ctypes.c_int
    return function


def phys_footprint(pid: int) -> int:
    '''Return the physical footprint of process `pid` in bytes.

    This is `ri_phys_footprint` of `proc_pid_rusage(pid, RUSAGE_INFO_V2, ...)`, the figure that
    `footprint` and Activity Monitor show. It counts dirty and compressed memory, not clean
    file-backed pages. A pid with no process, such as a reaped child, raises
    `ProcessLookupError`. Any other failure raises the `OSError` subclass of its errno.
    '''
    info = RusageInfoV2()
    if _proc_pid_rusage()(pid, RUSAGE_INFO_V2, ctypes.byref(info)) != 0:
        error = ctypes.get_errno()
        raise OSError(error, os.strerror(error))
    return info.ri_phys_footprint


# Free disk and watched volumes.

def free_bytes(path: Path) -> int:
    '''Return the bytes that an unprivileged process can still write on the volume of `path`.'''
    status = os.statvfs(path)
    return status.f_bavail * status.f_frsize


def watched_volumes(data_dir: Path, temp_dir: Path) -> dict:
    '''Name the two paths that the disk floors watch, and say whether they share a device.

    `verify` re-derives every table under `tempfile.gettempdir()`, not under the data root,
    so the floors watch both. The paths are resolved, because a volume is a property of the
    resolved path.
    '''
    return {
        'data': os.path.realpath(data_dir),
        'temp': os.path.realpath(temp_dir),
        'same_device': os.stat(data_dir).st_dev == os.stat(temp_dir).st_dev,
    }


# Git state.

def _git_environment() -> dict[str, str]:
    '''Return the environment without git's repository-local variables.

    A git hook exports variables such as `GIT_DIR` and `GIT_INDEX_FILE`. Left in place, they
    make `git` read the hook's repository instead of the one named.
    '''
    local = subprocess.run(['git', 'rev-parse', '--local-env-vars'], check=True,
                           capture_output=True, text=True).stdout.split()
    return {key: value for key, value in os.environ.items() if key not in local}


def git_state(repository: Path) -> dict:
    '''Return `HEAD` and `git status --porcelain` of `repository`.

    Untracked files are listed whatever `status.showUntrackedFiles` says, so an untracked file
    always makes the worktree dirty. `--no-optional-locks` keeps `status` from rewriting the
    index of the executing worktree.
    '''
    environment = _git_environment()

    def git(*args: str) -> str:
        return subprocess.run(['git', '--no-optional-locks', *args], cwd=repository,
                              env=environment, check=True, capture_output=True,
                              text=True).stdout

    return {
        'head': git('rev-parse', 'HEAD').strip(),
        'porcelain': git('status', '--porcelain', '--untracked-files=normal'),
    }


# Raw manifest prefix.

def manifest_prefix(manifest: Path) -> dict:
    '''Record the raw manifest's length and SHA-256, to check its prefix later.'''
    data = manifest.read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def check_manifest_prefix(manifest: Path, prefix: dict, written: list[str]) -> dict:
    '''Check the append-only raw manifest against the prefix recorded at launch.

    Other sessions may append while the build runs, so the manifest must start with the
    recorded bytes, not equal them. `written` holds the data-root-relative path prefixes that
    this run wrote. An appended entry names one of them when its `path` starts with it. A line
    that is not a JSON object with a string `path`, such as a partial last line, names one when
    the prefix occurs anywhere in it.
    '''
    data = manifest.read_bytes()
    head, tail = data[:prefix['bytes']], data[prefix['bytes']:]
    lines = tail.decode('utf-8', errors='replace').split('\n')
    if lines[-1] == '':
        lines.pop()
    return {
        'prefix_equal': hashlib.sha256(head).hexdigest() == prefix['sha256'],
        'appended_lines': len(lines),
        'names_written_path': any(_names_written_path(line, written) for line in lines),
    }


def _names_written_path(line: str, written: list[str]) -> bool:
    try:
        entry = json.loads(line)
    except ValueError:
        entry = None
    path = entry.get('path') if isinstance(entry, dict) else None
    if isinstance(path, str):
        return path.startswith(tuple(written))
    return any(prefix in line for prefix in written)


# Preserved inventory and bundle size.

def _raise(error: OSError) -> None:
    raise error


def preserved_inventory(data_dir: Path) -> dict[str, int]:
    '''Size every path that the failed runs r1 to r3 and their acceptance controls left.

    Under `derived/acs/targets/` it takes each top entry whose name starts with a run ID in
    `OLD_RUN_IDS` (the `.part` and `-scratch-*` directories), and under
    `derived/acs/target-controls/` each top entry named in `OLD_CONTROL_IDS`. Keys are
    data-root-relative POSIX paths of files and directories, the top entries included, and
    values are `lstat` sizes. A symbolic link is sized itself and never followed. A missing
    root contributes nothing.
    '''
    selections = (
        (TARGETS_PATH, lambda name: name.startswith(OLD_RUN_IDS)),
        (CONTROLS_PATH, lambda name: name in OLD_CONTROL_IDS),
    )
    sizes = {}
    for root, selected in selections:
        try:
            names = os.listdir(data_dir / root)
        except FileNotFoundError:
            continue
        for name in filter(selected, names):
            _size_tree(data_dir, data_dir / root / name, sizes)
    return dict(sorted(sizes.items()))


def _size_tree(data_dir: Path, top: Path, sizes: dict[str, int]) -> None:
    status = top.lstat()
    sizes[top.relative_to(data_dir).as_posix()] = status.st_size
    if not stat.S_ISDIR(status.st_mode):
        return
    for current, directories, files in os.walk(top, onerror=_raise):
        for name in directories + files:
            path = Path(current, name)
            sizes[path.relative_to(data_dir).as_posix()] = path.lstat().st_size


def bundle_size(directory: Path) -> dict:
    '''Count the regular files under `directory` and sum their exact sizes in bytes.'''
    files = total = 0
    for current, _, names in os.walk(directory, onerror=_raise):
        for name in names:
            status = os.lstat(os.path.join(current, name))
            if stat.S_ISREG(status.st_mode):
                files += 1
                total += status.st_size
    return {'files': files, 'bytes': total}


# Last phase from the faulthandler log.

THREAD_HEADER = re.compile(
    r'(?:(?:Current thread|Thread) 0x[0-9a-fA-F]+.*|Stack) \(most recent call first\):')
FRAME_LINE = re.compile(r'  File "(?P<file>.*)", line (?P<line>\d+|\?\?\?) in (?P<function>.*)')


def last_phase(phase_log: Path) -> dict | None:
    '''Return the frames of the last thread block in a `faulthandler` log.

    A block starts at a Python thread header (`Thread 0x...`, `Current thread 0x...` or
    `Stack`) and holds that thread's `File` lines, innermost first. `faulthandler` writes the
    main thread last in each dump, so the last block is the main thread of the last dump. A
    fatal error's C stack section is not a block. `innermost_embedding_data` is the first frame
    of that block whose path contains `/embedding_data/`, or `None`. A log that is missing or
    holds no block gives `None`. An unknown line number (`???`) is `None`.
    '''
    try:
        text = phase_log.read_text(encoding='utf-8', errors='replace')
    except FileNotFoundError:
        return None
    blocks = []
    for line in text.splitlines():
        if THREAD_HEADER.fullmatch(line):
            blocks.append([])
        elif blocks and (match := FRAME_LINE.fullmatch(line)):
            number = match['line']
            blocks[-1].append({'file': match['file'],
                               'line': None if number == '???' else int(number),
                               'function': match['function']})
    if not blocks:
        return None
    frames = blocks[-1]
    innermost = next((frame for frame in frames if PACKAGE_PATH_PART in frame['file']), None)
    return {'frames': frames, 'innermost_embedding_data': innermost}
