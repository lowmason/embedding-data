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

The child part runs one operation as `stage9_guard.py child TOKEN COMMAND RUN_ID OPTIONS...`:

- `child_argv` writes that command line, and `parse_child_argv` reads it back. The child's
  command line holds `CHILD_TOKEN`, so the Stage 9 `pgrep` pattern finds it.
- `install_stop_handler` turns the first SIGTERM into `GuardStop`, a `BaseException`, so the
  build's own `try` and `TemporaryDirectory` remove its scratch and staging. Later signals
  cannot interrupt that cleanup.
- `install_quiet_hooks` keeps exception and warning messages, which can hold raw delivered
  values, out of stderr. `failure_record` keeps an exception's class, errno and frames.
- `start_parent_watch` stops the child cleanly when its supervisor dies.
- `parse_operation` makes the call that the `acs_targets build` or `verify` command makes.
- `run_child` puts these together, in the order its docstring gives.

`embedding_data`, and with it Polars, is imported only inside `run_child`, after the worktree
check.

The supervisor part runs `stage9_guard.py build RUN_ID OPTIONS...` and `verify RUN_ID
OPTIONS...`, with the `acs_targets` command's own options:

- `Limits` holds the stop rules, the launch floor and the sampling intervals, and `Probes` the
  footprint, free-space and clock functions, so that tests can force every stop.
- `preflight` refuses a run that may not start, and writes nothing. `--preflight-only` prints
  its report.
- `supervise` writes the control directory `control_directory` names, starts the child from
  the repository's `.venv/bin/python` with `RUN_PROFILE` in its environment, samples it, stops
  it by the rules, reaps it and writes `result.json`. It never deletes a file.
- `post_checks` (`stage9_guard.py post-checks RUN_ID --data-dir D`) checks the raw manifest
  prefix and the r1 to r3 inventory that the build recorded at launch.

One limit: the child's quiet hooks keep Python's own messages out of stderr, but a native
(Rust or Polars) panic writes to file descriptor 2 directly. So `child.stderr` in the control
directory is not scrubbed, and a reader checks it before sharing it.
'''

import argparse
import ctypes
import ctypes.util
import faulthandler
import functools
import hashlib
import importlib
import json
import math
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import warnings
from collections.abc import Callable
from dataclasses import asdict, dataclass, fields
from datetime import UTC, datetime
from pathlib import Path
from typing import NamedTuple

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


# The guarded child: command line.

CHILD_TOKEN = 'embedding_data.acs_targets'
TEST_TOKEN = 'stage9_guard_test_child'
PGREP_PATTERN = r'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'
GUARD_OPTIONS = ('--control-dir', '--repository', '--parent-pid', '--phase-interval')
FAILURE_LINE = 'ACS target validation failed.'
FAILURE_FILE = 'failure.json'
PHASE_LOG = 'phase.log'
PHASE_JOIN_SECONDS = 10.0
WATCH_INTERVAL = 5.0


class GuardStop(BaseException):
    '''The guard stopped the child. Not an `Exception`, so no `except Exception` keeps it.'''


class DirtyWorktree(Exception):
    '''The executing worktree has changes, so the run would not match its commit.'''


class WrongChildToken(Exception):
    '''The child's command line does not carry the token this entry point expects.'''


class ChildOptionError(Exception):
    '''The child's command line or the operation's options do not parse.'''


class ChildArgv(NamedTuple):
    token: str
    command: str
    options: list[str]
    control_dir: Path
    repository: Path
    parent_pid: int
    phase_interval: float


def child_argv(prefix: list[str], command: str, options: list[str], *, control_dir: Path,
               repository: Path, parent_pid: int, phase_interval: float,
               token: str = CHILD_TOKEN) -> list[str]:
    '''Write the child's command line: `prefix`, `child`, the token, the operation, then
    the guard's own four options, always last and in the order of `GUARD_OPTIONS`.'''
    values = (control_dir, repository, parent_pid, phase_interval)
    guard_options = [part for option, value in zip(GUARD_OPTIONS, values)
                     for part in (option, str(value))]
    return [*prefix, 'child', token, command, *options, *guard_options]


def parse_child_argv(argv: list[str]) -> ChildArgv:
    '''Read back what `child_argv` wrote after `child`.

    The guard's four options must be the last eight items, in their fixed order, so no
    option of the operation is ever read as one of them.
    '''
    count = 2 * len(GUARD_OPTIONS)
    if len(argv) < 2 + count or tuple(argv[-count::2]) != GUARD_OPTIONS:
        raise ChildOptionError('malformed child command line')
    control_dir, repository, parent_pid, phase_interval = argv[-count + 1::2]
    try:
        return ChildArgv(argv[0], argv[1], list(argv[2:-count]), Path(control_dir),
                         Path(repository), int(parent_pid), float(phase_interval))
    except ValueError:
        raise ChildOptionError('malformed child option value') from None


# The guarded child: stops, hooks and the parent watch.

def install_stop_handler() -> None:
    '''Raise `GuardStop` on the first SIGTERM and ignore every later one.

    The handler ignores SIGTERM before it raises, so a second SIGTERM, from the parent watch or
    the supervisor, cannot interrupt the cleanup that the first one started. A second SIGTERM
    that is already pending when the handler runs finds the stop raised and returns. SIGINT and
    SIGHUP are ignored from the start: a Ctrl-C or a closed terminal reaches the supervisor, and
    the parent watch turns the supervisor's death into a clean SIGTERM.
    '''
    raised = False

    def stop(signum, frame):
        nonlocal raised
        if raised:
            return
        raised = True
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
        raise GuardStop()

    for number in (signal.SIGINT, signal.SIGHUP):
        signal.signal(number, signal.SIG_IGN)
    signal.signal(signal.SIGTERM, stop)


def _class_name(cls) -> str:
    return f'{getattr(cls, "__module__", "?")}.{getattr(cls, "__qualname__", "?")}'


def _write_stderr(text: str) -> None:
    '''Write to stderr and never raise: a failing hook would fall back to the default print.'''
    try:
        sys.stderr.write(text)
        sys.stderr.flush()
    except Exception:
        pass


def install_quiet_hooks() -> None:
    '''Replace the four default printers that would show an exception's or warning's message.

    `sys.excepthook`, `threading.excepthook` and `sys.unraisablehook` write one line with the
    exception's class. `warnings.showwarning` writes the category, file and line number. None
    writes a message, an argument or a source line.
    '''
    def excepthook(exc_type, value, tb):
        _write_stderr(f'uncaught exception: {_class_name(exc_type)}\n')

    def thread_excepthook(args):
        if args.exc_type is not SystemExit:
            _write_stderr(f'thread exception: {_class_name(args.exc_type)}\n')

    def unraisablehook(args):
        _write_stderr(f'unraisable exception: {_class_name(args.exc_type)}\n')

    def showwarning(message, category, filename, lineno, file=None, line=None):
        _write_stderr(f'warning: {_class_name(category)} at {filename}:{lineno}\n')

    sys.excepthook = excepthook
    threading.excepthook = thread_excepthook
    sys.unraisablehook = unraisablehook
    warnings.showwarning = showwarning


def start_parent_watch(parent_pid: int, interval: float = WATCH_INTERVAL) -> threading.Thread:
    '''Send SIGTERM to this process once its parent is no longer `parent_pid`.

    A dead supervisor leaves the child to launchd, which changes its parent pid. The watch looks
    at once and then every `interval` seconds, sends one SIGTERM, and ends.
    '''
    def watch():
        while os.getppid() == parent_pid:
            time.sleep(interval)
        os.kill(os.getpid(), signal.SIGTERM)

    thread = threading.Thread(target=watch, name='stage9-parent-watch', daemon=True)
    thread.start()
    return thread


def _start_phase_dumps(phase_log: Path, interval: float) -> Callable[[], None]:
    '''Dump every thread's frames into `phase_log` on a fatal error and every `interval` seconds.

    Fatal errors go through `faulthandler.enable`, which keeps its own reference to the open
    file. The periodic dumps come from a daemon thread that calls `faulthandler.dump_traceback`
    while it holds the GIL, so every other thread's frames stand still while they are read. Not
    `faulthandler.dump_traceback_later`: its watchdog thread reads the frames without the GIL,
    and a dump that races with running Python code can spin in `dump_frame` for good. That
    also blocks `cancel_dump_traceback_later` and interpreter shutdown (measured on 3.14.0
    during the Polars import). A GIL-holding dump waits while the main thread holds the GIL in a
    long C call. Polars releases the GIL in `collect` and its sinks.

    Each dump starts with a `Phase dump after N s` line. The returned function stops the dumps
    and waits for a dump in progress, so no dump lands after the run.
    '''
    stream = phase_log.open('a', encoding='utf-8')
    faulthandler.enable(file=stream)
    stop = threading.Event()
    started = time.monotonic()

    def dump():
        while not stop.wait(interval):
            try:
                stream.write(f'Phase dump after {time.monotonic() - started:.1f} s\n')
                stream.flush()
                faulthandler.dump_traceback(file=stream, all_threads=True)
            except Exception:
                pass

    thread = threading.Thread(target=dump, name='stage9-phase-dump', daemon=True)
    thread.start()

    def finish():
        stop.set()
        thread.join(PHASE_JOIN_SECONDS)

    return finish


# The guarded child: the failure record.

def failure_record(error: BaseException) -> dict:
    '''Describe `error` without any message text.

    `class` and each `chain` entry are `module.QualName`. `chain` follows `__cause__`, or else
    `__context__` unless `__suppress_context__` is set, as a traceback would, and stops at a
    cycle. `errno` is the integer errno of an `OSError`, otherwise `None`. `frames` come from
    `traceback.extract_tb`, outermost first, with only file, line and function. The record never
    reads `str(error)`, `repr(error)`, `args` or a source line.
    '''
    code = error.errno if isinstance(error, OSError) else None
    chain, seen, current = [], {id(error)}, error
    while True:
        current = (current.__cause__ if current.__cause__ is not None
                   else None if current.__suppress_context__ else current.__context__)
        if current is None or id(current) in seen:
            break
        seen.add(id(current))
        chain.append(_class_name(type(current)))
    return {
        'class': _class_name(type(error)),
        'errno': code if type(code) is int else None,
        'frames': [{'file': frame.filename, 'line': frame.lineno, 'function': frame.name}
                   for frame in traceback.extract_tb(error.__traceback__)],
        'chain': chain,
    }


def write_failure(control_dir: Path, error: BaseException) -> None:
    '''Write `failure_record(error)` to `<control_dir>/failure.json`, and never raise.

    A full disk can make this write fail too. The fixed failure line and exit status 2 still
    report the failure.
    '''
    try:
        encoded = json.dumps(failure_record(error), sort_keys=True, allow_nan=False)
        (control_dir / FAILURE_FILE).write_text(encoded + '\n', encoding='utf-8')
    except Exception:
        pass


# The guarded child: the operation.

BUILD_OPTIONS = (
    '--data-dir', '--mapping-run', '--mapping-outputs-sha256', '--codes-run',
    '--codes-outputs-sha256', '--geography-run', '--geography-outputs-sha256', '--ipums-run',
    '--ipums-outputs-sha256', '--ipums-references-sha256',
)
VERIFY_OPTIONS = ('--data-dir', '--mapping-run', '--mapping-outputs-sha256', '--outputs-sha256')
OPERATION_OPTIONS = {'build': BUILD_OPTIONS, 'verify': VERIFY_OPTIONS}


class _QuietParser(argparse.ArgumentParser):
    '''Refuse bad options with `ChildOptionError` and never print usage or option values.'''

    def error(self, message):
        raise ChildOptionError('the operation options do not parse')


def operation_parser(command: str) -> argparse.ArgumentParser:
    '''The arguments of the `acs_targets` command `command`, every one required.

    Like click, the parser matches option names exactly, never by abbreviation.
    '''
    if command not in OPERATION_OPTIONS:
        raise ChildOptionError('unknown operation')
    parser = _QuietParser(prog='stage9_guard.py child TOKEN ' + command, add_help=False,
                          allow_abbrev=False)
    parser.add_argument('run_id')
    for option in OPERATION_OPTIONS[command]:
        parser.add_argument(option, required=True, type=Path if option == '--data-dir' else str)
    return parser


def parse_operation(command: str, options: list[str]) -> Callable[[], dict]:
    '''Return a closure that makes the call the `acs_targets` command makes.

    `build` calls `acs_target_bundle.build` as `acs_targets.py:46` does, and `verify` calls
    `verify_bundle` on `run_directory` as `acs_targets.py:55` does. The closure imports
    `embedding_data` when it runs, not here.
    '''
    arguments = operation_parser(command).parse_args(options)

    def build() -> dict:
        from embedding_data import acs_target_bundle as bundle
        from embedding_data.acs_mapping_contract import SelectionRequest
        request = SelectionRequest(arguments.codes_run, arguments.codes_outputs_sha256,
                                   arguments.geography_run, arguments.geography_outputs_sha256,
                                   arguments.ipums_run, arguments.ipums_outputs_sha256,
                                   arguments.ipums_references_sha256)
        return bundle.build(arguments.data_dir, arguments.run_id, arguments.mapping_run,
                            expected_mapping_outputs_sha256=arguments.mapping_outputs_sha256,
                            request=request)

    def verify() -> dict:
        from embedding_data import acs_target_bundle as bundle
        return bundle.verify_bundle(
            bundle.run_directory(arguments.data_dir, arguments.run_id), arguments.data_dir,
            expected_outputs_sha256=arguments.outputs_sha256, mapping_run=arguments.mapping_run,
            expected_mapping_outputs_sha256=arguments.mapping_outputs_sha256)

    return build if command == 'build' else verify


# The guarded child: the engine and the entry points.

def guarded_main(argv: list[str], body: Callable[[ChildArgv], str | None], *,
                 watch_interval: float = WATCH_INTERVAL) -> int:
    '''Run `body` under the child's stop handler, hooks, parent watch and phase dumps.

    `argv` is everything after `child`. The handler and hooks come first, so a stop that
    arrives at any later point is clean. A text that `body` returns is printed to stdout, and
    the exit status is 0. Any `BaseException` writes `failure.json` to the control directory,
    if `argv` names one, prints only `FAILURE_LINE` to stderr, and gives exit status 2.
    '''
    control_dir = finish_dumps = None
    try:
        install_stop_handler()
        install_quiet_hooks()
        arguments = parse_child_argv(argv)
        control_dir = arguments.control_dir
        start_parent_watch(arguments.parent_pid, watch_interval)
        finish_dumps = _start_phase_dumps(control_dir / PHASE_LOG, arguments.phase_interval)
        response = body(arguments)
        if response is not None:
            print(response, flush=True)
    except BaseException as error:
        failure = error
    else:
        failure = None
    # The run has ended. A first stop that is pending now is consumed here, and the handler has
    # ignored SIGTERM before it raised, so nothing below can be interrupted.
    try:
        signal.signal(signal.SIGTERM, signal.SIG_IGN)
    except GuardStop:
        pass
    if finish_dumps is not None:
        finish_dumps()
    if failure is None:
        return 0
    if control_dir is not None:
        write_failure(control_dir, failure)
    _write_stderr(FAILURE_LINE + '\n')
    return 2


def run_child(argv: list[str], *, expected_token: str) -> int:
    '''Run the operation that `argv`, everything after `child`, names.

    In order: the stop handler, the quiet hooks, the parent watch and the phase dumps into
    `<control_dir>/phase.log`; a refusal unless `argv[0]` is `expected_token`; the operation's
    options; `DirtyWorktree` unless `git status --porcelain` of the repository is empty; only
    then the import of `embedding_data`; and the operation. Its result is printed as sorted
    JSON with exit status 0. Any failure, a stop included, writes `failure.json`, prints only
    `FAILURE_LINE` and gives exit status 2.
    '''
    def checked_operation(arguments: ChildArgv) -> str:
        if arguments.token != expected_token:
            raise WrongChildToken('wrong child token')
        run = parse_operation(arguments.command, arguments.options)
        if git_state(arguments.repository)['porcelain']:
            raise DirtyWorktree('the executing worktree is not clean')
        importlib.import_module('embedding_data.acs_target_bundle')
        return json.dumps(run(), sort_keys=True, allow_nan=False)

    return guarded_main(argv, checked_operation)


def child_main(argv: list[str]) -> int:
    '''The production child entry point: `argv` must carry `CHILD_TOKEN`.'''
    return run_child(argv, expected_token=CHILD_TOKEN)


# The supervisor: profile, limits, probes and names.

RUN_PROFILE = {'POLARS_MAX_THREADS': '1', 'POLARS_IDEAL_MORSEL_SIZE': '8192'}
REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
VENV_PYTHON = '.venv/bin/python'
SCRIPT_PATH = 'scripts/stage9_guard.py'
MANIFEST_PATH = 'raw/manifest.jsonl'
RUN_ID_PATTERN = re.compile(r'[A-Za-z0-9][A-Za-z0-9_-]*')
CONTROL_SUFFIXES = {'build': '-guard', 'verify': '-verify-guard'}
BUNDLE_FILES = 11
LAUNCH_FILE = 'launch.json'
PRESERVED_FILE = 'preserved-before.json'
SAMPLES_FILE = 'samples.jsonl'
RESULT_FILE = 'result.json'
CHILD_STDOUT = 'child.stdout'
CHILD_STDERR = 'child.stderr'
INTERVALS = ('footprint_interval', 'disk_interval', 'phase_interval')


@dataclass(frozen=True)
class Limits:
    '''The stop rules of spec section 2, the launch floor and the sampling intervals.

    Every value is finite and not negative, and every interval is positive.
    '''

    footprint_bytes: int = 24 * GiB
    disk_soft_bytes: int = 50 * GiB
    disk_hard_bytes: int = 20 * GiB
    deadline_seconds: float = 48 * 3600
    grace_seconds: float = 2 * 3600
    launch_floor_bytes: int = 350 * GiB
    footprint_interval: float = 0.25
    disk_interval: float = 30.0
    phase_interval: float = 60.0

    def __post_init__(self):
        for item in fields(self):
            value = getattr(self, item.name)
            if not isinstance(value, (int, float)) or not math.isfinite(value) or value < 0:
                raise ValueError('a limit is not a finite, non-negative number')
            if item.name in INTERVALS and value == 0:
                raise ValueError('an interval is not positive')


@dataclass(frozen=True)
class Probes:
    '''What the supervisor measures, so that tests can force each stop.'''

    footprint: Callable[[int], int]
    free_bytes: Callable[[Path], int]
    clock: Callable[[], float]

    @classmethod
    def default(cls) -> 'Probes':
        return cls(phys_footprint, free_bytes, time.monotonic)


class GuardRefusal(Exception):
    '''The supervisor refused before it wrote anything. `reason` is a fixed text.'''

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def control_directory(data_dir: Path, run_id: str, command: str) -> Path:
    '''`<data>/derived/acs/target-controls/<run_id>-guard`, or `-verify-guard` for `verify`.'''
    if command not in CONTROL_SUFFIXES:
        raise GuardRefusal('unknown command')
    return Path(data_dir) / CONTROLS_PATH / (run_id + CONTROL_SUFFIXES[command])


def default_child_prefix(repository: Path) -> list[str]:
    '''The repository's own venv Python and guard script, never `uv run`.'''
    return [str(Path(repository) / VENV_PYTHON), str(Path(repository) / SCRIPT_PATH)]


def _temp_directory() -> Path:
    return Path(tempfile.gettempdir())


def _encode(value) -> bytes:
    return (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()


def _write_new(path: Path, data: bytes) -> None:
    with open(path, 'xb') as stream:
        stream.write(data)


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _reject_constant(name):
    raise ValueError('not a finite JSON number')


def _read_json(path: Path):
    '''The JSON value in `path`, or `None` if the file is missing or does not parse.'''
    try:
        return json.loads(path.read_text(encoding='utf-8'), parse_constant=_reject_constant)
    except (OSError, ValueError):
        return None


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, 'rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def _check_run_id(run_id) -> None:
    if not isinstance(run_id, str) or not RUN_ID_PATTERN.fullmatch(run_id):
        raise GuardRefusal('unsafe run ID')


# The supervisor: preflight.

def preflight(command: str, run_id: str, data_dir: Path, repository: Path, limits: Limits,
              probes: Probes, *, child_prefix: list[str] | None = None) -> dict:
    '''Check that the run may start, and write nothing.

    Refuses, in this order: an unknown command; a data root that is not a directory; a run ID
    outside `acs_target_bundle`'s safe pattern; a run ID that is, or starts with, one of
    `OLD_RUN_IDS`, because the preserved inventory would then count the new run's paths; for
    `build`, an existing run directory, `.part` or `<run_id>-scratch-*`; for `verify`, a
    missing run directory; an existing control directory; a missing raw manifest; a repository
    whose git state cannot be read or whose `git status --porcelain` is not empty; without
    `child_prefix`, a `<repository>/.venv/bin/python` that cannot run; and, for `build`, free
    data-volume bytes under `limits.launch_floor_bytes`. Free space is read through `probes`.
    '''
    data_dir, repository = Path(data_dir), Path(repository)
    if command not in CONTROL_SUFFIXES:
        raise GuardRefusal('unknown command')
    if not data_dir.is_dir():
        raise GuardRefusal('data directory missing')
    _check_run_id(run_id)
    if run_id.startswith(OLD_RUN_IDS):
        raise GuardRefusal('run ID of a preserved run')
    targets = data_dir / TARGETS_PATH
    if command == 'build':
        if os.path.lexists(targets / run_id):
            raise GuardRefusal('run directory exists')
        if os.path.lexists(targets / (run_id + '.part')):
            raise GuardRefusal('staging directory exists')
        names = os.listdir(targets) if targets.is_dir() else []
        if any(name.startswith(run_id + '-scratch-') for name in names):
            raise GuardRefusal('scratch directory exists')
    elif not os.path.lexists(targets / run_id):
        raise GuardRefusal('run directory missing')
    if os.path.lexists(control_directory(data_dir, run_id, command)):
        raise GuardRefusal('control directory exists')
    if not (data_dir / MANIFEST_PATH).is_file():
        raise GuardRefusal('raw manifest missing')
    try:
        git = git_state(repository)
    except (OSError, subprocess.CalledProcessError):
        raise GuardRefusal('git state unreadable') from None
    if git['porcelain']:
        raise GuardRefusal('worktree not clean')
    if child_prefix is None and not os.access(repository / VENV_PYTHON, os.X_OK):
        raise GuardRefusal('venv python missing')
    temp = _temp_directory()
    free = {'data': probes.free_bytes(data_dir), 'temp': probes.free_bytes(temp)}
    if command == 'build' and free['data'] < limits.launch_floor_bytes:
        raise GuardRefusal('below the launch floor')
    return {'free_bytes': free, 'volumes': watched_volumes(data_dir, temp), 'git': git}


# The supervisor: sampling and stops.

class Watched(NamedTuple):
    status: int
    usage: object
    ended: float
    stop_reason: str | None
    kill_reason: str | None
    escalated: bool
    peak_footprint: int | None
    disk_low: dict
    footprint_failures: int


# This many footprint probe errors in a row on a child that `wait4` has not reaped stop it,
# reason `footprint_probe`: without the probe, the footprint limit cannot hold.
FOOTPRINT_PROBE_LIMIT = 3


def _send(pid: int, number: int) -> None:
    try:
        os.kill(pid, number)
    except ProcessLookupError:
        pass


def _watch(pid: int, control: Path, data_dir: Path, temp: Path, limits: Limits,
           probes: Probes, started: float) -> Watched:
    '''Sample, stop and reap the child `pid`. Never deletes anything.

    Each tick reaps with `os.wait4(pid, os.WNOHANG)` first, then samples the footprint: at or
    above `footprint_bytes` it sends SIGKILL at once. At the first tick and then once each
    `disk_interval` it samples both volumes, appends one line to `samples.jsonl`, and checks,
    in order: the lower free value under `disk_hard_bytes` (SIGKILL), under `disk_soft_bytes`
    (SIGTERM), and the elapsed time at or past `deadline_seconds` (SIGTERM). Only the first
    SIGTERM is sent, and its reason stays the stop reason. Once `grace_seconds` have passed
    since it, SIGKILL follows. The footprint and hard-disk checks go on during the grace
    period. `kill_reason` names what caused a SIGKILL (`footprint`, `disk_hard` or `grace`),
    and `escalated` says that a SIGTERM came before it.

    A footprint probe that raises `OSError` counts as a failure. `FOOTPRINT_PROBE_LIMIT`
    failures in a row, with no SIGTERM sent yet, send SIGTERM with the stop reason
    `footprint_probe`, and the grace period follows as for any SIGTERM. A success resets the
    run. A failure right after the child exits is reaped on the next tick. Known limit: after
    a `footprint_probe` stop the footprint probe is failing, so the footprint limit cannot
    act during the grace period. Only the hard-disk floor and the grace SIGKILL hold.
    '''
    stop_reason = kill_reason = term_at = peak = None
    killed = escalated = False
    window = last = failures = in_a_row = 0
    low = {'data': None, 'temp': None}
    next_disk = started

    def kill(reason):
        nonlocal killed, kill_reason, escalated, stop_reason
        _send(pid, signal.SIGKILL)
        killed, kill_reason = True, reason
        escalated = term_at is not None
        stop_reason = stop_reason or reason

    with open(control / SAMPLES_FILE, 'x', encoding='utf-8') as samples:
        while True:
            reaped, status, usage = os.wait4(pid, os.WNOHANG)
            if reaped:
                return Watched(status, usage, probes.clock(), stop_reason, kill_reason,
                               escalated, peak, low, failures)
            try:
                footprint = probes.footprint(pid)
            except OSError:
                footprint = None
                failures, in_a_row = failures + 1, in_a_row + 1
            else:
                in_a_row = 0
            now = probes.clock()
            if footprint is not None:
                last, window = footprint, max(window, footprint)
                peak = footprint if peak is None else max(peak, footprint)
                if not killed and footprint >= limits.footprint_bytes:
                    kill('footprint')
            elif not killed and term_at is None and in_a_row >= FOOTPRINT_PROBE_LIMIT:
                stop_reason = 'footprint_probe'
                _send(pid, signal.SIGTERM)
                term_at = now
            if now >= next_disk:
                free = {'data': probes.free_bytes(data_dir), 'temp': probes.free_bytes(temp)}
                for key, value in free.items():
                    low[key] = value if low[key] is None else min(low[key], value)
                line = {'t': now - started, 'footprint_max': window, 'footprint_last': last,
                        'free': free}
                samples.write(json.dumps(line, sort_keys=True) + '\n')
                samples.flush()
                window, next_disk = 0, now + limits.disk_interval
                lowest = min(free.values())
                if not killed and lowest < limits.disk_hard_bytes:
                    kill('disk_hard')
                elif not killed and term_at is None:
                    if lowest < limits.disk_soft_bytes:
                        stop_reason = 'disk_soft'
                    elif now - started >= limits.deadline_seconds:
                        stop_reason = 'deadline'
                    if stop_reason is not None:
                        _send(pid, signal.SIGTERM)
                        term_at = now
            if not killed and term_at is not None and now - term_at >= limits.grace_seconds:
                kill('grace')
            time.sleep(limits.footprint_interval)


# The supervisor: one guarded run.

def supervise(command: str, options: list[str], *, data_dir: Path, repository: Path,
              limits: Limits = Limits(), probes: Probes | None = None,
              child_prefix: list[str] | None = None, token: str = CHILD_TOKEN) -> dict:
    '''Run one guarded `build` or `verify` and return its result.

    `options` are the `acs_targets` command's arguments, the run ID first; their `--data-dir`
    must name `data_dir`. After `preflight`, the supervisor creates the control directory,
    writes `preserved-before.json` (build only) and `launch.json`, and only then starts the
    child, with `RUN_PROFILE` added to its environment and its stdout and stderr in
    `child.stdout` and `child.stderr`. It samples and stops the child as `_watch` says, then
    writes `result.json` under a temporary name and renames it into place. The supervisor's
    own SHA-256 of `<run>/outputs.json` is the build's pin, not the child's answer. If the
    supervisor itself fails while the child runs, it sends the child SIGTERM, a clean stop.
    '''
    probes = Probes.default() if probes is None else probes
    data_dir, repository = Path(data_dir), Path(repository)
    if command not in CONTROL_SUFFIXES:
        raise GuardRefusal('unknown command')
    try:
        arguments = operation_parser(command).parse_args(options)
    except ChildOptionError:
        raise GuardRefusal('options do not parse') from None
    if os.path.realpath(arguments.data_dir) != os.path.realpath(data_dir):
        raise GuardRefusal('options name another data directory')
    run_id = arguments.run_id
    checked = preflight(command, run_id, data_dir, repository, limits, probes,
                        child_prefix=child_prefix)
    prefix = default_child_prefix(repository) if child_prefix is None else list(child_prefix)
    control = control_directory(data_dir, run_id, command)
    control.parent.mkdir(parents=True, exist_ok=True)
    try:
        control.mkdir()
    except FileExistsError:
        raise GuardRefusal('control directory exists') from None
    preserved_sha256 = None
    if command == 'build':
        preserved = _encode(preserved_inventory(data_dir))
        _write_new(control / PRESERVED_FILE, preserved)
        preserved_sha256 = hashlib.sha256(preserved).hexdigest()
    argv = child_argv(prefix, command, list(options), control_dir=control,
                      repository=repository, parent_pid=os.getpid(),
                      phase_interval=limits.phase_interval, token=token)
    launch = {
        'manifest_prefix': manifest_prefix(data_dir / MANIFEST_PATH),
        'launch_git': checked['git'],
        'limits': asdict(limits),
        'profile': dict(RUN_PROFILE),
        'volumes': checked['volumes'],
        'argv': argv,
        'started_at': _now(),
    }
    _write_new(control / LAUNCH_FILE, _encode(launch))
    environment = {**os.environ, **RUN_PROFILE}
    with open(control / CHILD_STDOUT, 'xb') as stdout, open(control / CHILD_STDERR, 'xb') as err:
        process = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=stdout, stderr=err,
                                   env=environment)
    started = probes.clock()
    try:
        watched = _watch(process.pid, control, data_dir, _temp_directory(), limits, probes,
                         started)
    except BaseException:
        _send(process.pid, signal.SIGTERM)
        raise
    # Popen never reaped the child, so tell it, or its cleanup would wait on a reused pid.
    process.returncode = os.waitstatus_to_exitcode(watched.status)
    result = _result(command, run_id, data_dir, repository, prefix, limits, checked, launch,
                     watched, started, control, preserved_sha256)
    partial = control / (RESULT_FILE + '.part')
    _write_new(partial, _encode(result))
    os.rename(partial, control / RESULT_FILE)
    return result


def _result(command, run_id, data_dir, repository, prefix, limits, checked, launch, watched,
            started, control, preserved_sha256) -> dict:
    status = watched.status
    exit_status = os.WEXITSTATUS(status) if os.WIFEXITED(status) else None
    try:
        exit_git = git_state(repository)
    except (OSError, subprocess.CalledProcessError):
        exit_git = None
    response = _read_json(control / CHILD_STDOUT)
    answer = response if isinstance(response, dict) else {}
    result = {
        'command': command,
        'run_id': run_id,
        'data_dir': os.path.abspath(data_dir),
        'repository': os.path.abspath(repository),
        'launch_git': checked['git'],
        'exit_git': exit_git,
        'python': prefix[0],
        'profile': dict(RUN_PROFILE),
        'limits': asdict(limits),
        'volumes': checked['volumes'],
        'started_at': launch['started_at'],
        'ended_at': _now(),
        'wall_seconds': watched.ended - started,
        'max_rss_bytes': watched.usage.ru_maxrss,
        'peak_footprint_bytes': watched.peak_footprint,
        'disk_low_bytes': watched.disk_low,
        'exit_status': exit_status,
        'signal': os.WTERMSIG(status) if os.WIFSIGNALED(status) else None,
        'stop_reason': watched.stop_reason,
        'kill_reason': watched.kill_reason,
        'escalated': watched.escalated,
        'footprint_probe_failures': watched.footprint_failures,
        'last_phase': last_phase(control / PHASE_LOG),
        'failure': _read_json(control / FAILURE_FILE),
        'manifest_prefix': launch['manifest_prefix'],
        'preserved_inventory_sha256': preserved_sha256,
        'response': response,
        'outputs_sha256': None,
        'bundle': None,
        'verify_status': None,
    }
    if command == 'build':
        run_dir = Path(data_dir) / TARGETS_PATH / run_id
        outputs = run_dir / 'outputs.json'
        if outputs.is_file() and not outputs.is_symlink():
            result['outputs_sha256'] = _sha256_file(outputs)
        if run_dir.is_dir() and not run_dir.is_symlink():
            result['bundle'] = bundle_size(run_dir)
        ok = (exit_status == 0 and result['bundle'] is not None
              and result['bundle']['files'] == BUNDLE_FILES
              and result['outputs_sha256'] is not None
              and answer.get('outputs_sha256') == result['outputs_sha256'])
    else:
        result['verify_status'] = answer.get('status')
        ok = exit_status == 0 and result['verify_status'] == 'verified'
    result['ok'] = ok
    return result


# The supervisor: post-checks.

def post_checks(run_id: str, data_dir: Path) -> dict:
    '''Check the raw manifest and the r1 to r3 paths after a guarded build, and write nothing.

    The manifest prefix comes from the build control's `launch.json`, taken before the child
    started, and the inventory from its `preserved-before.json`. The paths the run wrote are
    its targets prefix, which also covers its `.part` and `-scratch-*`, and its two control
    directories. Manifest entry paths are relative to `raw/`, so a match is a structural
    check, not an observed protection.
    '''
    _check_run_id(run_id)
    data_dir = Path(data_dir)
    control = control_directory(data_dir, run_id, 'build')
    launch = _read_json(control / LAUNCH_FILE)
    before = _read_json(control / PRESERVED_FILE)
    if not isinstance(launch, dict) or not isinstance(before, dict):
        raise GuardRefusal('build control unreadable')
    written = [f'{TARGETS_PATH}/{run_id}',
               f'{CONTROLS_PATH}/{run_id}{CONTROL_SUFFIXES["build"]}',
               f'{CONTROLS_PATH}/{run_id}{CONTROL_SUFFIXES["verify"]}']
    try:
        checks = check_manifest_prefix(data_dir / MANIFEST_PATH, launch['manifest_prefix'],
                                       written)
    except (OSError, KeyError, TypeError):
        raise GuardRefusal('raw manifest unreadable') from None
    return {**checks, 'preserved_equal': preserved_inventory(data_dir) == before}


# The command line.

USAGE = ('usage: stage9_guard.py {build,verify} RUN_ID OPTION... [--repository DIR] '
         '[--preflight-only] [--LIMIT VALUE]...\n'
         '       stage9_guard.py post-checks RUN_ID --data-dir DIR\n'
         '       stage9_guard.py child TOKEN {build,verify} RUN_ID OPTION...\n')


class _RefusingParser(argparse.ArgumentParser):
    '''Refuse a bad command line with `GuardRefusal`, never with argparse's own message.'''

    def error(self, message):
        raise GuardRefusal('the command line does not parse')


def _limit_flag(name: str) -> str:
    return '--' + name.replace('_', '-')


def _supervise_command(command: str, argv: list[str], *, child_prefix, token, probes) -> int:
    parser = _RefusingParser(prog='stage9_guard.py ' + command, add_help=False,
                             allow_abbrev=False)
    parser.add_argument('run_id')
    for option in OPERATION_OPTIONS[command]:
        parser.add_argument(option, required=True)
    parser.add_argument('--repository', type=Path, default=REPOSITORY_ROOT)
    parser.add_argument('--preflight-only', action='store_true')
    for item in fields(Limits):
        parser.add_argument(_limit_flag(item.name), type=item.type, default=None)
    arguments = vars(parser.parse_args(argv))
    options = [arguments['run_id']]
    for option in OPERATION_OPTIONS[command]:
        options += [option, arguments[option[2:].replace('-', '_')]]
    overrides = {item.name: arguments[item.name] for item in fields(Limits)
                 if arguments[item.name] is not None}
    try:
        limits = Limits(**overrides)
    except ValueError:
        raise GuardRefusal('limits are not valid') from None
    probes = Probes.default() if probes is None else probes
    data_dir = Path(arguments['data_dir'])
    if arguments['preflight_only']:
        report = preflight(command, arguments['run_id'], data_dir, arguments['repository'],
                           limits, probes, child_prefix=child_prefix)
        print(json.dumps(report, sort_keys=True, allow_nan=False), flush=True)
        return 0
    result = supervise(command, options, data_dir=data_dir, repository=arguments['repository'],
                       limits=limits, probes=probes, child_prefix=child_prefix, token=token)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result['ok'] else 1


def _post_checks_command(argv: list[str]) -> int:
    parser = _RefusingParser(prog='stage9_guard.py post-checks', add_help=False,
                             allow_abbrev=False)
    parser.add_argument('run_id')
    parser.add_argument('--data-dir', type=Path, required=True)
    arguments = parser.parse_args(argv)
    checks = post_checks(arguments.run_id, arguments.data_dir)
    print(json.dumps(checks, sort_keys=True), flush=True)
    passed = (checks['prefix_equal'] and not checks['names_written_path']
              and checks['preserved_equal'])
    return 0 if passed else 1


def main(argv: list[str], *, child_prefix: list[str] | None = None, token: str = CHILD_TOKEN,
         probes: Probes | None = None) -> int:
    '''Dispatch the script's command line, `argv` without the script name.

    `build` and `verify` supervise one run and print its result as one JSON line: exit 0 if it
    is `ok`, else 1. `post-checks` prints its checks: exit 0 if all three pass, else 1. A
    refusal prints `Stage 9 guard refused: <reason>` and gives exit 2. The keyword arguments
    are for tests: production always runs the defaults.
    '''
    if argv[:1] == ['child']:
        return child_main(argv[1:])
    try:
        if argv[:1] in (['build'], ['verify']):
            return _supervise_command(argv[0], argv[1:], child_prefix=child_prefix,
                                      token=token, probes=probes)
        if argv[:1] == ['post-checks']:
            return _post_checks_command(argv[1:])
    except GuardRefusal as refusal:
        _write_stderr(f'Stage 9 guard refused: {refusal.reason}\n')
        return 2
    _write_stderr(USAGE)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
