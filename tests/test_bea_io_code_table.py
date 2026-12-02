'''Published BEA code coverage and candidate sets against a real Stage 4 fixture bundle.'''

from dataclasses import replace

import polars as pl
import pytest
from tri_fixtures import seed_codes_bundle

from embedding_data.bea_io_code_table import (
    CODE_SCHEMA,
    CODES_CONTRACT,
    build_code_table,
    code_table_report,
    validate_code_table,
)
from embedding_data.bea_io_reader import (
    CELL_SCHEMA,
    CODES_SCHEMA,
    LINE_SCHEMA,
    ConcordanceScan,
    UseScan,
)
from embedding_data.bea_io_selection import select_codes

@pytest.fixture(scope='module')
def codes(tmp_path_factory):
    root = tmp_path_factory.mktemp('bea-stage4')
    data = root / 'data'
    run, pin = seed_codes_bundle(data, root / 'originals')
    return select_codes(data, run, codes_outputs_sha256=pin)


def use_scan(commodities, industries=()):
    def lines(entries, role):
        return pl.DataFrame([
            (code, title, role, position)
            for position, (code, title) in enumerate(entries)
        ], schema=LINE_SCHEMA, orient='row')

    rows = lines(commodities, 'commodity').vstack(lines([('T', 'Total')], 'total'))
    columns = lines(industries, 'industry').vstack(lines([('F', 'Final demand')], 'final_demand'))
    return UseScan(rows, columns, pl.DataFrame(schema=CELL_SCHEMA), {}, {})


def concordance_scan(mapping):
    return ConcordanceScan(pl.DataFrame(list(mapping.items()), schema=CODES_SCHEMA,
                                        orient='row'), {}, {})


def mapped_row(codes, members, *, partial_marker=None, code='A'):
    use = use_scan([(code, 'Commodity')])
    concordance = concordance_scan({code: members})
    return build_code_table(use, concordance, codes, partial_marker=partial_marker).row(
        0, named=True)


def test_six_digit_code_is_its_own_candidate(codes):
    row = mapped_row(codes, ['111110'])
    assert row['naics_2017_candidates'] == ['naics:2017:national_industry:111110']
    assert row['naics_2022_candidates'] == ['naics:2022:national_industry:111110']
    assert row['flags'] == []


def test_shorter_code_expands_to_its_national_industries(codes):
    table_row = mapped_row(codes, ['3361'], code='3361MV')
    leaves = codes.nodes_2017.filter(
        (pl.col('level') == 'national_industry') & pl.col('code').str.starts_with('3361')
    )['node_id'].to_list()
    assert len(leaves) > 1
    assert table_row['naics_2017_candidates'] == sorted(leaves)
    assert 'naics_expanded' in table_row['flags']


@pytest.mark.parametrize(('mapping', 'expected'), [
    ({}, ['no_naics_member', 'not_in_concordance']),
    ({'SPECIAL': []}, ['no_naics_member']),
])
def test_special_code_has_no_member_and_is_not_a_failure(codes, mapping, expected):
    use = use_scan([], [('SPECIAL', 'Special industry')])
    row = build_code_table(use, concordance_scan(mapping), codes, partial_marker=None).row(
        0, named=True)
    assert row['title'] == 'Special industry'
    assert row['naics_2017_published'] == row['naics_2017_candidates'] == []
    assert row['naics_2022_candidates'] == []
    assert row['flags'] == expected


def test_shared_code_is_flagged_on_both_bea_codes(codes):
    use = use_scan([(code, code) for code in ['A', 'B', 'C', 'D']])
    concordance = concordance_scan({
        'A': ['111110*'], 'B': ['111110'], 'C': ['1111', '1111*'], 'D': ['3361'],
        'EXTRA': ['3361*'],
    })
    table = build_code_table(use, concordance, codes, partial_marker='*')
    shared = [row['bea_code'] for row in table.iter_rows(named=True)
              if 'naics_shared' in row['flags']]
    assert shared == ['A', 'B', 'D']


@pytest.mark.parametrize(('link', 'flag'), [
    ('1:m', 'crosswalk_one_to_many'),
    ('m:1', 'crosswalk_many_to_one'),
    ('m:m', 'crosswalk_many_to_many'),
])
def test_crosswalk_links_keep_every_target_and_flag_their_type(codes, link, flag):
    source = codes.crosswalk.filter(pl.col('link_type') == link)['source_code'].first()
    links = codes.crosswalk.filter(pl.col('source_code') == source)
    row = mapped_row(codes, [source])
    assert row['naics_2022_candidates'] == sorted({
        f'naics:2022:national_industry:{target}' for target in links['target_code']
    })
    assert flag in row['flags']


def test_partial_marker_is_kept_as_published_and_flagged(codes):
    row = mapped_row(codes, ['111120', '111110*', '111110*'], partial_marker='*')
    assert row['naics_2017_published'] == ['111110*', '111120']
    assert row['naics_2017_candidates'] == [
        'naics:2017:national_industry:111110',
        'naics:2017:national_industry:111120',
    ]
    assert 'naics_partial_member' in row['flags']


@pytest.mark.parametrize('unknown', ['999999', '9999'])
def test_unofficial_or_unknown_code_fails(codes, unknown):
    assert unknown not in codes.nodes_2017['code']
    with pytest.raises(ValueError):
        mapped_row(codes, [unknown])


def test_2017_code_without_crosswalk_row_is_flagged_unmapped(codes):
    crosswalk = codes.crosswalk.filter(pl.col('source_code') != '111110')
    row = mapped_row(replace(codes, crosswalk=crosswalk), ['111110', '111120'])
    assert 'naics_2022_unmapped' in row['flags']
    assert len(row['naics_2017_candidates']) == 2
    assert 'naics:2022:national_industry:111120' in row['naics_2022_candidates']


def test_units_and_titles_follow_interior_use_roles(codes):
    use = use_scan([('Z', 'Z row'), ('A', 'A row')], [('Z', 'Z column'), ('B', 'B column')])
    table = build_code_table(use, concordance_scan({}), codes, partial_marker=None)
    validate_code_table(table)
    assert table.select('bea_code', 'title', 'commodity_unit', 'industry_unit').rows() == [
        ('A', 'A row', 'feature:bea_commodity_2017_detail:A', None),
        ('B', 'B column', None, 'feature:bea_industry_2017_detail:B'),
        ('Z', 'Z row', 'feature:bea_commodity_2017_detail:Z',
         'feature:bea_industry_2017_detail:Z'),
    ]
    assert CODES_CONTRACT == 'bea-io-codes-v1'
    assert table.schema == CODE_SCHEMA


def test_report_counts_each_use_code_once(codes):
    use = use_scan([('Z', 'Z row'), ('A', 'A row')], [('Z', 'Z column'), ('B', 'B column')])
    concordance = concordance_scan({
        'Z': ['111110', '111120'], 'A': ['111110'], 'EXTRA': ['111120'], 'T': [],
    })
    crosswalk = codes.crosswalk.filter(pl.col('source_code') != '111110')
    table = build_code_table(use, concordance, replace(codes, crosswalk=crosswalk),
                             partial_marker=None)
    assert code_table_report(table, use, concordance) == {
        'flags': {'naics_2022_unmapped': 2, 'naics_shared': 2, 'no_naics_member': 1,
                  'not_in_concordance': 1},
        'naics_2017_candidate_counts': {'0': 1, '1': 1, '2': 1},
        'naics_2022_candidate_counts': {'0': 2, '1': 1},
        'title_differs_by_role': 1,
        'concordance_only_codes': 1,
        'no_member_share': 1 / 3,
    }


@pytest.mark.parametrize('column', [
    'naics_2017_published', 'naics_2017_candidates', 'naics_2022_candidates', 'flags',
])
@pytest.mark.parametrize('values', [['b', 'a'], ['a', 'a'], None, [None]])
def test_validation_rejects_noncanonical_lists(codes, column, values):
    use = use_scan([('A', 'A row')])
    table = build_code_table(use, concordance_scan({'A': ['111110']}), codes, partial_marker=None)
    expression = pl.lit(values, dtype=pl.List(pl.String)).alias(column)
    with pytest.raises(ValueError):
        validate_code_table(table.with_columns(expression))


@pytest.mark.parametrize(('column', 'value'), [
    ('commodity_unit', 'feature:bea_commodity_2017_detail:B'),
    ('commodity_unit', None),
    ('industry_unit', 'feature:bea_industry_2017_detail:A'),
])
def test_validation_rejects_inconsistent_units(codes, column, value):
    use = use_scan([('A', 'A row')])
    table = build_code_table(use, concordance_scan({}), codes, partial_marker=None)
    with pytest.raises(ValueError):
        validate_code_table(table.with_columns(pl.lit(value, dtype=pl.String).alias(column)))


@pytest.mark.parametrize('damage', [
    lambda table: table.drop('title'),
    lambda table: table.with_columns(pl.col('is_industry').cast(pl.String)),
    lambda table: table.select(reversed(table.columns)),
    lambda table: table.vstack(table),
])
def test_validation_rejects_schema_and_key_violations(codes, damage):
    use = use_scan([('A', 'A row')])
    table = build_code_table(use, concordance_scan({}), codes, partial_marker=None)
    with pytest.raises(ValueError):
        validate_code_table(damage(table))


@pytest.mark.parametrize('title', [None, ' \t'])
@pytest.mark.parametrize('role', ['commodity', 'industry', 'dual'])
def test_build_rejects_missing_selected_title(codes, role, title):
    if role == 'commodity':
        use = use_scan([('A', title)])
    elif role == 'industry':
        use = use_scan([], [('A', title)])
    else:
        use = use_scan([('A', title)], [('A', 'Published industry title')])
    with pytest.raises(ValueError, match='title'):
        build_code_table(use, concordance_scan({}), codes, partial_marker=None)


@pytest.mark.parametrize('title', [None, ' \t'])
def test_validation_rejects_missing_title(codes, title):
    use = use_scan([('A', 'Published commodity title')])
    table = build_code_table(use, concordance_scan({}), codes, partial_marker=None)
    with pytest.raises(ValueError, match='title'):
        validate_code_table(table.with_columns(pl.lit(title, dtype=pl.String).alias('title')))
