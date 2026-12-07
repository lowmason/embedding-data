'''Immutable evidence and source bytes for the May 2025 OEWS staffing release.'''

import json
import re
import stat
from dataclasses import replace
from datetime import datetime
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import fastexcel

from embedding_data import manifest, paths, target_io
from embedding_data.geography_references import safe_path

ROOT = 'raw/oews/national-industry'
ARCHIVE = 'oesm25in4.zip'
URL = 'https://www.bls.gov/oes/special-requests/' + ARCHIVE
FIELDS = (
    'native_naics',
    'native_industry_type',
    'native_ownership',
    'native_soc',
    'native_soc_type',
    'raw_employment',
    'raw_rse',
)


def _relative(name):
    if (
        not isinstance(name, str)
        or '\\' in name
        or ':' in name
        or any(p in ('', '.', '..') for p in name.split('/'))
    ):
        raise ValueError(f'unsafe relative path {name!r}')
    return name


def _member(source, layout):
    with ZipFile(BytesIO(source)) as archive:
        names = set()
        books = []
        for info in archive.infolist():
            name = _relative(info.filename.removesuffix('/'))
            if name in names or stat.S_ISLNK(info.external_attr >> 16):
                raise ValueError('duplicate or symlink archive member')
            names.add(name)
            if not info.is_dir() and name.lower().endswith('.xlsx'):
                books.append(name)
        if 'members' in layout:
            if 'member' in layout or sha256(source).hexdigest() != layout['archive_sha256']:
                raise ValueError('inconsistent archive identity')
            selected = layout['members']
            evidence = layout['archive_evidence']
            excluded = layout['excluded_members']
            registered = [*selected, *evidence, *excluded]
            if not selected or sorted(books) != sorted(registered):
                raise ValueError('ambiguous or missing workbook member')
            for name, key in evidence.items():
                if sha256(archive.read(name)).hexdigest() != layout['evidence'][key]['sha256']:
                    raise ValueError('changed embedded workbook evidence')
            workbooks = {name: archive.read(name) for name in selected}
            if any(
                sha256(body).hexdigest() != selected[name]['sha256']
                for name, body in workbooks.items()
            ):
                raise ValueError('changed registered workbook member')
            return workbooks
        if books != [layout['member']]:
            raise ValueError('ambiguous or missing workbook member')
        return archive.read(books[0])


def records(workbook, layout):
    '''Yield physical row locators with the registered source fields.'''
    if 'members' in layout:
        if not isinstance(workbook, dict) or workbook.keys() != layout['members'].keys():
            raise ValueError('missing registered workbook')
        for member, spec in layout['members'].items():
            yield from _records(workbook[member], layout, member, spec['sheets'])
    else:
        yield from _records(workbook, layout, layout['member'], layout['sheets'])


def _records(workbook, layout, member, sheets):
    book = fastexcel.read_excel(workbook)
    if not sheets:
        raise ValueError('no registered data sheets')
    for name, tab in sheets.items():
        columns = tab['columns']
        if set(columns) != set(FIELDS):
            raise ValueError('missing registered fields')
        rows = book.load_sheet(name, header_row=None, skip_rows=0, dtypes='string').to_polars()
        header_row = tab['header_row']
        if type(header_row) is not int or not 1 <= header_row <= rows.height:
            raise ValueError('invalid header row')
        headers = rows.row(header_row - 1)
        indices = {}
        for field, label in columns.items():
            if (
                field == 'raw_rse'
                and label is None
                and layout.get('rse_absence_evidence') in layout['evidence']
            ):
                continue
            if not label or headers.count(label) != 1 or headers.index(label) in indices.values():
                raise ValueError(f'{name}: missing or duplicated header {label!r}')
            indices[field] = headers.index(label)
        for number, row in enumerate(rows.slice(header_row).iter_rows(), header_row + 1):
            if any(value is not None for value in row):
                yield (
                    member,
                    name,
                    number,
                    {field: row[indices[field]] if field in indices else None for field in FIELDS},
                )


def _evidence(layout):
    if (
        not layout.get('release')
        or not layout.get('revision')
        or layout.get('legend') not in layout['evidence']
    ):
        raise ValueError('missing release, revision or registered legend')
    documents = {}
    for record in layout['evidence'].values():
        path = _relative(record['path'])
        if not record.get('locator') or not re.fullmatch('[a-f0-9]{64}', record['sha256']):
            raise ValueError('invalid evidence locator or hash')
        if path in documents and documents[path] != record['sha256']:
            raise ValueError('conflicting evidence pins')
        documents[path] = record['sha256']
    return documents


def _read_input(file):
    safe_path(file, Path(file.anchor) if file.is_absolute() else Path.cwd())
    return file.read_bytes()


def import_release(data_dir: Path, archive: Path, layout: Path, acquired_at: datetime) -> Path:
    if acquired_at.utcoffset() is None:
        raise ValueError('acquired_at must be timezone-aware')
    raw = data_dir / 'raw'
    log = paths.manifest_path(data_dir)
    safe_path(log, data_dir)
    final, stage = target_io.stage(data_dir / ROOT, 'may2025', data_dir)
    contents = {ARCHIVE: _read_input(archive), 'layout.json': _read_input(layout)}
    registered = json.loads(contents['layout.json'])
    try:
        workbook = _member(contents[ARCHIVE], registered)
        for _ in records(workbook, registered):
            pass
        for name, pin in _evidence(registered).items():
            body = target_io.relative_file(layout.parent, name).read_bytes()
            if sha256(body).hexdigest() != pin:
                raise ValueError(f'changed evidence {name}')
            contents['evidence/' + name] = body
    except (KeyError, BadZipFile, fastexcel.FastExcelError) as error:
        raise ValueError('invalid archive or release layout') from error
    for name, body in contents.items():
        file = target_io.relative_file(stage, name)
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(body)
    receipt = dict(
        archive_url=URL,
        release=registered['release'],
        revision=registered['revision'],
        acquired_at=acquired_at.isoformat(),
        **_member_receipt(workbook, registered),
        files=target_io.inventory(stage, list(contents)),
    )
    target_io.write_json(stage / 'release.json', receipt)
    entries = []
    for name in [*contents, 'release.json']:
        entry = manifest.describe_file(
            stage / name,
            raw,
            retrieved_at=acquired_at,
            client='oews_staffing',
            client_version='1',
            source_url=URL if name == ARCHIVE else None,
        )
        entries.append(replace(entry, path=(final / name).relative_to(raw).as_posix()))
    manifest.check_appendable(log, entries)
    stage.rename(final)
    manifest.append_entries(log, entries)
    return final / 'release.json'


def _member_receipt(workbook, layout):
    if 'members' in layout:
        return {
            'member_sha256s': {name: sha256(body).hexdigest() for name, body in workbook.items()}
        }
    return {'member': layout['member'], 'member_sha256': sha256(workbook).hexdigest()}


def read_release(data_dir: Path, release_sha256: str) -> tuple[bytes | dict[str, bytes], dict]:
    directory = target_io.relative_file(data_dir, ROOT + '/may2025')
    file = target_io.relative_file(directory, 'release.json')
    log = paths.manifest_path(data_dir)
    safe_path(log, data_dir)
    if manifest.sha256_file(file) != release_sha256:
        raise ValueError('changed release receipt')
    try:
        receipt = json.loads(file.read_bytes())
        for name in ['release.json', *receipt['files']]:
            member_file = target_io.relative_file(directory, name)
            entry = manifest.entry_for(log, member_file)
            expected = manifest.describe_file(
                member_file,
                log.parent,
                retrieved_at=datetime.fromisoformat(receipt['acquired_at']),
                client='oews_staffing',
                client_version='1',
                source_url=URL if name == ARCHIVE else None,
            )
            if entry != expected:
                raise ValueError('changed release manifest metadata')
        files = {**receipt['files'], 'release.json': target_io.file_record(file)}
        target_io.verify_inventory(directory, files, set(files))
        layout = json.loads((directory / 'layout.json').read_bytes())
        document_pins = _evidence(layout)
        if (
            set(receipt['files'])
            != {ARCHIVE, 'layout.json', *('evidence/' + p for p in document_pins)}
            or any(files['evidence/' + p]['sha256'] != pin for p, pin in document_pins.items())
            or receipt['archive_url'] != URL
            or any(receipt[k] != layout[k] for k in ('release', 'revision'))
        ):
            raise ValueError('inconsistent registered release')
        workbook = _member((directory / ARCHIVE).read_bytes(), layout)
        if any(receipt[k] != v for k, v in _member_receipt(workbook, layout).items()):
            raise ValueError('changed workbook member')
    except (KeyError, BadZipFile, FileNotFoundError) as error:
        raise ValueError('incomplete release') from error
    return workbook, layout
