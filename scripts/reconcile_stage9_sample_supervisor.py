'''Stage 26 supervisor: run the sampled reconciliation's child under a footprint and a wall limit.

`supervise` starts the child, samples its physical footprint and the wall clock, and kills it
at a limit or on a stop signal. With each sample it reads the child's phase markers in scratch
and keeps, for each phase, its first and last sample and its largest footprint. The footprint
is `phys_footprint` of `scripts/stage9_guard.py`, loaded as a sibling, which imports no
`embedding_data` at module level. `StopSignals` turns a stop signal that reaches the parent
outside `supervise` into `Interrupted`, so the parent's cleanup still runs. Nothing here writes
a file. The file name holds `reconcile_stage9`, so the host `pgrep` check of `CLAUDE.md` sees
it.
'''

import importlib.util
import json
import re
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
# The child appends one JSON line, `{'phase': name, 'at': time}`, to this scratch file at the
# start of each phase.
PHASE_FILE = 'child-phase.jsonl'
# The child's phase names: its fixed steps, and each product's steps behind the first 8 hex
# digits of the product ID. A name becomes a key of the profile in `result.json`, and
# `value_leaks` checks no key, so a line with any other name is skipped.
PHASE_NAME = re.compile(
    r'selected_mapping|prepare_core:(?:sources|sink)|reference_facts'
    r'|sample:(?:group_summary|draw)'
    r'|[0-9a-f]{8}:(?:native_subset|allocated_subset|read_r5|compare)'
)


class Phase(NamedTuple):
    '''A phase that the parent saw the child in.

    `first_seen` and `last_seen` are the seconds from the child's start to the first and the
    last sample taken in the phase, and `max_footprint_bytes` is the largest of those samples. A
    phase that starts and ends between two samples is not seen.
    '''

    name: str
    first_seen: float
    last_seen: float
    max_footprint_bytes: int


class Outcome(NamedTuple):
    '''How the supervised child ended.

    `returncode` is its exit code, negative after a signal. `stop` is `memory_limit`,
    `footprint_probe`, `wall_limit`, `interrupted` or `None`. `wall_seconds` runs from its
    start to its reaping, and `max_footprint_bytes` is its largest sampled physical footprint.
    `phases` holds each phase seen, in the order first seen.
    '''

    returncode: int | None
    stop: str | None
    wall_seconds: float
    max_footprint_bytes: int
    phases: tuple[Phase, ...] = ()


def latest_phase(file: Path) -> str | None:
    '''Return the last name in the child's marker file that is on a complete, valid line.

    A missing file gives `None`. The piece after the last newline is a line that the child is
    still writing, and is skipped. So is a line that is not JSON, not an object, or whose
    `phase` `PHASE_NAME` does not match.
    '''
    try:
        pieces = file.read_bytes().split(b'\n')
    except OSError:
        return None
    for line in reversed(pieces[:-1]):
        try:
            name = json.loads(line).get('phase')
        except (ValueError, AttributeError):
            continue
        if isinstance(name, str) and PHASE_NAME.fullmatch(name):
            return name
    return None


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
    pass reaps the child if it has ended, then samples its footprint. It then reads the child's
    latest phase in `scratch / PHASE_FILE` and credits the sample to that phase, before any
    limit check, so the sample that stops the child is credited too. A pass that finds no new
    phase keeps the one before, and a probe error credits nothing. Then it checks the elapsed
    time. It sends SIGKILL and waits after a caught SIGINT, SIGTERM or SIGHUP (`interrupted`),
    after `FOOTPRINT_PROBE_LIMIT` probe errors in a row on a child that is still running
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
        phase, seen = None, {}
        try:
            while stop is None and process.poll() is None:
                sampled = None
                try:
                    sampled = phys_footprint(process.pid)
                    peak = max(peak, sampled)
                    failures = 0
                except OSError:
                    failures += 1
                phase = latest_phase(scratch / PHASE_FILE) or phase
                # A probe error is no sample, so it credits no phase.
                if phase is not None and sampled is not None:
                    now = time.monotonic() - started
                    earlier = seen.get(phase, Phase(phase, now, now, 0))
                    seen[phase] = earlier._replace(
                        last_seen=now,
                        max_footprint_bytes=max(earlier.max_footprint_bytes, sampled),
                    )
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
        return Outcome(
            process.returncode, stop, time.monotonic() - started, peak, tuple(seen.values())
        )
