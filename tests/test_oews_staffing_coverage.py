import polars as pl
import pytest
from bea_fixtures import write_workbook
from test_oews_staffing_cells import FIELDS, registered

from embedding_data.oews_staffing_cells import classify_cells
from embedding_data.oews_staffing_coverage import profile_grain, published_targets
from embedding_data.target_contract import TARGET_SCHEMA

def nodes(system, vintage, codes):
    return pl.DataFrame(
        [
            dict(
                system=system,
                vintage=vintage,
                level=level,
                code=code,
                node_id=f'{system}:{vintage}:{level}:{code}',
            )
            for level, code in codes
        ]
    )


def fixture(tmp_path, comparison='match', total='40', second_total=False):
    layout = registered()
    group = layout['industries'][0]
    detail = layout['occupations'][0]
    for code, grain, status in [
        ('311', 3, 'exact'),
        ('3112', 4, 'exact'),
        ('3113', 4, 'out_of_scope'),
        ('3114', 4, 'narrow_ownership'),
        ('3115', 4, 'unresolved_ownership'),
        ('3116', 4, 'ambiguous'),
    ]:
        layout['industries'].append(
            dict(
                group,
                native_naics=code,
                grain=grain,
                code=code,
                disposition=status,
                reason=f'fixture {status}',
            )
        )
    comparison_fields = dict(period='match', ownership=comparison, universe='match')
    layout['industries'].append(
        dict(
            group,
            native_naics='ALL',
            disposition='occupation_total',
            grain=None,
            code=None,
        )
    )
    for code, status in [
        ('11-1021', 'exact'),
        ('11-1031', 'ambiguous'),
        ('11-1041', 'out_of_scope'),
    ]:
        layout['occupations'].append(
            dict(
                detail, code=code, native_soc=code, disposition=status, reason=f'fixture {status}'
            )
        )
    layout['occupations'].append(
        dict(
            detail,
            native_soc='ALL',
            code=None,
            disposition='industry_total',
        )
    )
    layout['total_comparisons'] = [
        dict(
            grain=g,
            native_naics=i,
            native_industry_type='group',
            native_ownership='001',
            native_soc=soc_code,
            native_soc_type='detail',
            comparison=comparison_fields.copy(),
            reason='fixture scope comparison',
            evidence='notes',
        )
        for g, i, soc_code in [(4, '311100', 'ALL'), (3, 'ALL', '11-1011'), (4, 'ALL', '11-1011')]
    ]
    naics = nodes(
        'naics',
        2022,
        [('subsector', '311')] + [('industry_group', f'311{i}') for i in range(1, 8)],
    )
    soc = nodes('soc', 2018, [('detailed', f'11-10{i}1') for i in range(1, 5)])
    rows = [
        ('311100', '11-1011', '20', '-'),
        ('311100', '11-1021', '0', '2.5'),
        ('3112', '11-1011', '*', '-'),
        ('3112', '11-1021', '-', '-'),
        ('311', '11-1011', '40', '1'),
        ('311100', 'ALL', '25', '-'),
    ]
    if total is not None:
        rows.append(('ALL', '11-1011', total, '-'))
    native_rows = [[i, 'group', '001', s, 'detail', v, r] for i, s, v, r in rows]
    if second_total:
        second = next(e for e in layout['industries'] if e.get('code') == '3112')
        second['native_ownership'] = '003'
        for row in native_rows:
            if row[0] == '3112':
                row[2] = '003'
        native_rows.append(['3112', 'group', '003', 'ALL', 'detail', '30', '-'])
        layout['total_comparisons'].append(
            dict(
                layout['total_comparisons'][0],
                native_naics='3112',
                native_ownership='003',
                comparison=dict(comparison_fields, ownership='mismatch'),
            )
        )
    book = tmp_path / 'book.xlsx'
    write_workbook(book, {'Data': [FIELDS, *native_rows]})
    return classify_cells(book.read_bytes(), layout, naics, soc), naics, soc, layout


def test_common_support_counts_all_in_scope_pairs(tmp_path):
    grid, report = profile_grain(*fixture(tmp_path), 4)
    assert report['pair_support'] == {0: 2, 1: 1}
    assert report['pair_count'] == 3
    assert report['occupations']['soc:2018:detailed:11-1031']['numeric_cells'] == 0
    assert grid['uncertain_publication_scope'].sum() == 2
    assert report['industry_categories'] == {
        'eligible': 2,
        'out_of_scope': 1,
        'missing_published_group': 1,
        'narrow_ownership': 1,
        'unresolved_ownership': 1,
        'mapping_loss': 1,
    }
    assert report['source_dispositions'] == {'eligible': 4, 'industry_total': 1}
    assert report['employment_status_counts'] == {
        'absent': 2,
        'suppressed': 1,
        'unavailable': 1,
        'numeric': 2,
    }


def test_profiles_use_published_cells_at_their_own_grain(tmp_path):
    args = fixture(tmp_path)
    fine, _ = profile_grain(*args, 4)
    coarse, _ = profile_grain(*args, 3)
    assert fine['employment'].sum() == 20
    assert coarse['employment'].sum() == 40
    assert (
        fine.filter(pl.col('employment_status') == 'absent')['excel_row'].to_list() == [None] * 2
    )
    withheld = fine.filter(pl.col('employment_status') == 'suppressed').row(0, named=True)
    assert (withheld['sheet'], withheld['excel_row'], withheld['raw_employment']) == (
        'Data',
        4,
        '*',
    )


@pytest.mark.parametrize(
    ('scope', 'total', 'reason'),
    [
        ('match', '40', None),
        ('mismatch', '40', 'ownership_mismatch'),
        ('unknown', '40', 'ownership_unknown'),
        ('match', None, 'absent_total'),
        ('match', '0', 'nonpositive_total'),
    ],
)
def test_mass_requires_comparable_published_total(tmp_path, scope, total, reason):
    _, report = profile_grain(*fixture(tmp_path, scope, total), 4)
    occ = report['occupations']['soc:2018:detailed:11-1011']
    assert occ['mass_ratio'] == (0.5 if reason is None else None)
    assert occ['mass_reason'] == reason
    assert (occ['numeric_cells'], report['pair_count']) == (1, 3)
    if reason is None:
        ind = report['industries']['naics:2022:industry_group:3111']
        assert (ind['mass_ratio'], ind['released_minus_total']) == (0.8, -5)


def test_targets_keep_value_and_flag_unpublished_fields(tmp_path):
    grid, report = profile_grain(*fixture(tmp_path), 4)
    targets = published_targets(grid, 4)
    assert targets.schema == TARGET_SCHEMA
    assert targets['value'].to_list() == [20.0, 0.0]
    zero = targets.row(1, named=True)
    assert zero['flags'] == ['count_not_published', 'published_aggregate', 'se_not_published']
    assert [zero[f] for f in ('se', 'n_unweighted', 'n_weighted', 'se_method')] == [None] * 3 + [
        'none'
    ]
    assert zero['unit_a'] == 'soc:2018:detailed:11-1021'
    assert zero['unit_b'] == 'feature:industry:naics:2022:industry_group:3111'
    numeric = grid.filter(pl.col('employment_status') == 'numeric')
    assert numeric['employment_rse_pct'].to_list() == [None, 2.5]
    assert numeric['precision_unavailable'].to_list() == [True, False]
    assert report['precision'] == {'with_rse': 1, 'without_rse': 1, 'rse_pct_frequency': {2.5: 1}}


@pytest.mark.parametrize('dimension', ['universe', 'period', 'ownership'])
def test_total_needs_each_documented_comparison(tmp_path, dimension):
    cells, naics, soc, layout = fixture(tmp_path)
    entry = next(
        e for e in layout['total_comparisons'] if e['native_naics'] == 'ALL' and e['grain'] == 4
    )
    del entry['comparison'][dimension]
    _, report = profile_grain(cells, naics, soc, layout, 4)
    occ = report['occupations']['soc:2018:detailed:11-1011']
    assert (occ['mass_ratio'], occ['mass_reason']) == (None, dimension + '_unknown')


def test_conflicting_or_unpublished_totals(tmp_path):
    cells, naics, soc, layout = fixture(tmp_path, total='*')
    _, report = profile_grain(cells, naics, soc, layout, 4)
    key = 'soc:2018:detailed:11-1011'
    assert report['occupations'][key]['mass_reason'] == 'suppressed'
    duplicate = cells.filter(pl.col('industry_disposition') == 'occupation_total')
    _, report = profile_grain(pl.concat([cells, duplicate]), naics, soc, layout, 4)
    assert report['occupations'][key]['mass_reason'] == 'ambiguous_total'


def test_missing_registered_group_and_unknown_soc_stay_accounted(tmp_path):
    cells, naics, soc, layout = fixture(tmp_path)
    remaining = cells.filter(pl.col('native_naics') != '3112')
    layout['occupations'] = [e for e in layout['occupations'] if e.get('code') != '11-1031']
    grid, report = profile_grain(remaining, naics, soc, layout, 4)
    missing = report['industry_scope']['naics:2022:industry_group:3112']
    assert missing['category'] == 'missing_published_group'
    assert missing['registrations'][0]['evidence'] == 'notes'
    unknown = report['soc_scope']['soc:2018:detailed:11-1031']
    assert unknown['category'] == 'uncertain'
    assert unknown['registration_gap']
    assert grid.height == 3


def test_targets_select_only_requested_grain(tmp_path):
    args = fixture(tmp_path)
    coarse, _ = profile_grain(*args, 3)
    fine, _ = profile_grain(*args, 4)
    targets = published_targets(pl.concat([coarse, fine]), 3)
    assert targets['value'].to_list() == [40]
    assert targets.select(
        'source',
        'family',
        'unit_a_type',
        'unit_b_type',
        'measure',
        'sample_set',
        'vintage',
        'universe',
    ).row(0) == (
        'oews',
        'oews_soc_staffing',
        'soc_detailed',
        'industry',
        'employment_jobs',
        'may2025_national_industry',
        'naics2022_soc2018',
        'oews_default_national_industry',
    )


def test_mass_comparison_depends_on_full_native_identity_and_grain(tmp_path):
    cells, naics, soc, layout = fixture(tmp_path, second_total=True)
    _, fine = profile_grain(cells, naics, soc, layout, 4)
    first, second = fine['industries'].values()
    assert (first['mass_ratio'], second['mass_ratio'], second['mass_reason']) == (
        0.8,
        None,
        'ownership_mismatch',
    )
    lookup = next(e for e in layout['total_comparisons'] if e['grain'] == 3)
    lookup['comparison']['period'] = 'mismatch'
    _, coarse = profile_grain(cells, naics, soc, layout, 3)
    assert coarse['occupations']['soc:2018:detailed:11-1011']['mass_reason'] == 'period_mismatch'
    assert fine['occupations']['soc:2018:detailed:11-1011']['mass_ratio'] == 0.5


def test_profile_selects_canonical_system_and_vintage(tmp_path):
    cells, naics, soc, layout = fixture(tmp_path)
    naics = pl.concat(
        [
            naics,
            nodes('naics', 2017, [('industry_group', '3111')]),
            nodes('other', 2022, [('industry_group', '3112')]),
        ]
    )
    soc = pl.concat(
        [
            soc,
            nodes('soc', 2010, [('detailed', '11-1011')]),
            nodes('other', 2018, [('detailed', '11-1021')]),
        ]
    )
    grid, report = profile_grain(cells, naics, soc, layout, 4)
    assert (report['canonical_industries'], report['canonical_occupations']) == (7, 4)
    assert (grid.height, report['pair_count']) == (6, 3)


def test_missing_or_ambiguous_full_identity_decision(tmp_path):
    cells, naics, soc, layout = fixture(tmp_path)
    industry = layout['total_comparisons'].pop(0)
    layout['total_comparisons'].append(dict(industry, native_ownership='999'))
    _, report = profile_grain(cells, naics, soc, layout, 4)
    row = report['industries']['naics:2022:industry_group:3111']
    assert (row['mass_ratio'], row['mass_reason']) == (None, 'universe_unknown')
    assert row['total_locators'][0]['evidence'] is None
    assert row['total_locators'][0]['member'] == 'tables/book.xlsx'
    layout['total_comparisons'].extend([industry, industry])
    with pytest.raises(ValueError, match='duplicate or undocumented total comparison'):
        profile_grain(cells, naics, soc, layout, 4)


def test_canonical_scope_evidence_without_source_rows(tmp_path):
    cells, naics, soc, layout = fixture(tmp_path)
    decision = dict(disposition='out_of_scope', evidence='notes', reason='excluded by survey')
    layout['industry_scope'] = [dict(decision, code='3117', grain=4)]
    layout['occupation_scope'] = [dict(decision, code='11-1031')]
    grid, report = profile_grain(cells, naics, soc, layout, 4)
    assert report['industry_categories']['out_of_scope'] == 2
    assert report['pair_count'] == 1
    assert 'soc:2018:detailed:11-1031' not in grid['soc_node_id']
    layout['occupation_scope'][0]['disposition'] = 'exact'
    with pytest.raises(ValueError, match='scope-only'):
        profile_grain(cells, naics, soc, layout, 4)
