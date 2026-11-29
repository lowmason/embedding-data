'''Stage 26 supervisor: run the sampled reconciliation's child under a footprint and a wall limit.

`supervise` starts the child, samples its physical footprint and the wall clock, and kills it
at a limit or on a stop signal. The footprint is `phys_footprint` of `scripts/stage9_guard.py`,
loaded as a sibling, which imports no `embedding_data` at module level. `StopSignals` turns a
stop signal that reaches the parent outside `supervise` into `Interrupted`, so the parent's
cleanup still runs. Nothing here writes a file. The file name holds `reconcile_stage9`, so the
host `pgrep` check of `CLAUDE.md` sees it.
'''

import importlib.util
import signal
import subprocess
import threading
import time
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


guard = sibling('stage9_guard')
phys_footprint = guard.phys_footprint
# This many footprint probe errors in a row on a live child stop it, as in `stage9_guard.py`:
# without the probe, the footprint limit cannot hold.
FOOTPRINT_PROBE_LIMIT = guard.FOOTPRINT_PROBE_LIMIT
STOP_SIGNALS = (signal.SIGINT, signal.SIGTERM, signal.SIGHUP)


class Outcome(NamedTuple):
    '''How the supervised child ended.

    `returncode` is its exit code, negative after a signal. `stop` is `memory_limit`,
    `footprint_probe`, `wall_limit`, `interrupted` or `None`. `wall_seconds` runs from its
    start to its reaping, and `max_footprint_bytes` is its largest sampled physical footprint.
    '''

    returncode: int | None
    stop: str | None
    wall_seconds: float
    max_footprint_bytes: int


class Interrupted(BaseException):
    '''A stop signal reached the parent outside `supervise`.'''


class StopSignals:
    '''The parent's handler: the first stop signal raises `Interrupted`, later ones are ignored.

    `disarm` ignores every later signal too, so the parent's outputs and cleanup run to the end.
    '''

    def __init__(self):
        self.armed = True

    def disarm(self) -> None:
        self.armed = False

    def __call__(self, number, frame) -> None:
        if self.armed:
            self.armed = False
            raise Interrupted(number)


@contextmanager
def stop_signals(handler: Callable) -> Iterator[None]:
    '''Handle SIGINT, SIGTERM and SIGHUP with `handler`, then restore the earlier handlers.

    A signal that is already ignored stays ignored. Under `nohup`, SIGHUP must not stop the
    run, and the child keeps an ignore across exec, where a caught signal returns to its
    default. Python runs signal handlers on the main thread only, so on another thread this
    does nothing.
    '''
    if threading.current_thread() is not threading.main_thread():
        yield
        return
    previous = {
        number: earlier
        for number in STOP_SIGNALS
        if (earlier := signal.getsignal(number)) != signal.SIG_IGN
    }
    try:
        for number in previous:
            signal.signal(number, handler)
        yield
    finally:
        for number, earlier in previous.items():
            # `None` is a handler that was not set from Python.
            signal.signal(number, signal.SIG_DFL if earlier is None else earlier)


def supervise(
    child_argv: Sequence[str],
    *,
    scratch: Path,
    memory_limit_bytes: int,
    wall_limit_seconds: float,
    poll_seconds: float = 1.0,
) -> Outcome:
    '''Run `child_argv` in `scratch` and stop it at a limit or on a stop signal.

    The child's standard streams are `DEVNULL`, so nothing it prints reaches the parent's. Each
    pass reaps the child if it has ended, then samples its footprint and the elapsed time. It
    sends SIGKILL and waits after a caught SIGINT, SIGTERM or SIGHUP (`interrupted`), after
    `FOOTPRINT_PROBE_LIMIT` probe errors in a row on a child that is still running
    (`footprint_probe`), at or over `memory_limit_bytes` (`memory_limit`), or at or past
    `wall_limit_seconds` (`wall_limit`). A probe error on a child that has ended is harmless,
    because the next poll reaps it. A stop signal during the last pass still makes the stop
    `interrupted`. Otherwise the pass sleeps `poll_seconds`. It writes no file.
    '''
    received = []
    with stop_signals(lambda number, frame: received.append(number)):
        started = time.monotonic()
        process = subprocess.Popen(
            list(child_argv),
            cwd=scratch,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        peak, stop, failures = 0, None, 0
        try:
            while stop is None and process.poll() is None:
                try:
                    peak = max(peak, phys_footprint(process.pid))
                    failures = 0
                except OSError:
                    failures += 1
                if received:
                    stop = 'interrupted'
                elif failures >= FOOTPRINT_PROBE_LIMIT:
                    # A child that has ended is reaped by the loop, and is not stopped.
                    stop = 'footprint_probe' if process.poll() is None else None
                elif peak >= memory_limit_bytes:
                    stop = 'memory_limit'
                elif time.monotonic() - started >= wall_limit_seconds:
                    stop = 'wall_limit'
                else:
                    time.sleep(poll_seconds)
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()
        if stop is None and received:
            stop = 'interrupted'
        return Outcome(process.returncode, stop, time.monotonic() - started, peak)
