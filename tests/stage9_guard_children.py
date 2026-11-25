'''Stand-in children for the Stage 9 guard tests.

`python tests/stage9_guard_children.py MODE [MODE ARGUMENTS] child TOKEN COMMAND ...` runs one
mode under the guard's own child engine, `stage9_guard.guarded_main`. Everything after `child`
is the guard's child argv, as `stage9_guard.child_argv` writes it. The engine reads the control
directory, the parent pid and the phase interval from it and ignores the token, the command and
the command's options. So each mode installs the real stop handler and quiet hooks, starts the
real parent watch (every 0.5 s) and phase dumps, and on any `BaseException` writes
`failure.json` and the fixed failure line the way `run_child` does. Tests start the stand-ins
with `TEST_TOKEN`, so other sessions' Stage 9 `pgrep` checks never see them.

Modes, each bounded by `LIFETIME` so that no stand-in outlives a failed test for long:

- `sleep`: blocks.
- `scratch DIR`: creates `DIR/x.part` and a `TemporaryDirectory(dir=DIR)`, then loops. Its
  `finally` takes `CLEANUP_SECONDS`, like the removal of a large scratch tree, and then removes
  `x.part`.
- `stubborn`: catches `GuardStop` and keeps sleeping.
- `alloc BYTES`: allocates and touches `BYTES` bytes, then sleeps.
- `ok JSON`: prints `JSON` and exits 0.
- `profile JSON`: prints `JSON` with an `env` object added, which holds the values this process
  sees for `POLARS_MAX_THREADS` and `POLARS_IDEAL_MORSEL_SIZE`, and exits 0.
- `publish RUN_DIR COUNT PIN EXIT`: writes `COUNT - 1` table files and `outputs.json` into a new
  `RUN_DIR`, then answers like `acs_target_bundle.build`. `PIN` is `right` for the SHA-256 of
  the written `outputs.json`, or a literal pin. `EXIT` is `ok` to exit 0, or `fail` to print the
  answer itself and then raise.
- `fail`: sleeps `FAIL_AFTER` seconds, then raises `OSError(ENOSPC)`.
- `print-fail JSON`: prints `JSON` itself, then raises.

Markers in the control directory tell a test where a stand-in is: `ready` once the handlers are
installed and the mode is set up, `cleaning` when `scratch` starts its cleanup, and `stopped`
when `stubborn` has caught its stop.

`child-leak SENTINEL CONTROL_DIR REPOSITORY` is different: it patches
`stage9_guard.parse_operation` to return a closure that emits a warning, raises in a worker
thread, triggers an unraisable `__del__` error and then raises in the main thread, all with the
sentinel in the message, and calls the real `run_child` with `TEST_TOKEN`.
'''

import errno
import hashlib
import json
import os
import shutil
import sys
import tempfile
import threading
import time
import warnings
from pathlib import Path

SCRIPTS = str(Path(__file__).resolve().parents[1] / 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import stage9_guard as guard  # noqa: E402

LIFETIME = 60.0
TICK = 0.05
CLEANUP_SECONDS = 1.0
WATCH_INTERVAL = 0.5
LEAK_PHASE_INTERVAL = 0.2


def tick(seconds):
    '''Sleep in short ticks, so a stop raises within one tick.'''
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        time.sleep(TICK)


def mark(arguments, name):
    (arguments.control_dir / name).write_text('')


def sleep_mode(arguments):
    mark(arguments, 'ready')
    tick(LIFETIME)


def scratch_mode(arguments, directory):
    directory = Path(directory)
    part = directory / 'x.part'
    part.mkdir()
    try:
        with tempfile.TemporaryDirectory(dir=directory) as temporary:
            (Path(temporary) / 'rows.csv').write_text('a,b\n1,2\n')
            mark(arguments, 'ready')
            tick(LIFETIME)
    finally:
        mark(arguments, 'cleaning')
        tick(CLEANUP_SECONDS)
        shutil.rmtree(part)


def stubborn_mode(arguments):
    # `ready` exists from the moment `mark` opens it, so a stop can land inside `mark`.
    try:
        mark(arguments, 'ready')
        tick(LIFETIME)
    except guard.GuardStop:
        mark(arguments, 'stopped')
        tick(LIFETIME)


HELD = []


def alloc_mode(arguments, size):
    HELD.append(b'\x01' * int(size))
    mark(arguments, 'ready')
    tick(LIFETIME)


def ok_mode(arguments, text):
    json.loads(text)
    return text


PROFILE_NAMES = ('POLARS_MAX_THREADS', 'POLARS_IDEAL_MORSEL_SIZE')


def profile_mode(arguments, text):
    answer = json.loads(text)
    answer['env'] = {name: os.environ.get(name) for name in PROFILE_NAMES}
    return json.dumps(answer, sort_keys=True)


def publish_mode(arguments, run_dir, count, pin, exit_mode):
    run_dir = Path(run_dir)
    run_dir.mkdir()
    for index in range(int(count) - 1):
        (run_dir / f'table_{index}.parquet').write_bytes(b'PAR1' * (index + 1))
    outputs = run_dir / 'outputs.json'
    outputs.write_text(json.dumps({'files': int(count) - 1}) + '\n')
    if pin == 'right':
        pin = hashlib.sha256(outputs.read_bytes()).hexdigest()
    answer = json.dumps({'directory': str(run_dir), 'outputs_sha256': pin,
                         'run_id': run_dir.name}, sort_keys=True)
    if exit_mode == 'ok':
        return answer
    print(answer, flush=True)
    raise RuntimeError('failed after publishing')


FAIL_AFTER = 0.5


def fail_mode(arguments):
    mark(arguments, 'ready')
    tick(FAIL_AFTER)
    raise OSError(errno.ENOSPC, 'no space left')


def print_fail_mode(arguments, text):
    print(json.dumps(json.loads(text), sort_keys=True), flush=True)
    raise RuntimeError('failed after answering')


MODES = {
    'sleep': sleep_mode,
    'scratch': scratch_mode,
    'stubborn': stubborn_mode,
    'alloc': alloc_mode,
    'ok': ok_mode,
    'profile': profile_mode,
    'publish': publish_mode,
    'fail': fail_mode,
    'print-fail': print_fail_mode,
}


# The leak stand-in.

def raise_in_worker(sentinel):
    raise RuntimeError('leaked thread value ' + sentinel)


class Noisy:
    '''An object whose finalizer raises, so its error is unraisable.'''

    def __init__(self, sentinel):
        self.sentinel = sentinel

    def __del__(self):
        raise LookupError('leaked finalizer value ' + self.sentinel)


def child_leak(sentinel, control_dir, repository):
    def operation():
        warnings.simplefilter('always')
        warnings.warn('leaked warning ' + sentinel)
        worker = threading.Thread(target=raise_in_worker, args=(sentinel,))
        worker.start()
        worker.join()
        noisy = Noisy(sentinel)
        del noisy
        tick(3 * LEAK_PHASE_INTERVAL)
        raise ValueError('leaked value ' + sentinel)

    guard.parse_operation = lambda command, options: operation
    argv = guard.child_argv([], 'build', ['leak_run'], control_dir=Path(control_dir),
                            repository=Path(repository), parent_pid=os.getppid(),
                            phase_interval=LEAK_PHASE_INTERVAL, token=guard.TEST_TOKEN)
    return guard.run_child(argv[1:], expected_token=guard.TEST_TOKEN)


def main(argv):
    mode, rest = argv[0], argv[1:]
    if mode == 'child-leak':
        return child_leak(*rest)
    split = rest.index('child')
    arguments, child = rest[:split], rest[split + 1:]
    return guard.guarded_main(child, lambda parsed: MODES[mode](parsed, *arguments),
                              watch_interval=WATCH_INTERVAL)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
