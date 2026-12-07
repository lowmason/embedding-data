import hashlib
import importlib.util
import json
from pathlib import Path

import polars as pl
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts/reconcile_stage38_oews_staffing.py'


def checker():
    spec = importlib.util.spec_from_file_location('independent', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    'case',
    [
        'source_cells',
        'pair_count',
        'release_sha256',
        'source_cells.schema',
        'cell_inventory_naics3',
        'staffing_targets_naics4',
        'precision',
        'occupations',
    ],
)
def test_independent_reconciler_checks_resealed_evidence(tmp_path, case):
    module = checker()
    from test_oews_staffing_bundle import seed_fixture

    from embedding_data.oews_staffing_bundle import build
    from embedding_data.target_io import file_record

    data, release, codes, codes_pin = seed_fixture(tmp_path)
    run = 'independent'
    directory = build(data, run, release, codes, codes_pin)
    inventory = directory / 'outputs.json'

    def run_check():
        return module.reconcile(data, run, digest(inventory), release, codes, codes_pin)

    assert run_check()['mismatches'] == []
    changes = {
        'source_cells': ('employment_status', 'suppressed'),
        'cell_inventory_naics3': ('rse_status', 'unavailable'),
        'staffing_targets_naics4': ('value', 0.5),
    }
    if case == 'source_cells.schema':
        artifact = directory / 'source_cells.parquet'
        pl.read_parquet(artifact).with_columns(
            pl.col('employment').cast(pl.Float64)
        ).write_parquet(artifact)
    elif case in changes:
        artifact = directory / (case + '.parquet')
        column, value = changes[case]
        pl.read_parquet(artifact).with_columns(pl.lit(value).alias(column)).write_parquet(artifact)
    else:
        artifact = directory / ('report.json' if case != 'release_sha256' else 'inputs.json')
        value = json.loads(artifact.read_bytes())
        if case == 'pair_count':
            value['grains']['4'][case] += 1
        elif case == 'precision':
            value['grains']['3'][case]['with_rse'] += 1
        elif case == 'occupations':
            rows = value['grains']['4'][case]
            rows[next(iter(rows))]['released_jobs'] += 1
        else:
            value[case] = 'f' * 64
        artifact.write_text(json.dumps(value))
    records = json.loads(inventory.read_bytes())
    records[artifact.name] = file_record(artifact)
    inventory.write_text(json.dumps(records))
    assert any(case in issue['check'] for issue in run_check()['mismatches'])


@pytest.mark.parametrize('case', ['raw_manifest', 'upstream_raw', 'stage4_summary'])
def test_reconciler_authenticates_inputs(tmp_path, case):
    from test_oews_staffing_bundle import seed_fixture

    from embedding_data.oews_staffing_bundle import build

    data, release, codes, codes_pin = seed_fixture(tmp_path)
    directory = build(data, 'input_check', release, codes, codes_pin)
    upstream = json.loads((data / 'derived/codes' / codes / 'inputs.json').read_bytes())
    if case == 'raw_manifest':
        manifest = data / 'raw/manifest.jsonl'
        rows = [json.loads(line) for line in manifest.read_text().splitlines()]
        next(row for row in rows if row['path'].startswith('oews/'))['client'] = 'other'
        manifest.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    elif case == 'upstream_raw':
        (data / 'raw' / upstream['raw'][0]['path']).write_bytes(b'changed')
    else:
        (data / upstream['source_parquet']['path']).write_bytes(b'changed')
    with pytest.raises(ValueError):
        checker().reconcile(
            data, 'input_check', digest(directory / 'outputs.json'), release, codes, codes_pin
        )


def test_reconciler_reads_related_sheet_and_string_parts(tmp_path):
    from io import BytesIO
    from zipfile import ZipFile

    from bea_fixtures import DOCUMENT_RELATIONSHIPS, NAMESPACE, RawCell, Stored, write_workbook
    from test_oews_staffing_cells import FIELDS

    book = tmp_path / 'shared.xlsx'
    write_workbook(
        book,
        {
            'Data': [
                FIELDS,
                [
                    RawCell(' t="s"', '<v>0</v>'),
                    'group',
                    '001',
                    '11-1011',
                    'detail',
                    Stored('10.0'),
                    Stored('2.50'),
                ],
            ]
        },
    )
    rewritten = BytesIO()
    with ZipFile(book) as original, ZipFile(rewritten, 'w') as modified:
        for name in original.namelist():
            body = original.read(name)
            if name == 'xl/_rels/workbook.xml.rels':
                body = (
                    body.decode()
                    .replace('worksheets/sheet1.xml', '/xl/worksheets/data.xml')
                    .replace(
                        '</Relationships>',
                        f'<Relationship Id="custom" '
                        f'Type="{DOCUMENT_RELATIONSHIPS}/sharedStrings" Target="strings.xml"/>'
                        '</Relationships>',
                    )
                    .encode()
                )
            if name == 'xl/worksheets/sheet1.xml':
                name = 'xl/worksheets/data.xml'
            modified.writestr(name, body)
        modified.writestr(
            'xl/strings.xml',
            f'<sst xmlns="{NAMESPACE}"><si><r><t>31</t></r><r><t>11</t></r></si></sst>',
        )
    spec = {'sheets': {'Data': {'header_row': 1, 'columns': dict(zip(FIELDS, FIELDS))}}}
    (row,) = checker().workbook_rows(rewritten.getvalue(), 'a/book.xlsx', spec)
    assert [
        row[k]
        for k in (
            'native_naics',
            'native_ownership',
            'raw_employment',
            'raw_rse',
            'member',
            'sheet',
            'excel_row',
        )
    ] == ['3111', '001', '10', '2.5', 'a/book.xlsx', 'Data', 2]


def test_reads_authenticated_json_bytes_once(tmp_path, monkeypatch):
    original = tmp_path / 'release.json'
    original.write_text('{"release": "original"}')
    replacement = tmp_path / 'replacement'
    replacement.write_text('{"release": "replaced"}')
    pin = digest(original)
    open_path = Path.open

    def replace_after_open(path, *args, **kwargs):
        stream = open_path(path, *args, **kwargs)
        if path == original and replacement.exists():
            replacement.replace(original)
        return stream

    monkeypatch.setattr(Path, 'open', replace_after_open)
    assert checker().read_json(original, pin) == {'release': 'original'}


def test_accepts_legacy_stage4_manifest_date(tmp_path):
    from test_oews_staffing_bundle import seed_fixture

    data, _, codes, codes_pin = seed_fixture(tmp_path)
    upstream = json.loads((data / 'derived/codes' / codes / 'inputs.json').read_bytes())
    legacy = next(row['path'] for row in upstream['raw'] if row['through_date'] is None)
    manifest = data / 'raw/manifest.jsonl'
    rows = [json.loads(line) for line in manifest.read_text().splitlines()]
    next(row for row in rows if row['path'] == legacy).pop('through_date')
    manifest.write_text(''.join(json.dumps(row) + '\n' for row in rows))
    assert checker().load_codes(data, codes, codes_pin)


@pytest.mark.parametrize('section', ['inputs', 'report', 'grains', 'naics3'])
def test_cli_rejects_non_object_json(tmp_path, section):
    import subprocess
    import sys

    from test_oews_staffing_bundle import reseal, seed_fixture

    from embedding_data.oews_staffing_bundle import build

    data, release, codes, codes_pin = seed_fixture(tmp_path)
    directory = build(data, 'malformed', release, codes, codes_pin)
    path = directory / ('inputs.json' if section == 'inputs' else 'report.json')
    value = json.loads(path.read_bytes())
    if section == 'grains':
        value['grains'] = ['3', '4']
    elif section == 'naics3':
        value['grains']['3'] = []
    else:
        value = []
    path.write_text(json.dumps(value))
    reseal(directory)
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            'malformed',
            '--data-dir',
            str(data),
            '--release-sha256',
            release,
            '--codes-run',
            codes,
            '--codes-outputs-sha256',
            codes_pin,
            '--outputs-sha256',
            digest(directory / 'outputs.json'),
        ],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 2
    assert 'object' in json.loads(result.stderr)['error']


def test_rejects_replaced_inventoried_report(tmp_path, monkeypatch):
    from test_oews_staffing_bundle import seed_fixture

    from embedding_data.oews_staffing_bundle import build

    data, release, codes, codes_pin = seed_fixture(tmp_path)
    directory = build(data, 'replacement', release, codes, codes_pin)
    module = checker()
    original = module.read_json

    def replace_before_parsing(path, pin=None):
        if path == directory / 'report.json':
            path.write_bytes(path.read_bytes() + b' ')
        return original(path, pin)

    monkeypatch.setattr(module, 'read_json', replace_before_parsing)
    with pytest.raises(ValueError, match='pin differs for report.json'):
        module.reconcile(
            data, 'replacement', digest(directory / 'outputs.json'), release, codes, codes_pin
        )


@pytest.mark.parametrize(
    'table', ['source_cells', 'cell_inventory_naics3', 'cell_inventory_naics4']
)
@pytest.mark.parametrize(
    ('field', 'expected', 'actual', 'expected_status', 'actual_status', 'differences'),
    [
        ('raw_rse', '40.799999999999997', '40.8', 'numeric', 'numeric', []),
        ('raw_rse', '40.799999999999997', '40.800000000000004', 'numeric', 'numeric', ['raw_rse']),
        ('raw_rse', '01', '1', 'suppressed', 'suppressed', ['raw_rse']),
        ('raw_rse', '*', '-', 'suppressed', 'suppressed', ['raw_rse']),
        ('raw_rse', '40.80', '40.8', 'numeric', 'unavailable', ['raw_rse', 'rse_status']),
        ('raw_rse', '40.80', '*', 'numeric', 'numeric', ['raw_rse']),
        ('raw_employment', '40.0', '40', 'numeric', 'numeric', ['raw_employment']),
    ],
)
def test_raw_field_comparison(
    tmp_path, table, field, expected, actual, expected_status, actual_status, differences
):
    module = checker()
    schema = module.table_schema(table)
    original = dict.fromkeys(schema)
    original.update(
        member='book.xlsx',
        sheet='Data',
        excel_row=2,
        naics_node_id='industry',
        soc_node_id='occupation',
        rse_status=expected_status,
    )
    original[field] = expected
    row = dict(original, rse_status=actual_status)
    row[field] = actual
    pl.DataFrame([row], schema=schema).write_parquet(tmp_path / (table + '.parquet'))
    keys = (
        ('member', 'sheet', 'excel_row')
        if table == 'source_cells'
        else ('naics_node_id', 'soc_node_id')
    )
    issues = []
    module.compare_rows(tmp_path, table, [original], keys, issues)
    assert [issue['fields'] for issue in issues] == ([differences] if differences else [])


@pytest.mark.parametrize('missing', ['industry_evidence', 'raw_rse'])
def test_row_comparison_distinguishes_missing_field_from_null(tmp_path, missing):
    module = checker()
    schema = module.table_schema('source_cells')
    stored = dict.fromkeys(schema)
    stored.update(member='book.xlsx', sheet='Data', excel_row=2, rse_status='numeric')
    pl.DataFrame([stored], schema=schema).write_parquet(tmp_path / 'source_cells.parquet')
    expected = stored.copy()
    del expected[missing]
    issues = []
    module.compare_rows(
        tmp_path, 'source_cells', [expected], ('member', 'sheet', 'excel_row'), issues
    )
    assert [issue['fields'] for issue in issues] == [[missing]]
