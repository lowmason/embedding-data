'''BEA input-output raw files: registry, acquisition, import and snapshot selection.'''

import gzip
import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from functools import partial
from importlib.metadata import version
from pathlib import Path

import fastexcel
import httpx
import pytest
from bea_fixtures import Stored, write_workbook

from embedding_data import bea_io_raw, manifest, paths

SNAPSHOT = date(2026, 11, 24)
LATER = date(2027, 1, 5)
URLS = {
    'use-detail': 'https://example.test/bea/AllTablesIO.zip',
    'concordance': 'https://example.test/bea/concordance.xlsx',
}
# Synthetic bodies: made-up bytes, never BEA data.
BODIES = {
    'use-detail': b'PK synthetic use bytes\n',
    'concordance': b'PK synthetic concordance bytes\n',
}


def test_registry_holds_the_two_kinds_that_bea_serves():
    assert (bea_io_raw.SOURCE, bea_io_raw.SUBDIR) == ('bea', 'input-output')
    assert bea_io_raw.KINDS == ('use-detail', 'concordance')
    assert set(bea_io_raw.REGISTRY) == set(bea_io_raw.KINDS)
    assert bea_io_raw.REGISTRY['use-detail'] == bea_io_raw.RawFile(
        url='https://apps.bea.gov/industry/iTables%20Static%20Files/AllTablesIO.zip',
        file_name='AllTablesIO.zip')
    assert bea_io_raw.REGISTRY['concordance'] == bea_io_raw.RawFile(
        url='https://www.bea.gov/sites/default/files/2023-10/'
            'BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx',
        file_name='BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx')


def test_raw_layout_names_each_kind_under_its_snapshot_date(tmp_path):
    snapshot = tmp_path / 'raw' / 'bea' / 'input-output' / '2026-11-24'
    assert bea_io_raw.snapshot_dir(tmp_path, SNAPSHOT) == snapshot
    for kind in bea_io_raw.KINDS:
        assert bea_io_raw.raw_path(tmp_path, kind, SNAPSHOT) == (
            snapshot / bea_io_raw.REGISTRY[kind].file_name)
    with pytest.raises(ValueError):
        bea_io_raw.raw_path(tmp_path, 'make-table', SNAPSHOT)


def test_client_sends_the_recorded_user_agent_and_asks_for_identity():
    # BEA answered 200 to this descriptive user agent when Task 1 read it (2026-11-23).
    assert bea_io_raw.USER_AGENT == 'embedding-data BEA acquisition'
    with bea_io_raw.make_client() as client:
        assert client.headers['User-Agent'] == 'embedding-data BEA acquisition'
        assert client.headers['Accept-Encoding'] == 'identity'
        assert client.follow_redirects is True
        assert client.timeout == httpx.Timeout(600.0, connect=15.0)


class Bea:
    '''The two registered files behind a mock transport that records each request.'''

    def __init__(self, monkeypatch, *, today: date = SNAPSHOT):
        registry = {
            kind: replace(bea_io_raw.REGISTRY[kind], url=URLS[kind])
            for kind in bea_io_raw.KINDS
        }
        monkeypatch.setattr(bea_io_raw, 'REGISTRY', registry)
        monkeypatch.setattr(bea_io_raw, 'today', lambda: today)
        self.responses = {
            URLS[kind]: (200, BODIES[kind], {'Content-Length': str(len(BODIES[kind]))})
            for kind in bea_io_raw.KINDS
        }
        self.requests: list[str] = []
        transport = httpx.MockTransport(self.respond)
        monkeypatch.setattr(bea_io_raw, 'make_client',
                            partial(bea_io_raw.make_client, transport=transport))

    def respond(self, request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        self.requests.append(url)
        assert request.headers['User-Agent'] == bea_io_raw.USER_AGENT
        assert request.headers['Accept-Encoding'] == 'identity'
        status, body, headers = self.responses[url]
        return httpx.Response(status, headers=headers, stream=httpx.ByteStream(body))


def files_under(directory: Path) -> list[str]:
    '''Every non-directory path below directory, relative and sorted.'''
    return sorted(path.relative_to(directory).as_posix() for path in directory.rglob('*')
                  if not path.is_dir())


def assert_retrieved_now(entry: manifest.ManifestEntry) -> None:
    retrieved = datetime.fromisoformat(entry.retrieved_at)
    assert retrieved.tzinfo is not None
    assert abs(datetime.now(UTC) - retrieved) < timedelta(minutes=10)


def place(monkeypatch, data_directory, tmp_path, snapshot: date = SNAPSHOT) -> dict[str, Path]:
    '''Import both kinds under snapshot, as the owner's browser download would.'''
    monkeypatch.setattr(bea_io_raw, 'today', lambda: max(snapshot, SNAPSHOT))
    placed = {}
    for kind in bea_io_raw.KINDS:
        original = tmp_path / f'{kind}-{snapshot.isoformat()}.bin'
        original.write_bytes(BODIES[kind] + snapshot.isoformat().encode())
        placed[kind] = bea_io_raw.import_file(data_directory, kind, original, snapshot=snapshot)
    return placed


def test_acquire_downloads_and_records_each_registered_file(data_directory, monkeypatch):
    Bea(monkeypatch)
    result = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert [p.relative_to(data_directory).as_posix() for p in result['downloaded']] == [
        f'raw/bea/input-output/2026-11-24/{bea_io_raw.REGISTRY[k].file_name}'
        for k in bea_io_raw.KINDS]
    entries = manifest.read_manifest(paths.manifest_path(data_directory))
    assert [(e.client, e.source_url, e.through_date, e.proxies) for e in entries] == [
        ('httpx', URLS[k], None, ()) for k in bea_io_raw.KINDS]


def test_acquire_saves_the_sent_bytes_and_nothing_else(data_directory, monkeypatch, capsys):
    bea = Bea(monkeypatch)
    result = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert result == {
        'downloaded': [bea_io_raw.raw_path(data_directory, k, SNAPSHOT)
                       for k in bea_io_raw.KINDS],
        'kept': [],
        'import_required': [],
    }
    assert bea.requests == list(URLS.values())
    files = result['downloaded']
    assert [file.read_bytes() for file in files] == [BODIES[k] for k in bea_io_raw.KINDS]
    entries = manifest.read_manifest(paths.manifest_path(data_directory))
    for entry, file in zip(entries, files, strict=True):
        assert entry.path == file.relative_to(data_directory / 'raw').as_posix()
        assert (entry.sha256, entry.size) == (manifest.sha256_file(file), file.stat().st_size)
        assert entry.client_version == version('httpx')
        assert_retrieved_now(entry)
    assert files_under(data_directory) == sorted(
        [file.relative_to(data_directory).as_posix() for file in files]
        + ['raw/manifest.jsonl'])
    assert capsys.readouterr().out == ''


@pytest.mark.parametrize('snapshot', [date(2026, 11, 23), date(2026, 11, 25)],
                         ids=['past', 'future'])
def test_acquire_refuses_another_date(snapshot, data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    with pytest.raises(ValueError):
        bea_io_raw.acquire(data_directory, snapshot=snapshot)
    assert bea.requests == []
    assert not data_directory.exists()


@pytest.mark.parametrize('body', ['short', 'absent_length', 'gzip_encoded', 'empty'])
def test_acquire_refuses_a_short_unsized_or_encoded_body(body, data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    sent, packed = BODIES['use-detail'], gzip.compress(BODIES['use-detail'])
    bea.responses[URLS['use-detail']] = {
        'short': (200, sent, {'Content-Length': str(len(sent) + 1)}),
        'absent_length': (200, sent, {}),
        'gzip_encoded': (200, packed, {'Content-Length': str(len(packed)),
                                       'Content-Encoding': 'gzip'}),
        'empty': (200, b'', {'Content-Length': '0'}),
    }[body]
    error, message = {
        'short': (httpx.RemoteProtocolError, 'Content-Length'),
        'absent_length': (ValueError, 'download has no Content-Length'),
        'gzip_encoded': (ValueError, 'encoded download'),
        'empty': (ValueError, 'empty download'),
    }[body]
    with pytest.raises(error, match=message):
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert bea.requests == [URLS['use-detail']]
    assert files_under(data_directory) == []


def test_acquire_refuses_a_body_longer_than_its_content_length(data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    sent = BODIES['use-detail']
    bea.responses[URLS['use-detail']] = (200, sent, {'Content-Length': str(len(sent) - 1)})
    with pytest.raises(httpx.RemoteProtocolError):
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert files_under(data_directory) == []


def test_acquire_accepts_an_explicit_identity_encoding(data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    status, body, headers = bea.responses[URLS['concordance']]
    bea.responses[URLS['concordance']] = (
        status, body, headers | {'Content-Encoding': 'identity'})
    result = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert result['downloaded'][1].read_bytes() == BODIES['concordance']


def test_acquire_refuses_a_failed_request(data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    bea.responses[URLS['use-detail']] = (500, b'{"error": "synthetic"}', {'Content-Length': '22'})
    with pytest.raises(httpx.HTTPStatusError):
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert files_under(data_directory) == []


def test_acquire_lists_a_kind_without_url_as_import_required(data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    monkeypatch.setitem(bea_io_raw.REGISTRY, 'concordance',
                        replace(bea_io_raw.REGISTRY['concordance'], url=None))
    result = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert result['import_required'] == ['concordance']
    assert result['downloaded'] == [bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)]
    assert result['kept'] == []
    assert bea.requests == [URLS['use-detail']]
    assert files_under(data_directory) == sorted([
        bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT).relative_to(
            data_directory).as_posix(),
        'raw/manifest.jsonl'])


def test_acquire_keeps_a_recorded_file_and_refuses_unrecorded_or_missing(
        data_directory, monkeypatch, tmp_path):
    bea = Bea(monkeypatch)
    first = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)['downloaded']
    ledger = paths.manifest_path(data_directory)
    recorded = ledger.read_bytes()

    bea.requests.clear()
    again = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert again == {'downloaded': [], 'kept': first, 'import_required': []}
    assert bea.requests == []
    assert ledger.read_bytes() == recorded

    aside = tmp_path / 'aside.bin'
    first[1].rename(aside)
    with pytest.raises(ValueError, match='recorded raw file is missing'):
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert bea.requests == []
    assert ledger.read_bytes() == recorded
    aside.rename(first[1])


def test_acquire_downloads_only_the_missing_kind(data_directory, monkeypatch, tmp_path):
    bea = Bea(monkeypatch)
    original = tmp_path / 'download.zip'
    original.write_bytes(b'imported use bytes\n')
    imported = bea_io_raw.import_file(data_directory, 'use-detail', original,
                                      snapshot=SNAPSHOT)
    ledger = paths.manifest_path(data_directory)
    [entry] = manifest.read_manifest(ledger)
    result = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert bea.requests == [URLS['concordance']]
    assert result['kept'] == [imported]
    assert result['downloaded'] == [bea_io_raw.raw_path(data_directory, 'concordance', SNAPSHOT)]
    assert imported.read_bytes() == b'imported use bytes\n'
    entries = manifest.read_manifest(ledger)
    assert entries[0] == entry
    assert [(e.client, e.source_url) for e in entries[1:]] == [('httpx', URLS['concordance'])]


@pytest.mark.parametrize('left', ['unrecorded', 'part_of_second', 'part_of_first'])
def test_acquire_refuses_an_unrecorded_file_or_a_partial_before_any_request(
        left, data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    use = bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)
    concordance = bea_io_raw.raw_path(data_directory, 'concordance', SNAPSHOT)
    target, message = {
        'unrecorded': (concordance, 'raw file is not recorded'),
        'part_of_second': (concordance.with_name(concordance.name + '.part'), 'interrupted'),
        'part_of_first': (use.with_name(use.name + '.part'), 'interrupted'),
    }[left]
    target.parent.mkdir(parents=True)
    target.write_bytes(b'left by hand\n')
    with pytest.raises(ValueError, match=message):
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert bea.requests == []
    assert target.read_bytes() == b'left by hand\n'
    assert files_under(data_directory) == [target.relative_to(data_directory).as_posix()]


@pytest.mark.parametrize('state', ['changed', 'symlinked_directory', 'symlinked_file',
                                   'symlinked_manifest'])
def test_acquire_refuses_a_changed_or_symlinked_destination(state, data_directory, monkeypatch,
                                                            tmp_path):
    bea = Bea(monkeypatch)
    destination = bea_io_raw.raw_path(data_directory, 'concordance', SNAPSHOT)
    outside = tmp_path / 'outside'
    outside.mkdir()
    if state == 'changed':
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
        destination.write_bytes(b'changed\n')
        message = 'raw file changed'
    elif state == 'symlinked_directory':
        destination.parent.parent.mkdir(parents=True)
        destination.parent.symlink_to(outside, target_is_directory=True)
        message = 'symlink'
    elif state == 'symlinked_file':
        destination.parent.mkdir(parents=True)
        (outside / 'target.bin').write_bytes(b'outside\n')
        destination.symlink_to(outside / 'target.bin')
        message = 'symlink'
    else:
        (data_directory / 'raw').mkdir(parents=True)
        (outside / 'ledger.jsonl').write_text('')
        paths.manifest_path(data_directory).symlink_to(outside / 'ledger.jsonl')
        message = 'symlink'
    bea.requests.clear()
    with pytest.raises(ValueError, match=message):
        bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
    assert bea.requests == []
    assert sorted(path.name for path in outside.iterdir()) == {
        'changed': [], 'symlinked_directory': [], 'symlinked_file': ['target.bin'],
        'symlinked_manifest': ['ledger.jsonl']}[state]


def test_import_file_records_a_proxy_retrieval_time(data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    original = tmp_path / 'download (1).xlsx'
    original.write_bytes(BODIES['concordance'])
    path = bea_io_raw.import_file(data_directory, 'concordance', original, snapshot=SNAPSHOT)
    assert path.name == bea_io_raw.REGISTRY['concordance'].file_name
    entry = manifest.entry_for(paths.manifest_path(data_directory), path)
    assert (entry.client, entry.source_url, entry.proxies, entry.through_date) == (
        'manual-import', None, ('retrieved_at',), None)


def test_import_file_publishes_the_exact_bytes_under_the_snapshot_date(
        data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])
    path = bea_io_raw.import_file(data_directory, 'use-detail', original, snapshot=SNAPSHOT)
    assert path == (data_directory / 'raw/bea/input-output/2026-11-24/AllTablesIO.zip')
    assert path.read_bytes() == BODIES['use-detail']
    [entry] = manifest.read_manifest(paths.manifest_path(data_directory))
    assert entry.path == 'bea/input-output/2026-11-24/AllTablesIO.zip'
    assert (entry.sha256, entry.size) == (
        manifest.sha256_file(original), len(BODIES['use-detail']))
    assert entry.client_version == version('embedding-data')
    assert_retrieved_now(entry)
    assert original.read_bytes() == BODIES['use-detail']
    assert files_under(data_directory) == [
        'raw/bea/input-output/2026-11-24/AllTablesIO.zip', 'raw/manifest.jsonl']


def test_import_file_accepts_the_snapshot_of_a_past_date(data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: LATER)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])
    path = bea_io_raw.import_file(data_directory, 'use-detail', original, snapshot=SNAPSHOT)
    assert path.parent.name == '2026-11-24'


@pytest.mark.parametrize('case', [
    'unknown_kind', 'future_date', 'existing', 'symlink', 'empty', 'directory', 'missing',
    'partial', 'symlinked_destination'])
def test_import_file_refuses(case, data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])
    destination = bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)
    kind, snapshot = 'use-detail', SNAPSHOT
    if case == 'unknown_kind':
        kind = 'make-table'
    elif case == 'future_date':
        snapshot = date(2026, 11, 25)
    elif case == 'existing':
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'left by hand\n')
    elif case == 'symlink':
        link = tmp_path / 'link.zip'
        link.symlink_to(original)
        original = link
    elif case == 'empty':
        original.write_bytes(b'')
    elif case == 'directory':
        original.unlink()
        original.mkdir()
    elif case == 'missing':
        original.unlink()
    elif case == 'partial':
        destination.parent.mkdir(parents=True)
        destination.with_name(destination.name + '.part').write_bytes(b'interrupted\n')
    else:
        destination.parent.parent.mkdir(parents=True)
        destination.parent.symlink_to(tmp_path, target_is_directory=True)
    ledger = paths.manifest_path(data_directory)
    before = ledger.read_bytes() if ledger.exists() else None
    with pytest.raises(ValueError):
        bea_io_raw.import_file(data_directory, kind, original, snapshot=snapshot)
    assert (ledger.read_bytes() if ledger.exists() else None) == before
    assert not list(destination.parent.glob('*.part')) or case == 'partial'
    assert [path.name for path in tmp_path.iterdir() if path.suffix == '.part'] == []


def test_import_file_refuses_a_copy_that_differs_from_the_original(
        data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])

    def corrupt(source, output):
        output.write(b'not the original\n')

    monkeypatch.setattr(bea_io_raw.shutil, 'copyfileobj', corrupt)
    with pytest.raises(ValueError, match='the copy differs from the original'):
        bea_io_raw.import_file(data_directory, 'use-detail', original, snapshot=SNAPSHOT)
    assert files_under(data_directory) == []


def test_snapshot_selection_ignores_other_dates(data_directory, tmp_path, monkeypatch):
    first = place(monkeypatch, data_directory, tmp_path)
    later = place(monkeypatch, data_directory, tmp_path, LATER)
    assert bea_io_raw.select_files(data_directory, SNAPSHOT) == {
        k: bea_io_raw.raw_path(data_directory, k, SNAPSHOT) for k in bea_io_raw.KINDS}
    assert bea_io_raw.select_files(data_directory, SNAPSHOT) == first
    assert bea_io_raw.select_files(data_directory, LATER) == later
    assert list(bea_io_raw.select_files(data_directory, SNAPSHOT)) == list(bea_io_raw.KINDS)


@pytest.mark.parametrize('state', [
    'extra_file', 'extra_part', 'missing_kind', 'no_directory', 'unrecorded', 'changed',
    'symlinked_file', 'file_instead_of_directory', 'unregistered_name', 'directory_as_file',
    'symlinked_directory'])
def test_selection_refuses_a_missing_extra_unrecorded_or_changed_file(
        state, data_directory, tmp_path, monkeypatch):
    place(monkeypatch, data_directory, tmp_path)
    directory = bea_io_raw.snapshot_dir(data_directory, SNAPSHOT)
    use = bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)
    concordance = bea_io_raw.raw_path(data_directory, 'concordance', SNAPSHOT)
    message = 'missing or extra raw file'
    if state == 'extra_file':
        (directory / 'notes.txt').write_bytes(b'extra\n')
    elif state == 'extra_part':
        concordance.with_name(concordance.name + '.part').write_bytes(b'part\n')
    elif state == 'missing_kind':
        concordance.unlink()
    elif state == 'no_directory':
        pass  # Nothing was placed under the 2030 snapshot date.
    elif state == 'unrecorded':
        ledger = paths.manifest_path(data_directory)
        kept = [line for line in ledger.read_text().splitlines()
                if 'AllTablesIO.zip' not in line]
        ledger.write_text('\n'.join(kept) + '\n')
        message = 'raw file is not recorded'
    elif state == 'changed':
        use.write_bytes(b'changed\n')
        message = 'raw file changed'
    elif state == 'symlinked_file':
        elsewhere = tmp_path / 'elsewhere.zip'
        elsewhere.write_bytes(use.read_bytes())
        use.unlink()
        use.symlink_to(elsewhere)
        message = 'symlink'
    elif state == 'file_instead_of_directory':
        for file in directory.iterdir():
            file.unlink()
        directory.rmdir()
        directory.write_bytes(b'not a directory\n')
    elif state == 'directory_as_file':
        concordance.unlink()
        concordance.mkdir()
    elif state == 'symlinked_directory':
        moved = tmp_path / 'moved'
        directory.rename(moved)
        directory.symlink_to(moved, target_is_directory=True)
        message = 'symlink'
    else:
        use.rename(directory / 'renamed.zip')
    snapshot = date(2030, 1, 1) if state == 'no_directory' else SNAPSHOT
    with pytest.raises(ValueError, match=message):
        bea_io_raw.select_files(data_directory, snapshot)


def test_citations_are_verified_entries_sorted_by_path(data_directory, tmp_path, monkeypatch):
    place(monkeypatch, data_directory, tmp_path)
    files = bea_io_raw.select_files(data_directory, SNAPSHOT)
    cited = bea_io_raw.citations(data_directory, files)
    ledger = manifest.read_manifest(paths.manifest_path(data_directory))
    assert [entry['path'] for entry in cited] == sorted(entry.path for entry in ledger)
    assert cited == json.loads(json.dumps(sorted(
        [{**entry.__dict__, 'samples': list(entry.samples), 'proxies': list(entry.proxies)}
         for entry in ledger], key=lambda entry: entry['path'])))
    # Path order, not the order of the dict that the caller passes.
    assert bea_io_raw.citations(data_directory, dict(reversed(files.items()))) == cited
    files['use-detail'].write_bytes(b'changed\n')
    with pytest.raises(ValueError):
        bea_io_raw.citations(data_directory, files)


def read_rows(file: Path, sheet: str) -> list[tuple]:
    workbook = fastexcel.read_excel(file.read_bytes())
    return workbook.load_sheet(sheet, header_row=None, dtypes='string').to_polars().rows()


def test_write_workbook_round_trips_through_fastexcel(tmp_path):
    file = tmp_path / 'book.xlsx'
    far = [None] * 27 + ['far']
    write_workbook(file, {
        'First': [['x', 12, -0.5, None, Stored('0.0000001'), 'a & <b>'], ['y', 123456789012]],
        'Second': [['z'], far],
    })
    first = read_rows(file, 'First')
    assert first[0][:6] == ('x', '12', '-0.5', None, '0.0000001', 'a & <b>')
    assert first[1][:2] == ('y', '123456789012')
    second = read_rows(file, 'Second')
    assert second[0][0] == 'z'
    assert second[1][27] == 'far'
    assert fastexcel.read_excel(file.read_bytes()).sheet_names == ['First', 'Second']


# Fix round 1 (task review findings 1, 2 and 3).

def test_acquire_on_a_later_date_downloads_beside_the_earlier_one(data_directory, monkeypatch):
    bea = Bea(monkeypatch)
    first = bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)['downloaded']
    ledger = paths.manifest_path(data_directory)
    recorded = ledger.read_bytes()
    bea.requests.clear()
    monkeypatch.setattr(bea_io_raw, 'today', lambda: LATER)
    later = bea_io_raw.acquire(data_directory, snapshot=LATER)
    assert later == {
        'downloaded': [bea_io_raw.raw_path(data_directory, k, LATER) for k in bea_io_raw.KINDS],
        'kept': [],
        'import_required': [],
    }
    assert bea.requests == list(URLS.values())
    assert [file.read_bytes() for file in first] == [BODIES[k] for k in bea_io_raw.KINDS]
    assert ledger.read_bytes().startswith(recorded)
    assert len(manifest.read_manifest(ledger)) == 4
    assert bea_io_raw.select_files(data_directory, SNAPSHOT) == dict(
        zip(bea_io_raw.KINDS, first, strict=True))
    assert bea_io_raw.select_files(data_directory, LATER) == dict(
        zip(bea_io_raw.KINDS, later['downloaded'], strict=True))


@pytest.mark.parametrize('state', ['extra_file', 'missing_kind', 'changed', 'unrecorded'])
def test_selection_refuses_a_bad_state_under_its_date_while_another_date_is_present(
        state, data_directory, tmp_path, monkeypatch):
    place(monkeypatch, data_directory, tmp_path)
    later = place(monkeypatch, data_directory, tmp_path, LATER)
    directory = bea_io_raw.snapshot_dir(data_directory, SNAPSHOT)
    use = bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)
    message = 'missing or extra raw file'
    if state == 'extra_file':
        (directory / 'notes.txt').write_bytes(b'extra\n')
    elif state == 'missing_kind':
        bea_io_raw.raw_path(data_directory, 'concordance', SNAPSHOT).unlink()
    elif state == 'changed':
        use.write_bytes(b'changed\n')
        message = 'raw file changed'
    else:
        ledger = paths.manifest_path(data_directory)
        ledger.write_text(''.join(
            line + '\n' for line in ledger.read_text().splitlines()
            if '2026-11-24/AllTablesIO.zip' not in line))
        message = 'raw file is not recorded'
    with pytest.raises(ValueError, match=message):
        bea_io_raw.select_files(data_directory, SNAPSHOT)
    assert bea_io_raw.select_files(data_directory, LATER) == later


@pytest.mark.parametrize('case', ['recorded_but_gone', 'future_date', 'empty', 'unknown_kind',
                                  'copy_differs'])
def test_a_refused_import_leaves_no_destination(case, data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    destination = bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])
    kind, snapshot = 'use-detail', SNAPSHOT
    if case == 'recorded_but_gone':
        bea_io_raw.import_file(data_directory, kind, original, snapshot=SNAPSHOT)
        destination.unlink()
        original.write_bytes(b'different bytes\n')
    elif case == 'future_date':
        snapshot = date(2026, 11, 25)
    elif case == 'empty':
        original.write_bytes(b'')
    elif case == 'unknown_kind':
        kind = 'make-table'
    else:
        def corrupt(source, output):
            output.write(b'not the original\n')

        monkeypatch.setattr(bea_io_raw.shutil, 'copyfileobj', corrupt)
    ledger = paths.manifest_path(data_directory)
    before = ledger.read_bytes() if ledger.exists() else None
    with pytest.raises(ValueError):
        bea_io_raw.import_file(data_directory, kind, original, snapshot=snapshot)
    assert not destination.exists()
    assert not destination.is_symlink()
    assert files_under(data_directory) == (
        [] if before is None else ['raw/manifest.jsonl'])
    assert (ledger.read_bytes() if ledger.exists() else None) == before


@pytest.mark.parametrize('case,message', [
    ('unknown_kind', 'unknown raw file kind'),
    ('future_date', 'snapshot date is after today'),
    ('symlink', 'import source is not a regular file'),
    ('directory', 'import source is not a regular file'),
    ('missing', 'import source is not a regular file'),
    ('empty', 'import source is empty'),
    ('existing', 'raw destination already exists'),
    ('partial', 'raw destination already exists'),
    ('symlinked_destination', 'symlink'),
])
def test_import_file_names_each_refusal(case, message, data_directory, tmp_path, monkeypatch):
    monkeypatch.setattr(bea_io_raw, 'today', lambda: SNAPSHOT)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])
    destination = bea_io_raw.raw_path(data_directory, 'use-detail', SNAPSHOT)
    kind, snapshot = 'use-detail', SNAPSHOT
    if case == 'unknown_kind':
        kind = 'make-table'
    elif case == 'future_date':
        snapshot = date(2026, 11, 25)
    elif case == 'symlink':
        link = tmp_path / 'link.zip'
        link.symlink_to(original)
        original = link
    elif case == 'directory':
        original.unlink()
        original.mkdir()
    elif case == 'missing':
        original.unlink()
    elif case == 'empty':
        original.write_bytes(b'')
    elif case == 'existing':
        destination.parent.mkdir(parents=True)
        destination.write_bytes(b'left by hand\n')
    elif case == 'partial':
        destination.parent.mkdir(parents=True)
        destination.with_name(destination.name + '.part').write_bytes(b'interrupted\n')
    else:
        destination.parent.parent.mkdir(parents=True)
        destination.parent.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(ValueError, match=message):
        bea_io_raw.import_file(data_directory, kind, original, snapshot=snapshot)


@pytest.mark.parametrize('command', ['acquire', 'import_file', 'select_files'])
def test_a_symlinked_ancestor_of_the_snapshot_directory_is_refused(
        command, data_directory, tmp_path, monkeypatch):
    bea = Bea(monkeypatch)
    outside = tmp_path / 'outside'
    outside.mkdir()
    (data_directory / 'raw').mkdir(parents=True)
    (data_directory / 'raw' / 'bea').symlink_to(outside, target_is_directory=True)
    original = tmp_path / 'download.zip'
    original.write_bytes(BODIES['use-detail'])
    with pytest.raises(ValueError, match='symlink'):
        if command == 'acquire':
            bea_io_raw.acquire(data_directory, snapshot=SNAPSHOT)
        elif command == 'import_file':
            bea_io_raw.import_file(data_directory, 'use-detail', original, snapshot=SNAPSHOT)
        else:
            bea_io_raw.select_files(data_directory, SNAPSHOT)
    assert bea.requests == []
    assert list(outside.rglob('*')) == []


# Fix round 2.

def test_selection_refuses_a_symlinked_ancestor_that_points_at_the_recorded_files(
        data_directory, tmp_path, monkeypatch):
    placed = place(monkeypatch, data_directory, tmp_path)
    assert bea_io_raw.select_files(data_directory, SNAPSHOT) == placed
    elsewhere = tmp_path / 'elsewhere'
    (data_directory / 'raw' / 'bea').rename(elsewhere)
    (data_directory / 'raw' / 'bea').symlink_to(elsewhere, target_is_directory=True)
    # The copy holds both recorded files with their recorded bytes: only the symlink is wrong.
    assert sorted(path.name for path in bea_io_raw.snapshot_dir(
        data_directory, SNAPSHOT).iterdir()) == sorted(
        bea_io_raw.REGISTRY[kind].file_name for kind in bea_io_raw.KINDS)
    with pytest.raises(ValueError, match='symlink'):
        bea_io_raw.select_files(data_directory, SNAPSHOT)
