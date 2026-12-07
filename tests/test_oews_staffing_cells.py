import json
from copy import deepcopy
from pathlib import Path

import polars as pl
import pytest
from bea_fixtures import write_workbook
from tri_fixtures import seed_codes_bundle

from embedding_data.oews_staffing_cells import classify_cells, load_codes

FIELDS = [
    'native_naics',
    'native_industry_type',
    'native_ownership',
    'native_soc',
    'native_soc_type',
    'raw_employment',
    'raw_rse',
]
BASE = ['311100', 'group', '001', '11-1011', 'detail', '0', '2.5']


def registered():
    industry = dict(
        native_naics='311100',
        native_industry_type='group',
        native_ownership='001',
        grain=4,
        code='3111',
        disposition='exact',
        evidence='notes',
        reason='default national scope, nonoverlapping',
        nonoverlap=True,
    )
    return dict(
        member='tables/book.xlsx',
        release='May 2025',
        revision='fixture original',
        legend='notes',
        sheets={'Data': {'header_row': 1, 'columns': dict(zip(FIELDS, FIELDS))}},
        industries=[
            industry,
            dict(industry, native_ownership='002', disposition='narrow_ownership'),
            dict(industry, native_industry_type='special', disposition='special_group'),
        ],
        occupations=[
            dict(
                native_soc='11-1011',
                native_soc_type='detail',
                code='11-1011',
                disposition='exact',
                evidence='notes',
                reason='exact detailed',
            ),
            dict(
                native_soc='11-1011',
                native_soc_type='broad',
                disposition='broad_soc',
                evidence='notes',
                reason='aggregate',
            ),
        ],
        statuses={f: {'*': 'suppressed', '-': 'unavailable'} for f in ('employment', 'rse')},
        evidence={'notes': {'locator': 'fixture notes, p. 1', 'path': 'notes.txt'}},
    )


def classify(tmp_path, rows, layout=None):
    file = tmp_path / 'fixture.xlsx'
    write_workbook(file, {'Data': [FIELDS, *rows]})
    nodes = pl.DataFrame(
        {
            'system': ['naics', 'naics', 'soc'],
            'vintage': [2022, 2022, 2018],
            'level': ['subsector', 'industry_group', 'detailed'],
            'code': ['311', '3111', '11-1011'],
        }
    ).with_columns(node_id=pl.concat_str('system', 'vintage', 'level', 'code', separator=':'))
    return classify_cells(file.read_bytes(), layout or registered(), nodes.head(2), nodes.tail(1))


def test_identity_requires_level_scope_and_membership(tmp_path):
    rows = [
        BASE,
        [BASE[0], 'wrong', *BASE[2:]],
        [*BASE[:2], '002', *BASE[3:]],
        [BASE[0], 'special', *BASE[2:]],
        [*BASE[:4], 'broad', *BASE[5:]],
    ]
    cells = classify(tmp_path, rows)
    assert cells['disposition'].to_list() == [
        'eligible',
        'unmapped_industry',
        'narrow_ownership',
        'special_group',
        'broad_soc',
    ]
    assert cells.row(0, named=True)['naics_node_id'] == 'naics:2022:industry_group:3111'
    assert cells['native_ownership'].to_list()[0] == '001'
    assert cells['excel_row'].to_list() == list(range(2, 7))
    with pytest.raises(ValueError, match='duplicate eligible'):
        classify(tmp_path, [BASE, BASE])
    layout = registered()
    layout['industries'][0]['code'] = '3222'
    assert classify(tmp_path, [BASE], layout)['disposition'].item() == 'unmapped_industry'
    layout = registered()
    layout['industries'][0]['nonoverlap'] = False
    with pytest.raises(ValueError, match='nonoverlap'):
        classify(tmp_path, [BASE], layout)


def test_statuses_preserve_zero_and_fail_closed(tmp_path):
    rows = [
        [*BASE[:2], '002', *BASE[3:5], v, r] for v, r in [('0', '2.5'), ('*', '-'), ('-', '*')]
    ]
    cells = classify(tmp_path, rows)
    assert cells['employment'].to_list() == [0, None, None]
    assert cells['employment_status'].to_list() == ['numeric', 'suppressed', 'unavailable']
    assert cells['employment_rse_pct'].to_list() == [2.5, None, None]
    assert cells['rse_status'].to_list() == ['numeric', 'unavailable', 'suppressed']
    for v, r in [('?', '-'), ('-', '?'), ('NaN', '0'), ('0', 'Inf'), ('1.5', '0')]:
        with pytest.raises(ValueError):
            classify(tmp_path, [[*BASE[:5], v, r]])
    layout = deepcopy(registered())
    layout['sheets']['Data']['columns']['raw_rse'] = None
    layout['rse_absence_evidence'] = 'notes'
    assert classify(tmp_path, [BASE], layout)['rse_status'].item() == 'unavailable'


def test_code_reference_requires_detached_and_table_pins(tmp_path):
    data = tmp_path / 'data'
    run, pin = seed_codes_bundle(data, tmp_path / 'originals')
    naics, soc = load_codes(data, run, pin)
    assert set(naics['level']) == {'industry_group', 'subsector'}
    assert set(soc['level']) == {'detailed'}
    with pytest.raises(ValueError):
        load_codes(data, run, '0' * 64)
    nodes = data / 'derived/codes' / run / 'soc_nodes.parquet'
    nodes.write_bytes(nodes.read_bytes() + b'x')
    with pytest.raises(ValueError):
        load_codes(data, run, pin)


def test_legends_refuse_numeric_and_nonfinite_status_tokens(tmp_path):
    for measure in ('employment', 'rse'):
        for token in ('0', '+1.2E3', '-1', 'NaN', '-Infinity'):
            layout = registered()
            layout['statuses'][measure][token] = 'unavailable'
            with pytest.raises(ValueError, match='legend'):
                classify(tmp_path, [BASE], layout)
        layout = registered()
        layout['statuses'][measure]['unused'] = 'typo'
        with pytest.raises(ValueError, match='legend'):
            classify(tmp_path, [BASE], layout)


def test_withheld_industry_grain_is_nullable_three_or_four(tmp_path):
    breakout = [*BASE[:2], '002', *BASE[3:]]
    for grain in (None, 3, 4):
        layout = registered()
        layout['industries'][1]['grain'] = grain
        assert classify(tmp_path, [breakout], layout)['grain'].item() == grain
    for grain in (6, True, 4.0, '3'):
        layout = registered()
        layout['industries'][1]['grain'] = grain
        with pytest.raises(ValueError, match='grain'):
            classify(tmp_path, [breakout], layout)


def test_may2025_layout_contract(tmp_path):
    layout_file = Path(__file__).parents[1] / 'src/embedding_data/oews_staffing_may2025.json'
    layout = json.loads(layout_file.read_bytes())
    assert (
        layout['archive_sha256']
        == '3ef0e42fab1b42a7dac8a3a9b3e7024f5d7a07eff308bff5fc91808061ec08e1'
    )
    pins = {
        'oesm25in4/nat3d_M2025_dl.xlsx': (
            '2ff31601098f3f9827738f14a293ac5fd93f2e9ef960138ef9078e8a5f799e64'
        ),
        'oesm25in4/nat4d_M2025_dl.xlsx': (
            'd9d2528dd98f565dcaa471ecc7bbedbc2da3db2a7b7de81a8fcf103f2ee1b77c'
        ),
    }
    assert {name: entry['sha256'] for name, entry in layout['members'].items()} == pins
    description = layout['archive_evidence']['oesm25in4/file_descriptions.xlsx']
    assert (
        layout['evidence'][description]['sha256']
        == '056f054ef94fc4ee71198ae09e3f33dcf418f08f1b7043b74e5c9aff0673bc64'
    )
    assert set(layout['excluded_members']) == {
        f'oesm25in4/{stem}_M2025_dl.xlsx'
        for stem in ['nat3d_owner', 'nat4d_owner', 'national_owner', 'natsector', 'nat5d_6d']
    }
    bindings = ['NAICS', 'I_GROUP', 'OWN_CODE', 'OCC_CODE', 'O_GROUP', 'TOT_EMP', 'EMP_PRSE']
    books = {}
    members = list(pins)
    for index, (tab, native_code) in enumerate(
        [('nat3d_M2025_dl', '311000'), ('Nat4d_M2025_dl', '311100')]
    ):
        member = members[index]
        assert layout['members'][member]['sheets'] == {
            tab: {'header_row': 1, 'columns': dict(zip(FIELDS, bindings))}
        }
        book = tmp_path / Path(member).name
        write_workbook(
            book,
            {
                tab: [
                    bindings,
                    [native_code, f'{index + 3}-digit', '5', '11-1011', 'detailed', '0', '2.5'],
                    [native_code, f'{index + 3}-digit', '5', '00-0000', 'total', '50', '0.1'],
                ]
            },
        )
        books[member] = book.read_bytes()
    naics = pl.DataFrame(
        {
            'system': ['naics'] * 2,
            'vintage': [2022] * 2,
            'code': ['311', '3111'],
            'level': ['subsector', 'industry_group'],
            'node_id': ['naics:2022:subsector:311', 'naics:2022:industry_group:3111'],
        }
    )
    soc = pl.DataFrame(
        {
            'system': ['soc'],
            'vintage': [2018],
            'code': ['11-1011'],
            'level': ['detailed'],
            'node_id': ['soc:2018:detailed:11-1011'],
        }
    )
    cells = classify_cells(books, layout, naics, soc).sort('grain', 'excel_row')
    assert cells.select('member', 'sheet', 'excel_row').rows() == [
        (member, tab, row)
        for member, tab in zip(members, ['nat3d_M2025_dl', 'Nat4d_M2025_dl'])
        for row in [2, 3]
    ]
    details = cells.filter(pl.col('native_soc_type') == 'detailed')
    assert details.select('grain', 'disposition', 'employment', 'employment_rse_pct').rows() == [
        (3, 'eligible', 0, 2.5),
        (4, 'eligible', 0, 2.5),
    ]
    totals = cells.filter(pl.col('native_soc_type') == 'total')
    assert totals['soc_disposition'].to_list() == ['industry_total'] * 2
    assert layout['statuses']['employment']['**'] == 'unavailable'
    assert layout['legend'] in layout['evidence']
    assert layout['statuses']['rse']['**'] == 'unavailable'
    identities = {(r['grain'], r['native_naics'], r['native_ownership']): r
                  for r in layout['industries']}
    for key, code in [((3, '622000', '235'), '622'), ((4, '713200', '57'), '7132')]:
        row = identities[key]
        assert (row['disposition'], row['code'], row['nonoverlap']) == ('exact', code, True)
        assert row['evidence'] in layout['evidence']
    assert identities[(3, '113000', '5')]['disposition'] == 'partial_group'
    assert identities[(3, '327000', '5')]['code'] == '327'
    assert identities[(4, '327000', '5')]['disposition'] == 'special_group'
    occupations = {(r['native_soc'], r['native_soc_type']): r for r in layout['occupations']}
    assert occupations[('13-1020', 'detailed')]['disposition'] == 'special_group'
    for grain, code in [(3, '311000'), (4, '311100')]:
        rules = [r for r in layout['total_comparisons'] if
                 (r['grain'], r['native_naics'], r['native_ownership'], r['native_soc'])
                 == (grain, code, '5', '00-0000')]
        assert len(rules) == 1
        assert rules[0]['comparison'] == dict(period='match', ownership='match', universe='match')
