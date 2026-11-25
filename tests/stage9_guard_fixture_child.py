'''The Stage 9 guard's child for the dry run on the synthetic V12 fixture chain.

`python tests/stage9_guard_fixture_child.py STATE_PICKLE child TOKEN COMMAND RUN_ID OPTIONS...`
is what `stage9_guard.supervise` starts when its child prefix is `[python, this file,
STATE_PICKLE]`. Everything after `child` is the guard's own child argv, as
`stage9_guard.child_argv` writes it.

The fixture chain patches reference registries in the test process only: the `REGISTRY` of
`embedding_data.acs_mapping_references`, `code_references`, `geography_references` and
`ipums_references`, and the `CT_REGISTRY` of `acs_mapping_references`. A fresh process sees the
production registries, which refuse the fixture's originals. `STATE_PICKLE` holds
`{(module name, attribute): value}` for every registry the test process had loaded. This child
sets each of them, then calls `stage9_guard.run_child` with `TEST_TOKEN`: the path that the
production `child_main` takes with `CHILD_TOKEN`.

One difference from production: the restore imports `embedding_data` before `run_child`
installs its stop handler and checks the worktree. The dry-run tests stop the child only once
the build has made its `.part`, so no stop lands in that window.

This file lives under `tests/` only, and `scripts/stage9_guard.py` never imports it.
'''

import importlib
import pickle
import sys
from pathlib import Path

SCRIPTS = str(Path(__file__).resolve().parents[1] / 'scripts')
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import stage9_guard as guard  # noqa: E402

USAGE = ('usage: stage9_guard_fixture_child.py STATE_PICKLE child TOKEN COMMAND RUN_ID '
         'OPTION...\n')


def restore_registries(state_pickle: Path) -> None:
    '''Set each `(module name, attribute)` of the pickle to its value.

    The attribute must exist already, so a misspelt name cannot add a registry that no code
    reads.
    '''
    state = pickle.loads(Path(state_pickle).read_bytes())
    for (name, attribute), value in state.items():
        module = importlib.import_module(name)
        if not hasattr(module, attribute):
            raise AttributeError('no registry to restore')
        setattr(module, attribute, value)


def main(argv: list[str]) -> int:
    '''`argv` is the command line without this file: the pickle, `child`, then the child argv.'''
    if len(argv) < 2 or argv[1] != 'child':
        sys.stderr.write(USAGE)
        return 2
    restore_registries(Path(argv[0]))
    return guard.run_child(argv[2:], expected_token=guard.TEST_TOKEN)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
