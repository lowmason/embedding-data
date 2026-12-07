import json
from datetime import UTC, datetime
from zipfile import ZipFile

import polars as pl
import pytest
from bea_fixtures import write_workbook
from test_oews_staffing_cells import FIELDS, registered
from tri_fixtures import seed_codes_bundle

from embedding_data import manifest, target_io
from embedding_data import oews_staffing_bundle as bundle
from embedding_data.oews_staffing_raw import import_release

def seed_fixture(tmp_path):
    data = tmp_path / 'data'
    run, pin = seed_codes_bundle(data, tmp_path / 'originals')
    directory = data / 'derived/codes' / run
    naics = pl.read_parquet(directory / 'naics_nodes.parquet').filter(pl.col('vintage') == 2022)
    soc = (
        pl.read_parquet(directory / 'soc_nodes.parquet')
        .filter(pl.col('vintage') == 2018, pl.col('level') == 'detailed')['code']
        .sort()
        .to_list()
    )
    layout = registered()
    template = layout['industries'][0]
    detail = layout['occupations'][0]
    layout['industries'] = []
    layout['occupations'] = [dict(detail, code=s, native_soc=s) for s in soc[:2]]
    layout.pop('member')
    sheets = layout.pop('sheets')
    layout.update(
        members={},
        archive_evidence={'archive/notes.xlsx': 'notes'},
        excluded_members={'archive/other.xlsx': 'ownership breakout'},
    )
    archive = tmp_path / 'oesm25in4.zip'
    with ZipFile(archive, 'w') as package:
        for grain, level in [(3, 'subsector'), (4, 'industry_group')]:
            code = naics.filter(pl.col('level') == level)['code'].sort()[0]
            layout['industries'].append(dict(template, native_naics=code, code=code, grain=grain))
            rows = [
                [code, 'group', '001', s, 'detail', v, r]
                for s, v, r in zip(soc[:2], ['10' if grain == 4 else '0', '*'], ['2.5', '-'])
            ]
            book = tmp_path / f'grain{grain}.xlsx'
            write_workbook(book, {'Data': [FIELDS, *rows]})
            member = 'archive/' + book.name
            package.write(book, member)
            layout['members'][member] = dict(sha256=manifest.sha256_file(book), sheets=sheets)
        notes = tmp_path / 'notes.txt'
        notes.write_bytes(b'fixture notes')
        package.write(notes, 'archive/notes.xlsx')
        package.writestr('archive/other.xlsx', b'excluded')
    layout['evidence']['notes']['sha256'] = manifest.sha256_file(notes)
    layout['archive_sha256'] = manifest.sha256_file(archive)
    layout_file = tmp_path / 'layout.json'
    target_io.write_json(layout_file, layout)
    receipt = import_release(data, archive, layout_file, datetime.now(UTC))
    return data, manifest.sha256_file(receipt), run, pin


def reseal(directory):
    outputs = directory / 'outputs.json'
    target_io.write_json(
        outputs, target_io.inventory(directory, list(json.loads(outputs.read_bytes())))
    )
    return manifest.sha256_file(outputs)


def test_bundle_is_exclusive_and_replays(tmp_path, monkeypatch):
    data, *pins = seed_fixture(tmp_path)
    other = tmp_path / 'other'
    monkeypatch.setattr(bundle.paths, 'DATA_DIR', other)
    first = bundle.build(data, 'first', *pins)
    pin = manifest.sha256_file(first / 'outputs.json')
    with pytest.raises(ValueError):
        bundle.build(data, 'first', *pins)
    assert manifest.sha256_file(first / 'outputs.json') == pin
    assert bundle.verify_bundle(data, 'first', pin)['verified']
    second = bundle.build(data, 'second', *pins)
    assert bundle.compare_runs(
        data, 'first', pin, 'second', manifest.sha256_file(second / 'outputs.json')
    )['equal']
    assert not other.exists()
    assert list(pl.read_parquet(first / 'source_cells.parquet')['member'].unique().sort()) == [
        'archive/grain3.xlsx',
        'archive/grain4.xlsx',
    ]


def test_replay_rejects_resealed_wrong_value(tmp_path):
    data, *pins = seed_fixture(tmp_path)
    directory = bundle.build(data, 'wrong', *pins)
    table = directory / 'staffing_targets_naics4.parquet'
    pl.read_parquet(table).with_columns(pl.col('value') + 1).write_parquet(table)
    with pytest.raises(ValueError, match='staffing_targets_naics4'):
        bundle.verify_bundle(data, 'wrong', reseal(directory))
    from embedding_data.oews_staffing import main

    assert (
        main(['verify', 'wrong', '--outputs-sha256', reseal(directory), '--data-dir', str(data)])
        == 1
    )


def test_replay_checks_raw_and_software(tmp_path, monkeypatch):
    data, *pins = seed_fixture(tmp_path)
    directory = bundle.build(data, 'run', *pins)
    pin = manifest.sha256_file(directory / 'outputs.json')
    original = bundle.freeze_software()
    with monkeypatch.context() as patch:
        patch.setattr(bundle, 'freeze_software', lambda: dict(original, python='different'))
        with pytest.raises(ValueError, match='software'):
            bundle.verify_bundle(data, 'run', pin)
    archive = next((data / 'raw/oews').rglob('oesm25in4.zip'))
    archive.write_bytes(archive.read_bytes() + b'changed')
    with pytest.raises(ValueError):
        bundle.verify_bundle(data, 'run', pin)


def test_cli_compares_substantive_records_and_requires_detached_pins(tmp_path, capsys):
    from embedding_data.oews_staffing import main

    data, release, codes, codes_pin = seed_fixture(tmp_path)
    common = ['--data-dir', str(data)]
    args = [
        *common,
        '--release-sha256',
        release,
        '--codes-run',
        codes,
        '--codes-outputs-sha256',
        codes_pin,
    ]
    for run in ('left', 'right'):
        assert main(['build', run, *args]) == 0
    root = data / bundle.ROOT
    left = manifest.sha256_file(root / 'left/outputs.json')
    right = root / 'right'
    output = right / 'outputs.json'
    assert main(['verify', 'left', *common, '--outputs-sha256', left]) == 0

    def compare(pin):
        return main(
            [
                'compare-runs',
                'left',
                'right',
                *common,
                '--left-sha256',
                left,
                '--right-sha256',
                pin,
            ]
        )

    assert compare(manifest.sha256_file(output)) == 0
    for name, field in [('inputs.json', 'release_sha256'), ('report.json', 'grains')]:
        file = right / name
        original = file.read_bytes()
        obj = json.loads(original)
        if field == 'grains':
            obj[field]['3']['pair_count'] += 1
        else:
            obj[field] = 'a' * 64
        target_io.write_json(file, obj)
        assert compare(reseal(right)) == 1
        assert json.loads(capsys.readouterr().out.splitlines()[-1])['differences'] == [name]
        file.write_bytes(original)
        reseal(right)
    assert compare('0' * 64) == 2
    with pytest.raises(SystemExit) as missing:
        main(['verify', 'left', '--outputs-sha256', left])
    assert missing.value.code == 2


def test_requires_complete_inventory_and_safe_names(tmp_path):
    data, *pins = seed_fixture(tmp_path)
    directory = bundle.build(data, 'run', *pins)
    outputs = directory / 'outputs.json'
    for key in ['rows', 'columns', 'schema']:
        original = outputs.read_bytes()
        records = json.loads(original)
        del records['source_cells.parquet'][key]
        target_io.write_json(outputs, records)
        with pytest.raises(ValueError, match='inventory'):
            bundle.verify_bundle(data, 'run', manifest.sha256_file(outputs))
        outputs.write_bytes(original)
    (directory / 'extra').mkdir()
    with pytest.raises(ValueError, match='artifact set'):
        bundle.verify_bundle(data, 'run', manifest.sha256_file(outputs))
    with pytest.raises(ValueError, match='unsafe'):
        bundle.verify_bundle(data, '../run', manifest.sha256_file(outputs))


def test_rechecks_before_publication(tmp_path, monkeypatch):
    data, *pins = seed_fixture(tmp_path)
    write = bundle._write

    def change_after_compute(*args):
        write(*args)
        archive = next((data / 'raw/oews').rglob('oesm25in4.zip'))
        archive.write_bytes(archive.read_bytes() + b'changed')

    monkeypatch.setattr(bundle, '_write', change_after_compute)
    with pytest.raises(ValueError):
        bundle.build(data, 'changed', *pins)
    assert [p.name for p in (data / bundle.ROOT).iterdir()] == ['changed.part']
    with pytest.raises(ValueError, match='already exists'):
        bundle.build(data, 'changed', *pins)


def test_authenticates_stage_four_source_parquet(tmp_path):
    data, *pins = seed_fixture(tmp_path)
    directory = bundle.build(data, 'run', *pins)
    upstream = json.loads((data / 'derived/codes' / pins[1] / 'inputs.json').read_bytes())
    source = data / upstream['source_parquet']['path']
    source.write_bytes(source.read_bytes() + b'changed')
    with pytest.raises(ValueError, match='Stage 4 source'):
        bundle.verify_bundle(data, 'run', manifest.sha256_file(directory / 'outputs.json'))


def test_software_pins_cover_the_standalone_import_closure():
    import subprocess
    import sys
    from importlib.metadata import distributions

    probe = (
        'import json, sys; import embedding_data.oews_staffing; '
        'print(json.dumps([m.__file__ for n,m in sys.modules.items() '
        "if n=='embedding_data' or n.startswith('embedding_data.')]))"
    )
    frozen = bundle.freeze_software()
    from pathlib import Path

    imported = json.loads(subprocess.check_output([sys.executable, '-c', probe], text=True))
    names = {Path(f).relative_to(bundle.paths.PROJECT_ROOT).as_posix() for f in imported}
    assert names | {'pyproject.toml', 'uv.lock'} == set(frozen['files'])
    assert frozen['dependencies'] == {d.metadata['Name']: d.version for d in distributions()}
    assert frozen['python'] == sys.version
