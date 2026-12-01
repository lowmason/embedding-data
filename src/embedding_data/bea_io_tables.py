'''Acquire, import and replay Stage 15 BEA input-output bundles.

Run as `python -m embedding_data.bea_io_tables`. Every command needs an explicit
`--data-dir`. Only `acquire` uses the network. `import-file` and the bundle commands
load no environment file, read no credential and construct no HTTP client. Success prints
one sorted JSON line. A failure prints one fixed line with a reason, the run ID and the
data-relative path, and exits 2. It never prints the exception text, which can hold row
content. An unequal `compare-runs` exits 1.
'''

import json
from collections.abc import Callable
from datetime import date
from pathlib import Path, PureWindowsPath
from typing import Annotated

import httpx
import typer

from embedding_data import bea_io_bundle, bea_io_raw

app = typer.Typer(pretty_exceptions_enable=False, pretty_exceptions_show_locals=False)
DataRoot = Annotated[Path, typer.Option('--data-dir', help='Explicit local data root.')]
Snapshot = Annotated[str, typer.Option(
    '--snapshot', help='BEA snapshot date, YYYY-MM-DD. `acquire` takes only today.')]
NO_RUN = '-'
RAW = 'raw/bea/input-output'
BUNDLES = 'derived/bea/input-output'


@app.callback()
def main():
    '''Acquire or import the BEA input-output files, then build, verify and compare bundles.'''


def _reason(error: Exception) -> str:
    if isinstance(error, ValueError):
        return 'validation'
    if isinstance(error, OSError):
        return 'filesystem'
    if isinstance(error, httpx.HTTPError):
        return 'network'
    return 'unexpected'


def _relative(file: Path, data_dir: Path) -> str:
    return Path(file).relative_to(data_dir).as_posix()


def _invoke(command: str, run_id: str, path: object, operation: Callable[[], object]):
    '''Print the JSON result of `operation`, or only the fixed failure line, then exit 2.'''
    try:
        result = operation()
        typer.echo(json.dumps(result, sort_keys=True, default=date.isoformat))
        return result
    except Exception as error:
        typer.echo(f'BEA input-output {command} failed: {_reason(error)}; run {run_id}; '
                   f'path {path}', err=True)
        raise typer.Exit(2) from None


def _display_run_id(run_id: str) -> str:
    if run_id in {'.', '..'} or '/' in run_id or '\\' in run_id or PureWindowsPath(run_id).drive:
        return NO_RUN
    return ascii(run_id)[1:-1]


def _invoke_bundle(command: str, operation: Callable[[], dict], *run_ids: str) -> dict:
    display_ids = [_display_run_id(run_id) for run_id in run_ids]
    paths = ','.join(f'{BUNDLES}/{run_id}' for run_id in display_ids)
    return _invoke(command, ','.join(display_ids), paths, operation)


@app.command('acquire')
def acquire(data_dir: DataRoot, snapshot: Snapshot):
    '''Download each registered file that is not on disk yet. The network command.'''
    def operation() -> dict:
        result = bea_io_raw.acquire(data_dir, snapshot=date.fromisoformat(snapshot))
        return {
            'downloaded': [_relative(file, data_dir) for file in result['downloaded']],
            'kept': [_relative(file, data_dir) for file in result['kept']],
            'import_required': result['import_required'],
        }

    _invoke('acquire', NO_RUN, RAW, operation)


@app.command('import-file')
def import_file(kind: str, file: Path, data_dir: DataRoot, snapshot: Snapshot):
    '''Record the exact bytes of a file that the owner downloaded in a browser.'''
    _invoke('import-file', NO_RUN, RAW, lambda: _relative(bea_io_raw.import_file(
        data_dir, kind, file, snapshot=date.fromisoformat(snapshot)), data_dir))


@app.command('build')
def build(run_id: str, data_dir: DataRoot, snapshot: Snapshot,
          codes_run: Annotated[str, typer.Option('--codes-run')],
          codes_outputs_sha256: Annotated[str, typer.Option('--codes-outputs-sha256')]):
    '''Build one immutable bundle from the pinned Stage 4 codes run and raw snapshot.'''
    def operation() -> dict:
        result = bea_io_bundle.build(
            data_dir, run_id, snapshot=date.fromisoformat(snapshot),
            codes_run=codes_run, codes_outputs_sha256=codes_outputs_sha256)
        return {**result, 'directory': _relative(result['directory'], data_dir)}

    _invoke_bundle('build', operation, run_id)


@app.command('verify')
def verify(run_id: str, data_dir: DataRoot,
           outputs_sha256: Annotated[str, typer.Option('--outputs-sha256')]):
    '''Authenticate the detached pin, then recompute and compare every table.'''
    _invoke_bundle('verify', lambda: bea_io_bundle.verify_bundle(
        bea_io_bundle.run_directory(data_dir, run_id), data_dir,
        expected_outputs_sha256=outputs_sha256), run_id)


@app.command('compare-runs')
def compare_runs(first: str, second: str, data_dir: DataRoot):
    '''Compare two published bundles exactly. Exit 1 when they differ.'''
    result = _invoke_bundle('compare-runs', lambda: bea_io_bundle.compare_runs(
        bea_io_bundle.run_directory(data_dir, first),
        bea_io_bundle.run_directory(data_dir, second)), first, second)
    # The guard classifies operational failures only.
    if not result['equal']:
        raise typer.Exit(1)


if __name__ == '__main__':
    app()
