import hashlib
import json
import stat
from datetime import UTC, datetime
from zipfile import ZipFile, ZipInfo

import pytest
from bea_fixtures import write_workbook
from test_oews_staffing_cells import BASE, FIELDS, registered

from embedding_data import manifest
from embedding_data.oews_staffing_raw import import_release, read_release, records

def inputs(tmp_path, header=None, extra=None):
    layout = registered()
    evidence = tmp_path / 'notes.txt'
    evidence.write_text('fixture legend and identity notes')
    layout['evidence']['notes']['sha256'] = manifest.sha256_file(evidence)
    source = tmp_path / 'layout.json'
    source.write_text(json.dumps(layout))
    book = tmp_path / 'book.xlsx'
    write_workbook(book, {'Data': [header or FIELDS, BASE]})
    archive = tmp_path / 'oesm25in4.zip'
    with ZipFile(archive, 'w') as zipfile:
        zipfile.write(book, layout['member'])
        if extra:
            zipfile.writestr(extra, 'other')
    return archive, source, book


def test_import_preserves_exact_archive_and_workbook(tmp_path):
    root = tmp_path / 'data'
    archive, layout, book = inputs(tmp_path)
    receipt = import_release(root, archive, layout, datetime.now(UTC))
    assert json.loads(receipt.read_bytes())['archive_url'] == (
        'https://www.bls.gov/oes/special-requests/oesm25in4.zip'
    )
    pin = manifest.sha256_file(receipt)
    assert receipt == root / 'raw/oews/national-industry/may2025/release.json'
    stored = receipt.parent / archive.name
    assert stored.read_bytes() == archive.read_bytes()
    assert (
        json.loads(receipt.read_bytes())['member_sha256']
        == hashlib.sha256(book.read_bytes()).hexdigest()
    )
    assert read_release(root, pin) == (book.read_bytes(), json.loads(layout.read_bytes()))
    log = root / 'raw/manifest.jsonl'
    first = log.read_bytes()
    with pytest.raises(ValueError):
        import_release(root, archive, layout, datetime.now(UTC))
    assert log.read_bytes() == first and manifest.sha256_file(receipt) == pin
    log.write_bytes(first.replace(b'oews_staffing', b'other_import'))
    with pytest.raises(ValueError, match='metadata'):
        read_release(root, pin)
    log.write_bytes(first)
    for file in (stored, receipt.parent / 'layout.json', receipt.parent / 'evidence/notes.txt'):
        original = file.read_bytes()
        file.write_bytes(original + b' ')
        with pytest.raises(ValueError):
            read_release(root, pin)
        file.write_bytes(original)


def test_archive_and_layout_conflicts_fail(tmp_path):
    link = ZipInfo('redirect')
    link.external_attr = (stat.S_IFLNK | 0o777) << 16
    for i, (header, extra) in enumerate(
        [
            (FIELDS[:-1], None),
            (FIELDS + [FIELDS[0]], None),
            (None, '../unsafe'),
            (None, 'tables/book.xlsx'),
            (None, 'other.xlsx'),
            (None, link),
        ]
    ):
        root = tmp_path / str(i)
        if extra == 'tables/book.xlsx':
            with pytest.warns(UserWarning, match='Duplicate name'):
                archive, layout, _ = inputs(tmp_path, header, extra)
        else:
            archive, layout, _ = inputs(tmp_path, header, extra)
        with pytest.raises(ValueError):
            import_release(root, archive, layout, datetime.now(UTC))
        assert not list(root.rglob('may2025/release.json'))

    archive, layout, _ = inputs(tmp_path)
    with pytest.raises(ValueError, match='timezone'):
        import_release(tmp_path / 'naive', archive, layout, datetime(2025, 5, 1))
    (tmp_path / 'notes.txt').write_text('altered')
    with pytest.raises(ValueError, match='changed evidence'):
        import_release(tmp_path / 'changed', archive, layout, datetime.now(UTC))


def test_multi_workbook_archive_contract(tmp_path):
    archive, source, book = inputs(tmp_path)
    layout = json.loads(source.read_bytes())
    names = ['release/three.xlsx', 'release/four.xlsx']
    contents = {}
    for number, name in enumerate(names):
        write_workbook(book, {'Data': [FIELDS, [*BASE[:-2], str(number), '4.5']]})
        contents[name] = book.read_bytes()
    contents['release/description.xlsx'] = (tmp_path / 'notes.txt').read_bytes()
    contents['release/breakout.xlsx'] = b'unselected'
    with ZipFile(archive, 'w') as package:
        for name, body in contents.items():
            package.writestr(name, body)
    sheets = layout.pop('sheets')
    layout.pop('member')
    layout.update(
        members={
            name: dict(sha256=hashlib.sha256(contents[name]).hexdigest(), sheets=sheets)
            for name in names
        },
        excluded_members={'release/breakout.xlsx': 'ownership breakout'},
        archive_evidence={'release/description.xlsx': 'notes'},
        archive_sha256=manifest.sha256_file(archive),
    )
    source.write_text(json.dumps(layout))
    receipt = import_release(tmp_path / 'valid', archive, source, datetime.now(UTC))
    books, metadata = read_release(tmp_path / 'valid', manifest.sha256_file(receipt))
    assert books == {name: contents[name] for name in names}
    assert metadata == layout
    assert json.loads(receipt.read_bytes())['member_sha256s'] == {
        name: layout['members'][name]['sha256'] for name in names
    }
    assert [(m, s, r, row['raw_employment']) for m, s, r, row in records(books, layout)] == [
        (names[0], 'Data', 2, '0'),
        (names[1], 'Data', 2, '1'),
    ]
    for key in ['archive_sha256', 'member_sha256', 'archive_evidence', 'excluded_members']:
        changed = json.loads(source.read_bytes())
        if key == 'archive_sha256':
            changed[key] = '0' * 64
        elif key == 'member_sha256':
            changed['members'][names[-1]]['sha256'] = '0' * 64
        elif key == 'archive_evidence':
            changed['evidence']['notes']['sha256'] = hashlib.sha256(b'other notes').hexdigest()
            (tmp_path / 'notes.txt').write_bytes(b'other notes')
        else:
            changed[key] = {}
        candidate = tmp_path / (key + '.json')
        candidate.write_text(json.dumps(changed))
        with pytest.raises(ValueError):
            import_release(tmp_path / key, archive, candidate, datetime.now(UTC))
        (tmp_path / 'notes.txt').write_bytes(contents['release/description.xlsx'])
