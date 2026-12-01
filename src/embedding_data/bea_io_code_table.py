'''Build the BEA detail code table and keep every official NAICS candidate.'''

from collections import Counter, defaultdict

import polars as pl

from embedding_data.bea_io_reader import ConcordanceScan, UseScan
from embedding_data.bea_io_selection import NODE_PREFIX, SelectedCodes

CODES_CONTRACT = 'bea-io-codes-v1'
CODE_SCHEMA = {
    'bea_code': pl.String,
    'title': pl.String,
    'commodity_unit': pl.String,
    'industry_unit': pl.String,
    'is_commodity': pl.Boolean,
    'is_industry': pl.Boolean,
    'naics_2017_published': pl.List(pl.String),
    'naics_2017_candidates': pl.List(pl.String),
    'naics_2022_candidates': pl.List(pl.String),
    'flags': pl.List(pl.String),
}
CROSSWALK_FLAGS = {
    '1:m': 'crosswalk_one_to_many',
    'm:1': 'crosswalk_many_to_one',
    'm:m': 'crosswalk_many_to_many',
}
LIST_COLUMNS = ('naics_2017_published', 'naics_2017_candidates', 'naics_2022_candidates', 'flags')
NATIONAL_INDUSTRY_DIGITS = 6


def commodity_unit(code: str) -> str:
    return f'feature:bea_commodity_2017_detail:{code}'


def industry_unit(code: str) -> str:
    return f'feature:bea_industry_2017_detail:{code}'


def _role_titles(lines: pl.DataFrame, role: str) -> dict[str, str | None]:
    return dict(lines.filter(pl.col('role') == role).select('code', 'title').iter_rows())


def _bare_code(token: str, marker: str | None) -> str:
    return token.removesuffix(marker) if marker else token


def _shared_codes(published: dict[str, list[str]], marker: str | None) -> set[str]:
    counts = Counter()
    for tokens in published.values():
        counts.update({_bare_code(token, marker) for token in tokens})
    return {code for code, count in counts.items() if count > 1}


def _naics_members(
    members: set[str], node_codes: set[str], leaves: dict[str, str], flags: set[str],
) -> set[str]:
    candidates = set()
    for member in members:
        if len(member) == NATIONAL_INDUSTRY_DIGITS:
            if member not in leaves:
                raise ValueError('published NAICS code is not a 2017 national industry')
            candidates.add(member)
        else:
            if member not in node_codes:
                raise ValueError('published NAICS code is not a 2017 node')
            flags.add('naics_expanded')
            candidates.update(code for code in leaves if code.startswith(member))
    return candidates


def _crosswalk_targets(
    candidates: set[str], crosswalk: dict[str, list[tuple[str, str]]], flags: set[str],
) -> set[str]:
    targets = set()
    for candidate in candidates:
        if candidate not in crosswalk:
            flags.add('naics_2022_unmapped')
            continue
        for target, link_type in crosswalk[candidate]:
            targets.add(NODE_PREFIX + target)
            if link_type in CROSSWALK_FLAGS:
                flags.add(CROSSWALK_FLAGS[link_type])
    return targets


def build_code_table(
    use: UseScan,
    concordance: ConcordanceScan,
    codes: SelectedCodes,
    *,
    partial_marker: str | None,
) -> pl.DataFrame:
    '''Build one row per interior Use code in BEA code order.'''
    commodity_titles = _role_titles(use.rows, 'commodity')
    industry_titles = _role_titles(use.columns, 'industry')
    published = dict(concordance.codes.select('bea_code', 'naics_published').iter_rows())
    shared = _shared_codes(published, partial_marker)
    node_codes = set(codes.nodes_2017['code'])
    leaves = dict(codes.nodes_2017.filter(pl.col('level') == 'national_industry')
                  .select('code', 'node_id').iter_rows())

    crosswalk = defaultdict(list)
    for source, target, link_type in codes.crosswalk.select(
        'source_code', 'target_code', 'link_type',
    ).iter_rows():
        crosswalk[source].append((target, link_type))

    rows = []
    for code in sorted(commodity_titles.keys() | industry_titles.keys()):
        is_commodity = code in commodity_titles
        is_industry = code in industry_titles
        tokens = set(published.get(code, []))
        members = {_bare_code(token, partial_marker) for token in tokens}
        flags = set()
        if code not in published:
            flags.add('not_in_concordance')
        if not tokens:
            flags.add('no_naics_member')
        if members != tokens:
            flags.add('naics_partial_member')
        if members & shared:
            flags.add('naics_shared')
        candidates = _naics_members(members, node_codes, leaves, flags)
        targets = _crosswalk_targets(candidates, crosswalk, flags)
        rows.append({
            'bea_code': code,
            'title': commodity_titles[code] if is_commodity else industry_titles[code],
            'commodity_unit': commodity_unit(code) if is_commodity else None,
            'industry_unit': industry_unit(code) if is_industry else None,
            'is_commodity': is_commodity,
            'is_industry': is_industry,
            'naics_2017_published': sorted(tokens),
            'naics_2017_candidates': sorted(leaves[member] for member in candidates),
            'naics_2022_candidates': sorted(targets),
            'flags': sorted(flags),
        })
    table = pl.DataFrame(rows, schema=CODE_SCHEMA)
    validate_code_table(table)
    return table


def validate_code_table(table: pl.DataFrame) -> None:
    '''Check the schema, keys, titles, lists, flags and role-specific unit IDs.'''
    if table.schema != pl.Schema(CODE_SCHEMA):
        raise ValueError('BEA code table schema differs')
    if table['bea_code'].n_unique() != table.height:
        raise ValueError('BEA code table contains duplicate codes')
    for row in table.iter_rows(named=True):
        code = row['bea_code']
        title = row['title']
        if title is None or not title.strip():
            raise ValueError('BEA code table title is missing')
        for column in LIST_COLUMNS:
            values = row[column]
            if values is None or None in values or values != sorted(set(values)):
                raise ValueError(f'BEA code table has an invalid {column} list')
        expected_commodity = commodity_unit(code) if row['is_commodity'] else None
        expected_industry = industry_unit(code) if row['is_industry'] else None
        if (row['commodity_unit'] != expected_commodity
                or row['industry_unit'] != expected_industry):
            raise ValueError('BEA code table unit does not match its role')


def _candidate_counts(table: pl.DataFrame, column: str) -> dict[str, int]:
    counts = Counter(table[column].list.len())
    return {str(count): total for count, total in sorted(counts.items())}


def code_table_report(table: pl.DataFrame, use: UseScan, concordance: ConcordanceScan) -> dict:
    '''Count code coverage, candidates and flags in the interior Use code table.'''
    commodities = _role_titles(use.rows, 'commodity')
    industries = _role_titles(use.columns, 'industry')
    use_codes = set(use.rows['code']) | set(use.columns['code'])
    flag_counts = Counter(flag for flags in table['flags'].to_list() for flag in flags)
    return {
        'flags': dict(sorted(flag_counts.items())),
        'naics_2017_candidate_counts': _candidate_counts(table, 'naics_2017_candidates'),
        'naics_2022_candidate_counts': _candidate_counts(table, 'naics_2022_candidates'),
        'title_differs_by_role': sum(commodities[code] != industries[code]
                                     for code in commodities.keys() & industries.keys()),
        'concordance_only_codes': len(set(concordance.codes['bea_code']) - use_codes),
        'no_member_share': flag_counts['no_naics_member'] / table.height if table.height else None,
    }
