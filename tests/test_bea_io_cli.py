'''The Stage 15 acquisition commands: output, failure line, offline use and exit codes.'''

import io
import json
from dataclasses import replace
from datetime import date
from functools import partial
from pathlib import Path

import httpx
import pytest
from target_fixtures import forbid_external_access
from tri_fixtures import subprocess_modules

from embedding_data import bea_io_raw, bea_io_tables
from embedding_data.bea_io_tables import app

SNAPSHOT = date(2026, 11, 24)
RAW = 'raw/bea/input-output'
SECRET = 'GDP 123456789 for 1 Main St'
URLS = {
    'use-detail': 'https://example.test/bea/AllTablesIO.zip',
    'concordance': 'https://example.test/bea/concordance.xlsx',
}


def serve(monkeypatch, status: int = 200, body: bytes | None = None) -> None:
    '''Register the two test URLs, and serve a synthetic body (or `body`) for each.'''
    def respond(request):
        sent = f'synthetic {request.url.path}\n'.encode() if body is None else body
        return httpx.Response(status, headers={'Content-Length': str(len(sent))},
                              stream=httpx.ByteStream(sent))

    monkeypatch.setattr(bea_io_raw, 'REGISTRY', {
        kind: replace(bea_io_raw.REGISTRY[kind], url=URLS[kind]) for kind in bea_io_raw.KINDS})
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    monkeypatch.setattr(bea_io_raw, 'make_client', partial(
        bea_io_raw.make_client, transport=httpx.MockTransport(respond)))


def failure(command: str, reason: str) -> str:
    return f'BEA input-output {command} failed: {reason}; run -; path {RAW}\n'


def import_arguments(kind: str, file: Path, data_directory: Path,
                     snapshot: str = '2026-11-24') -> list[str]:
    return ['import-file', kind, str(file), '--snapshot', snapshot,
            '--data-dir', str(data_directory)]


def test_acquire_and_import_print_one_json_line(cli_runner, data_directory, monkeypatch,
                                                tmp_path):
    serve(monkeypatch)
    acquired = cli_runner.invoke(app, [
        'acquire', '--snapshot', '2026-11-24', '--data-dir', str(data_directory)])
    assert acquired.exit_code == 0, acquired.output
    assert acquired.stderr == ''
    assert acquired.stdout == json.dumps({
        'downloaded': [f'{RAW}/2026-11-24/{bea_io_raw.REGISTRY[kind].file_name}'
                       for kind in bea_io_raw.KINDS],
        'import_required': [],
        'kept': [],
    }) + '\n'

    original = tmp_path / 'download (1).xlsx'
    original.write_bytes(b'synthetic import\n')
    imported = cli_runner.invoke(app, import_arguments(
        'concordance', original, data_directory, snapshot='2026-11-20'))
    assert imported.exit_code == 0, imported.output
    assert imported.stderr == ''
    assert imported.stdout == json.dumps(
        f'{RAW}/2026-11-20/{bea_io_raw.REGISTRY["concordance"].file_name}') + '\n'


def test_a_second_acquire_reports_the_kept_files(cli_runner, data_directory, monkeypatch):
    serve(monkeypatch)
    arguments = ['acquire', '--snapshot', '2026-11-24', '--data-dir', str(data_directory)]
    assert cli_runner.invoke(app, arguments).exit_code == 0
    again = cli_runner.invoke(app, arguments)
    assert again.exit_code == 0, again.output
    assert json.loads(again.stdout) == {
        'downloaded': [], 'import_required': [],
        'kept': [f'{RAW}/2026-11-24/{bea_io_raw.REGISTRY[kind].file_name}'
                 for kind in bea_io_raw.KINDS]}


def test_acquire_names_a_kind_that_needs_a_browser_download(cli_runner, data_directory,
                                                            monkeypatch):
    serve(monkeypatch)
    monkeypatch.setitem(bea_io_raw.REGISTRY, 'use-detail',
                        replace(bea_io_raw.REGISTRY['use-detail'], url=None))
    result = cli_runner.invoke(app, [
        'acquire', '--snapshot', '2026-11-24', '--data-dir', str(data_directory)])
    assert result.exit_code == 0, result.output
    assert json.loads(result.stdout)['import_required'] == ['use-detail']


def test_import_failure_prints_only_the_fixed_line(cli_runner, data_directory, tmp_path):
    file = tmp_path / 'download.xlsx'
    file.write_bytes(b'synthetic import\n')
    result = cli_runner.invoke(bea_io_tables.app, [
        'import-file', 'make-table', str(file), '--snapshot', '2026-11-24',
        '--data-dir', str(data_directory)])
    assert result.exit_code == 2
    assert result.output.strip() == (
        'BEA input-output import-file failed: validation; run -; path raw/bea/input-output')


# Additional coverage beyond the plan tests.

@pytest.mark.parametrize('snapshot', ['2026-13-01', 'November 24, 2026', ''])
def test_a_bad_snapshot_date_is_a_validation_failure(cli_runner, data_directory, tmp_path,
                                                     snapshot):
    file = tmp_path / 'download.xlsx'
    file.write_bytes(b'synthetic import\n')
    result = cli_runner.invoke(app, import_arguments(
        'concordance', file, data_directory, snapshot=snapshot))
    assert result.exit_code == 2
    assert result.stderr == failure('import-file', 'validation')
    assert result.stdout == ''
    assert not data_directory.exists()
    acquired = cli_runner.invoke(app, [
        'acquire', '--snapshot', snapshot, '--data-dir', str(data_directory)])
    assert acquired.exit_code == 2
    assert acquired.stderr == failure('acquire', 'validation')
    assert not data_directory.exists()


def test_acquire_on_another_date_is_a_validation_failure(cli_runner, data_directory,
                                                         monkeypatch):
    serve(monkeypatch)
    result = cli_runner.invoke(app, [
        'acquire', '--snapshot', '2026-11-23', '--data-dir', str(data_directory)])
    assert result.exit_code == 2
    assert result.stderr == failure('acquire', 'validation')
    assert result.stdout == ''
    assert not data_directory.exists()


def test_acquire_failure_prints_only_the_fixed_line(cli_runner, data_directory, monkeypatch):
    serve(monkeypatch, status=500)
    result = cli_runner.invoke(app, [
        'acquire', '--snapshot', '2026-11-24', '--data-dir', str(data_directory)])
    assert result.exit_code == 2
    assert result.stderr == failure('acquire', 'network')
    assert result.stdout == ''
    assert [path for path in data_directory.rglob('*') if not path.is_dir()] == []


def test_an_empty_download_is_a_validation_failure(cli_runner, data_directory, monkeypatch):
    serve(monkeypatch, body=b'')
    result = cli_runner.invoke(app, [
        'acquire', '--snapshot', '2026-11-24', '--data-dir', str(data_directory)])
    assert result.exit_code == 2
    assert result.stderr == failure('acquire', 'validation')
    assert result.stdout == ''
    assert [path for path in data_directory.rglob('*') if not path.is_dir()] == []


@pytest.mark.parametrize('error,reason', [
    (ValueError(SECRET), 'validation'),
    # Both an OSError and a ValueError: validation is checked first.
    (io.UnsupportedOperation(SECRET), 'validation'),
    (FileExistsError(17, SECRET), 'filesystem'),
    (PermissionError(13, SECRET), 'filesystem'),
    (httpx.ConnectError(SECRET), 'network'),
    (httpx.RemoteProtocolError(SECRET), 'network'),
    (httpx.HTTPStatusError(SECRET, request=httpx.Request('GET', 'https://example.test'),
                           response=httpx.Response(500)), 'network'),
    (RuntimeError(SECRET), 'unexpected'),
    (KeyError(SECRET), 'unexpected'),
], ids=['value', 'unsupported', 'exists', 'permission', 'connect', 'protocol', 'status',
        'runtime', 'key'])
def test_failure_reason_follows_the_exception_type(cli_runner, data_directory, monkeypatch,
                                                   tmp_path, error, reason):
    def fail(*args, **kwargs):
        raise error

    monkeypatch.setattr(bea_io_raw, 'acquire', fail)
    monkeypatch.setattr(bea_io_raw, 'import_file', fail)
    file = tmp_path / 'download.xlsx'
    for command, arguments in (
            ('acquire', ['acquire', '--snapshot', '2026-11-24',
                         '--data-dir', str(data_directory)]),
            ('import-file', import_arguments('concordance', file, data_directory))):
        result = cli_runner.invoke(app, arguments)
        assert result.exit_code == 2
        assert type(result.exception) is SystemExit
        assert result.stderr == failure(command, reason)
        assert result.stdout == ''
        assert '123456789' not in result.output


@pytest.mark.parametrize('arguments', [
    ['acquire', '--snapshot', '2026-11-24'],
    ['import-file', 'concordance', 'download.xlsx', '--snapshot', '2026-11-24'],
], ids=['acquire', 'import-file'])
def test_commands_require_an_explicit_data_dir(cli_runner, monkeypatch, arguments):
    # pytest.fail raises a BaseException, which the command guard does not catch.
    def forbidden(*args, **kwargs):
        pytest.fail('a command without --data-dir reached bea_io_raw')

    monkeypatch.setattr(bea_io_raw, 'acquire', forbidden)
    monkeypatch.setattr(bea_io_raw, 'import_file', forbidden)
    result = cli_runner.invoke(app, arguments)
    assert result.exit_code == 2
    assert 'Missing option' in result.output
    assert '--data-dir' in result.output


def test_commands_require_a_snapshot_date(cli_runner, data_directory):
    result = cli_runner.invoke(app, ['acquire', '--data-dir', str(data_directory)])
    assert result.exit_code == 2
    assert '--snapshot' in result.output


def test_import_file_opens_no_connection(cli_runner, data_directory, monkeypatch, tmp_path):
    forbid_external_access(monkeypatch)

    def forbidden(*args, **kwargs):
        raise AssertionError('import-file constructed an HTTP client')

    monkeypatch.setattr(bea_io_raw, 'make_client', forbidden)
    monkeypatch.setattr(httpx.Client, '__init__', forbidden)
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    original = tmp_path / 'download.xlsx'
    original.write_bytes(b'synthetic import\n')
    result = cli_runner.invoke(app, import_arguments('concordance', original, data_directory))
    assert result.exit_code == 0, result.output
    assert result.stdout == json.dumps(
        f'{RAW}/2026-11-24/{bea_io_raw.REGISTRY["concordance"].file_name}') + '\n'


def test_command_module_loads_no_dotenv_or_ipumspy():
    loaded = subprocess_modules('embedding_data.bea_io_tables', prefix=None)
    assert 'dotenv' not in loaded
    assert 'ipumspy' not in loaded
