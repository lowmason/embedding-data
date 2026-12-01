'''The Stage 15 acquisition commands: output, failure line, offline use and exit codes.'''

import io
import json
from dataclasses import replace
from datetime import date
from functools import partial
from pathlib import Path

import httpx
import polars as pl
import pytest
from target_fixtures import forbid_external_access
from test_bea_io_bundle import TABLES, Source, _import_books
from tri_fixtures import module_file, seed_codes_bundle, subprocess_modules
from typer.main import get_command

from embedding_data import bea_io_bundle, bea_io_raw, bea_io_tables, code_build, manifest
from embedding_data.bea_io_tables import app

SNAPSHOT = date(2026, 11, 24)
RAW = 'raw/bea/input-output'
BUNDLES = 'derived/bea/input-output'
BUILD_SNAPSHOT = date(2026, 1, 2)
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

@pytest.fixture
def cli_source(tmp_path):
    data_dir = tmp_path / 'data'
    codes_run, pin = seed_codes_bundle(data_dir, tmp_path / 'stage4')
    _import_books(data_dir, tmp_path / 'books', snapshot=BUILD_SNAPSHOT)
    return Source(data_dir, codes_run, pin)


def data_arguments(data_dir: Path) -> list[str]:
    return ['--data-dir', str(data_dir)]


def build_arguments(source: Source, run_id: str, snapshot: str = BUILD_SNAPSHOT.isoformat(),
                    *, pin: str | None = None) -> list[str]:
    return ['build', run_id, '--codes-run', source.run,
            '--codes-outputs-sha256', source.pin if pin is None else pin,
            '--snapshot', snapshot, *data_arguments(source.data)]


def verify_arguments(source: Source, run_id: str, pin: str) -> list[str]:
    return ['verify', run_id, '--outputs-sha256', pin, *data_arguments(source.data)]


def json_result(result, exit_code: int = 0):
    assert result.exit_code == exit_code, result.output
    assert result.stderr == ''
    parsed = json.loads(result.stdout)
    assert result.stdout == json.dumps(parsed, sort_keys=True) + '\n'
    return parsed


def assert_failure(result, command, reason, run_id, path):
    assert result.exit_code == 2
    assert result.stdout == ''
    assert result.stderr == (
        f'BEA input-output {command} failed: {reason}; run {run_id}; path {path}\n')


def test_help_lists_exactly_five_commands(cli_runner):
    result = cli_runner.invoke(app, ['--help'])
    assert result.exit_code == 0, result.output
    commands = {'acquire', 'import-file', 'build', 'verify', 'compare-runs'}
    assert set(get_command(app).commands) == commands
    assert all(command in result.stdout for command in commands)


def test_build_verify_and_compare_print_one_sorted_json_line(cli_runner, cli_source):
    source = cli_source
    first = json_result(cli_runner.invoke(app, build_arguments(source, 'first')))
    directory = source.data / BUNDLES / 'first'
    assert first == {'directory': f'{BUNDLES}/first', 'run_id': 'first',
                     'outputs_sha256': manifest.sha256_file(directory / 'outputs.json')}
    verified = json_result(cli_runner.invoke(
        app, verify_arguments(source, 'first', first['outputs_sha256'])))
    assert verified == {'run_id': 'first', 'outputs_sha256': first['outputs_sha256'],
                        'snapshot': BUILD_SNAPSHOT.isoformat(),
                        'rows': {name: pl.read_parquet(directory / f'{name}.parquet').height
                                 for name in TABLES}}
    json_result(cli_runner.invoke(app, build_arguments(source, 'second')))
    compared = json_result(cli_runner.invoke(
        app, ['compare-runs', 'first', 'second', *data_arguments(source.data)]))
    assert compared['equal'] is True
    assert compared['trust_established'] is False
    assert set(compared['tables']) == set(TABLES)


@pytest.mark.parametrize('snapshot', ['2026-13-01', 'December 1, 2026', ''])
def test_build_failure_prints_only_the_fixed_line(cli_runner, cli_source, snapshot):
    result = cli_runner.invoke(app, build_arguments(cli_source, 'bad', snapshot))
    assert_failure(result, 'build', 'validation', 'bad', f'{BUNDLES}/bad')
    assert not (cli_source.data / BUNDLES).exists()


def test_build_rejects_a_wrong_codes_pin(cli_runner, cli_source):
    result = cli_runner.invoke(app, build_arguments(cli_source, 'bad', pin='0' * 64))
    assert_failure(result, 'build', 'validation', 'bad', f'{BUNDLES}/bad')
    assert not (cli_source.data / BUNDLES / 'bad').exists()


def test_verify_rejects_a_wrong_detached_pin(cli_runner, cli_source):
    first = json_result(cli_runner.invoke(app, build_arguments(cli_source, 'first')))
    assert first['outputs_sha256'] != '0' * 64
    result = cli_runner.invoke(app, verify_arguments(cli_source, 'first', '0' * 64))
    assert_failure(result, 'verify', 'validation', 'first', f'{BUNDLES}/first')


def test_unequal_compare_exits_1(cli_runner, cli_source, tmp_path):
    source = cli_source
    later = date(2026, 1, 3)
    _import_books(source.data, tmp_path / 'later', snapshot=later, value=11)
    json_result(cli_runner.invoke(app, build_arguments(source, 'first')))
    json_result(cli_runner.invoke(app, build_arguments(source, 'second', later.isoformat())))
    compared = json_result(cli_runner.invoke(
        app, ['compare-runs', 'first', 'second', *data_arguments(source.data)]), exit_code=1)
    assert compared['equal'] is False
    assert not compared['tables']['bea_io_use_targets']['values_equal']


def test_invalid_compare_exits_2(cli_runner, data_directory):
    result = cli_runner.invoke(
        app, ['compare-runs', 'first', 'second', *data_arguments(data_directory)])
    assert_failure(result, 'compare-runs', 'validation', 'first,second',
                   f'{BUNDLES}/first,{BUNDLES}/second')


def test_invalid_run_ids_cannot_add_diagnostic_lines(cli_runner, cli_source):
    run_id = 'bad\nforged\x1b\u2028line'
    result = cli_runner.invoke(app, build_arguments(cli_source, run_id))
    escaped = r'bad\nforged\x1b\u2028line'
    assert_failure(result, 'build', 'validation', escaped, f'{BUNDLES}/{escaped}')


@pytest.mark.parametrize('command,required', [
    (['build', 'run', '--codes-run', 'codes', '--codes-outputs-sha256', 'pin',
      '--snapshot', '2026-01-02'],
     ['--data-dir', '--codes-run', '--codes-outputs-sha256', '--snapshot']),
    (['verify', 'run', '--outputs-sha256', 'pin'], ['--data-dir', '--outputs-sha256']),
    (['compare-runs', 'first', 'second'], ['--data-dir']),
], ids=['build', 'verify', 'compare-runs'])
def test_bundle_commands_require_explicit_options(cli_runner, data_directory, command, required):
    for option in required:
        arguments = [*command, *data_arguments(data_directory)]
        index = arguments.index(option)
        del arguments[index:index + 2]
        result = cli_runner.invoke(app, arguments)
        assert result.exit_code == 2
        assert 'Missing option' in result.output
        assert option in result.output


def test_offline_commands_open_no_connection(cli_runner, cli_source, monkeypatch, tmp_path):
    forbid_external_access(monkeypatch)

    def forbidden(*args, **kwargs):
        pytest.fail('an offline BEA command constructed an HTTP client or ran a builder')

    monkeypatch.setattr(httpx.Client, '__init__', forbidden)
    monkeypatch.setattr(bea_io_raw, 'make_client', forbidden)
    monkeypatch.setattr(code_build, 'build', forbidden)

    source = cli_source
    original = tmp_path / 'later.xlsx'
    original.write_bytes((tmp_path / 'books' / 'codes.xlsx').read_bytes())
    later = '2026-01-03'
    imported = json_result(cli_runner.invoke(
        app, import_arguments('concordance', original, source.data, snapshot=later)))
    assert imported == f'{RAW}/{later}/{bea_io_raw.REGISTRY["concordance"].file_name}'
    first = json_result(cli_runner.invoke(app, build_arguments(source, 'first')))
    verified = json_result(cli_runner.invoke(
        app, verify_arguments(source, 'first', first['outputs_sha256'])))
    assert verified['run_id'] == 'first'
    compared = json_result(cli_runner.invoke(
        app, ['compare-runs', 'first', 'first', *data_arguments(source.data)]))
    assert compared['equal'] is True


def test_software_files_equal_the_command_import_closure():
    closure = {module_file(name) for name in subprocess_modules('embedding_data.bea_io_tables')}
    assert set(bea_io_bundle.SOFTWARE_FILES) == closure | {
        'src/embedding_data/bea_io_layout.json', 'pyproject.toml', 'uv.lock'}


@pytest.mark.parametrize('run_id', [
    '../../../../outside', '.', '..', '/Users/example/file', r'C:\Users\example\file',
    r'..\..\outside', r'\\server\share\file', 'C:outside',
], ids=['traversal', 'current', 'parent', 'posix-absolute', 'windows-absolute',
        'windows-traversal', 'unc', 'drive-relative'])
def test_invalid_path_like_run_ids_are_hidden(cli_runner, data_directory, run_id):
    result = cli_runner.invoke(app, [
        'verify', run_id, '--outputs-sha256', '0' * 64, *data_arguments(data_directory)])
    assert_failure(result, 'verify', 'validation', '-', f'{BUNDLES}/-')


@pytest.mark.parametrize('first,second,display_first,display_second', [
    ('../../../../outside', 'valid', '-', 'valid'),
    ('valid', '/Users/example/file', 'valid', '-'),
    ('..', r'C:\Users\example\file', '-', '-'),
], ids=['unsafe-first', 'unsafe-second', 'both-unsafe'])
def test_compare_hides_unsafe_paths_in_both_slots(
    cli_runner, data_directory, first, second, display_first, display_second,
):
    result = cli_runner.invoke(app, [
        'compare-runs', first, second, *data_arguments(data_directory)])
    assert_failure(result, 'compare-runs', 'validation', f'{display_first},{display_second}',
                   f'{BUNDLES}/{display_first},{BUNDLES}/{display_second}')


def test_build_hides_git_child_stderr(cli_runner, cli_source, monkeypatch, tmp_path, capfd):
    # An invalid repository path makes the real Git subprocess fail and write to its stderr.
    monkeypatch.setenv('GIT_DIR', str(tmp_path / 'missing-git-directory'))
    result = cli_runner.invoke(app, build_arguments(cli_source, 'bad'))
    assert_failure(result, 'build', 'unexpected', 'bad', f'{BUNDLES}/bad')
    assert capfd.readouterr() == ('', '')
    assert not (cli_source.data / BUNDLES / 'bad').exists()
