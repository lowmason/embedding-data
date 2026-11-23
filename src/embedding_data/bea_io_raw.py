'''BEA input-output raw files: the registry, the raw layout, acquisition, import and selection.

Two files feed Stage 15: BEA's iTables archive of the 2017 benchmark detail tables
(`use-detail`) and BEA's "Industry and Commodity Codes and NAICS Concordance"
(`concordance`). Raw files are immutable and live under
`raw/bea/input-output/<snapshot, ISO>/<BEA file name>`, so a later download lands beside the
earlier one under its own date. BEA states no "processed as of" date, so `through_date`
stays null.

`acquire` is the only network call. `import_file` records a file that the owner downloaded in
a browser, with its retrieval time flagged as a proxy. `select_files` picks the two recorded
files under one snapshot date.
'''

import json
import os
import shutil
from dataclasses import asdict, dataclass, replace
from datetime import UTC, date, datetime
from importlib.metadata import version
from pathlib import Path

import httpx

from embedding_data import manifest, paths
from embedding_data.geography_references import occupied, safe_path

SOURCE = 'bea'
SUBDIR = 'input-output'
KINDS = ('use-detail', 'concordance')
# BEA answered 200 to this descriptive user agent when Task 1 read it (2026-11-23).
USER_AGENT = 'embedding-data BEA acquisition'
TIMEOUT = httpx.Timeout(600.0, connect=15.0)
CHUNK_SIZE = 1024 * 1024


@dataclass(frozen=True)
class RawFile:
    '''A registered raw file. `url` is None when no URL serves it with a `Content-Length`.'''

    url: str | None
    file_name: str


REGISTRY: dict[str, RawFile] = {
    'use-detail': RawFile(
        url='https://apps.bea.gov/industry/iTables%20Static%20Files/AllTablesIO.zip',
        file_name='AllTablesIO.zip'),
    'concordance': RawFile(
        url='https://www.bea.gov/sites/default/files/2023-10/'
            'BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx',
        file_name='BEA-Industry-and-Commodity-Codes-and-NAICS-Concordance.xlsx'),
}

# A module global that is looked up at call time, so tests can fix the date.
today = date.today


def snapshot_dir(data_dir: Path, snapshot: date) -> Path:
    return paths.raw_dir(data_dir, SOURCE) / SUBDIR / snapshot.isoformat()


def raw_path(data_dir: Path, kind: str, snapshot: date) -> Path:
    '''The registered destination of a kind's file under one snapshot date.'''
    if kind not in REGISTRY:
        raise ValueError('unknown raw file kind')
    return snapshot_dir(data_dir, snapshot) / REGISTRY[kind].file_name


def make_client(transport: httpx.BaseTransport | None = None) -> httpx.Client:
    '''A client that asks BEA for the unencoded bytes of each file.'''
    return httpx.Client(
        follow_redirects=True,
        headers={'User-Agent': USER_AGENT, 'Accept-Encoding': 'identity'},
        timeout=TIMEOUT,
        transport=transport,
    )


def _partial(destination: Path) -> Path:
    return destination.with_name(destination.name + '.part')


def _recorded(manifest_path: Path, file: Path) -> bool:
    path = file.relative_to(manifest_path.parent).as_posix()
    return any(entry.path == path for entry in manifest.read_manifest(manifest_path))


def _verify(manifest_path: Path, file: Path) -> None:
    '''Refuse a raw file that the manifest does not record, or whose bytes changed.'''
    if not _recorded(manifest_path, file):
        raise ValueError('raw file is not recorded')
    try:
        manifest.entry_for(manifest_path, file)
    except ValueError:
        raise ValueError('raw file changed') from None


def _present(data_dir: Path, destination: Path) -> bool:
    '''Whether a recorded, intact file holds destination. Refuse every other occupied state.'''
    manifest_path = paths.manifest_path(data_dir)
    safe_path(destination, data_dir)
    if occupied(_partial(destination)):
        raise ValueError('interrupted raw download exists')
    if occupied(destination):
        _verify(manifest_path, destination)
        return True
    if _recorded(manifest_path, destination):
        raise ValueError('recorded raw file is missing')
    return False


def _describe(data_dir: Path, partial: Path, destination: Path,
              **provenance) -> manifest.ManifestEntry:
    '''The manifest entry of the bytes in partial, under destination's path.'''
    entry = manifest.describe_file(
        partial, partial.parent, retrieved_at=datetime.now(UTC), **provenance)
    raw_root = paths.manifest_path(data_dir).parent
    return replace(entry, path=destination.relative_to(raw_root).as_posix())


def _publish(data_dir: Path, partial: Path, destination: Path,
             entry: manifest.ManifestEntry) -> None:
    '''Link partial to destination without replacing anything, then record it.'''
    manifest_path = paths.manifest_path(data_dir)
    manifest.check_appendable(manifest_path, [entry])
    safe_path(destination, data_dir)
    if occupied(destination):
        raise ValueError('raw destination appeared during publication')
    os.link(partial, destination)
    manifest.append_entries(manifest_path, [entry])


def _download(client: httpx.Client, data_dir: Path, url: str, destination: Path) -> None:
    '''Stream url into an exclusive `.part`, check its length, then publish and record it.'''
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = _partial(destination)
    output = partial.open('xb')  # If this fails, this call does not own the partial.
    try:
        with output, client.stream('GET', url) as response:
            response.raise_for_status()
            if response.headers.get('Content-Encoding', 'identity') != 'identity':
                raise ValueError('encoded download')
            expected = response.headers.get('Content-Length')
            if expected is None:
                raise ValueError('download has no Content-Length')
            # A recorded empty file would be kept by every later acquire, and import_file
            # refuses an occupied destination, so the kind could never be filled.
            if int(expected) == 0:
                raise ValueError('empty download')
            for chunk in response.iter_raw(CHUNK_SIZE):
                output.write(chunk)
        if response.num_bytes_downloaded != int(expected):
            raise httpx.RemoteProtocolError(
                'download length differs from its Content-Length', request=response.request)
        entry = _describe(
            data_dir, partial, destination, client='httpx', client_version=version('httpx'),
            source_url=url, through_date=None)
        _publish(data_dir, partial, destination, entry)
    finally:
        partial.unlink(missing_ok=True)


def acquire(data_dir: Path, *, snapshot: date) -> dict:
    '''Download each registered file that is not on disk yet. The network command.

    BEA states no date, so the snapshot is the day of the download and must be today. Every
    destination is checked before any download: a recorded, intact file is kept, and an
    unrecorded file, a recorded file that is missing or changed, a `.part` or a symlink is
    refused. A kind without a URL is listed for `import_file`.
    '''
    if snapshot != today():
        raise ValueError('acquire takes only the date of the download')
    safe_path(paths.manifest_path(data_dir), data_dir)
    destinations = {kind: raw_path(data_dir, kind, snapshot) for kind in KINDS}
    present = {kind: _present(data_dir, destinations[kind]) for kind in KINDS}
    result = {'downloaded': [], 'kept': [], 'import_required': []}
    wanted = []
    for kind in KINDS:
        if present[kind]:
            result['kept'].append(destinations[kind])
        elif REGISTRY[kind].url is None:
            result['import_required'].append(kind)
        else:
            wanted.append(kind)
    if wanted:
        with make_client() as client:
            for kind in wanted:
                _download(client, data_dir, REGISTRY[kind].url, destinations[kind])
                result['downloaded'].append(destinations[kind])
    return result


def import_file(data_dir: Path, kind: str, original: Path, *, snapshot: date) -> Path:
    '''Record the exact bytes of a file that the owner downloaded in a browser. Offline.'''
    destination = raw_path(data_dir, kind, snapshot)
    if snapshot > today():
        raise ValueError('snapshot date is after today')
    original = Path(original)
    if original.is_symlink() or not original.is_file():
        raise ValueError('import source is not a regular file')
    if original.stat().st_size == 0:
        raise ValueError('import source is empty')
    safe_path(paths.manifest_path(data_dir), data_dir)
    safe_path(destination, data_dir)
    partial = _partial(destination)
    if occupied(destination) or occupied(partial):
        raise ValueError('raw destination already exists')
    expected = manifest.sha256_file(original)
    destination.parent.mkdir(parents=True, exist_ok=True)
    output = partial.open('xb')  # If this fails, this call does not own the partial.
    try:
        with output, original.open('rb') as source:
            shutil.copyfileobj(source, output)
        entry = _describe(
            data_dir, partial, destination, client='manual-import',
            client_version=version('embedding-data'), proxies=('retrieved_at',),
            through_date=None)
        if entry.sha256 != expected:
            raise ValueError('the copy differs from the original')
        _publish(data_dir, partial, destination, entry)
    finally:
        partial.unlink(missing_ok=True)
    return destination


def select_files(data_dir: Path, snapshot: date) -> dict[str, Path]:
    '''The two recorded, intact files under one snapshot date, keyed by kind.'''
    manifest_path = paths.manifest_path(data_dir)
    directory = snapshot_dir(data_dir, snapshot)
    selected = {kind: raw_path(data_dir, kind, snapshot) for kind in KINDS}
    safe_path(directory, data_dir)
    if not directory.is_dir() or sorted(entry.name for entry in directory.iterdir()) != sorted(
            file.name for file in selected.values()):
        raise ValueError('missing or extra raw file')
    for file in selected.values():
        safe_path(file, data_dir)
        if not file.is_file():
            raise ValueError('missing or extra raw file')
        _verify(manifest_path, file)
    return selected


def citations(data_dir: Path, files: dict[str, Path]) -> list[dict]:
    '''Verified manifest entries of files, as JSON reads them back, sorted by path.'''
    manifest_path = paths.manifest_path(data_dir)
    entries = [
        json.loads(json.dumps(asdict(manifest.entry_for(manifest_path, file))))
        for file in files.values()
    ]
    return sorted(entries, key=lambda entry: entry['path'])
