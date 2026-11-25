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
'''

import argparse
import ctypes
import ctypes.util
import faulthandler
import functools
import hashlib
import importlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import threading
import time
import traceback
import warnings
from collections.abc import Callable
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


USAGE = 'usage: stage9_guard.py child TOKEN {build,verify} RUN_ID OPTION...\n'


def main(argv: list[str]) -> int:
    '''Dispatch the script's command line, `argv` without the script name.'''
    if argv[:1] == ['child']:
        return child_main(argv[1:])
    _write_stderr(USAGE)
    return 2


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
