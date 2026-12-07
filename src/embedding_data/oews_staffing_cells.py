'''Decode published jobs and precision, retaining each native identity and scope decision.'''

import math
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

import polars as pl

from embedding_data import oews_staffing_raw as raw
from embedding_data import target_io, vendor_link_codes

LEVEL = {3: 'subsector', 4: 'industry_group'}
INDUSTRY_KEY = ('native_naics', 'native_industry_type', 'native_ownership')
SOC_KEY = ('native_soc', 'native_soc_type')
DISPOSITIONS = {
    'exact',
    'occupation_total',
    'industry_total',
    'total',
    'partial_group',
    'special_group',
    'narrow_ownership',
    'unresolved_ownership',
    'out_of_scope',
    'ambiguous',
    'unmapped_industry',
    'unmapped_soc',
    'broad_soc',
}
SCHEMA = {
    **dict.fromkeys(('member', 'sheet', *raw.FIELDS), pl.String),
    'excel_row': pl.Int64,
    'grain': pl.Int64,
    **dict.fromkeys(
        (
            'naics_node_id',
            'soc_node_id',
            'disposition',
            'industry_disposition',
            'soc_disposition',
            'industry_reason',
            'soc_reason',
            'industry_evidence',
            'soc_evidence',
            'employment_status',
            'rse_status',
        ),
        pl.String,
    ),
    'employment': pl.Int64,
    'employment_rse_pct': pl.Float64,
}


def load_codes(data_dir: Path, codes_run: str, codes_outputs_sha256: str):
    '''Verify Stage 4 inventory and select only the two industry levels and detailed SOC.'''
    vendor_link_codes.select_nodes(data_dir, codes_run, codes_outputs_sha256=codes_outputs_sha256)
    directory = target_io.relative_file(data_dir, f'derived/codes/{codes_run}')
    frames = []
    for system, vintage, levels in [
        ('naics', 2022, list(LEVEL.values())),
        ('soc', 2018, ['detailed']),
    ]:
        nodes = pl.read_parquet(directory / f'{system}_nodes.parquet')
        if nodes.schema != vendor_link_codes.NODE_SCHEMA:
            raise ValueError('unexpected canonical nodes schema')
        frames.append(
            nodes.filter(
                pl.col('system') == system,
                pl.col('vintage') == vintage,
                pl.col('level').is_in(levels),
            )
        )
    return tuple(frames)


def _index(layout, field, keys):
    index = {}
    for entry in layout[field]:
        key = tuple(entry[k] for k in keys)
        disposition = entry['disposition']
        if (
            key in index
            or disposition not in DISPOSITIONS
            or not entry.get('reason')
            or entry.get('evidence') not in layout['evidence']
        ):
            raise ValueError(f'invalid or duplicate registered identity {key}')
        grain = entry.get('grain')
        if grain is not None and (type(grain) is not int or grain not in LEVEL):
            raise ValueError(f'invalid registered grain for {key}')
        if field == 'industries' and disposition == 'exact':
            if entry.get('nonoverlap') is not True or entry.get('grain') not in LEVEL:
                raise ValueError(f'missing exact level or nonoverlap evidence {key}')
        index[key] = entry
    return index


def _canonical(frame, system, vintage, levels):
    identities = {}
    for row in frame.filter(
        pl.col('system') == system, pl.col('vintage') == vintage, pl.col('level').is_in(levels)
    ).iter_rows(named=True):
        key = row['level'], row['code']
        if key in identities or row['node_id'] != f'{system}:{vintage}:{key[0]}:{key[1]}':
            raise ValueError('ambiguous or inconsistent canonical node')
        identities[key] = row['node_id']
    return identities


def _identity(entry, level, nodes, fallback):
    if entry is None:
        return fallback, None, 'No registered source identity', None
    node = nodes.get((level, entry.get('code')))
    disposition = entry['disposition']
    reason = entry['reason']
    if disposition == 'exact' and node is None:
        disposition, reason = fallback, 'Registered identity absent from selected reference'
    return disposition, node, reason, entry['evidence']


def _validate_legends(statuses):
    for field in ('employment', 'rse'):
        legend = statuses.get(field)
        if not isinstance(legend, dict):
            raise ValueError(f'missing {field} status legend')
        for token, status in legend.items():
            if not isinstance(token, str) or status not in ('unavailable', 'suppressed'):
                raise ValueError(f'invalid {field} legend entry {token!r}')
            try:
                Decimal(token)
            except InvalidOperation:
                continue
            raise ValueError(f'{field} legend token {token!r} collides with a numeric token')


def _value(token, legend, jobs):
    key = '' if token is None else token
    if key in legend:
        return None, legend[key]
    try:
        number = Decimal(key)
    except InvalidOperation as error:
        raise ValueError(f'unrecognized numeric or status token {key!r}') from error
    if (
        not number.is_finite()
        or number < 0
        or not re.fullmatch(r'[+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?', key)
    ):
        raise ValueError(f'invalid numeric token {key!r}')
    if jobs:
        if number != number.to_integral_value() or number > 2**63 - 1:
            raise ValueError('jobs must be whole and representable')
        return int(number), 'numeric'
    if not math.isfinite(float(number)):
        raise ValueError('nonfinite RSE')
    return float(number), 'numeric'


def classify_cells(
    workbook: bytes | dict[str, bytes],
    layout: dict,
    naics_nodes: pl.DataFrame,
    soc_nodes: pl.DataFrame,
) -> pl.DataFrame:
    _validate_legends(layout['statuses'])
    industries = _index(layout, 'industries', INDUSTRY_KEY)
    occupations = _index(layout, 'occupations', SOC_KEY)
    naics = _canonical(naics_nodes, 'naics', 2022, list(LEVEL.values()))
    soc = _canonical(soc_nodes, 'soc', 2018, ['detailed'])
    rows = []
    eligible = set()
    for member, sheet, excel_row, record in raw.records(workbook, layout):
        industry = industries.get(tuple(record[k] for k in INDUSTRY_KEY))
        occupation = occupations.get(tuple(record[k] for k in SOC_KEY))
        grain = industry.get('grain') if industry else None
        ind, ni, ir, ie = _identity(industry, LEVEL.get(grain), naics, 'unmapped_industry')
        occ, si, sr, se = _identity(occupation, 'detailed', soc, 'unmapped_soc')
        disposition = ind if ind != 'exact' else occ
        if disposition == 'exact':
            disposition = 'eligible'
            key = grain, ni, si
            if key in eligible:
                raise ValueError(f'duplicate eligible identity {key}')
            eligible.add(key)
        jobs, es = _value(record['raw_employment'], layout['statuses']['employment'], True)
        source = layout['members'][member] if 'members' in layout else layout
        if source['sheets'][sheet]['columns']['raw_rse'] is None:
            rse, rs = None, 'unavailable'
        else:
            rse, rs = _value(record['raw_rse'], layout['statuses']['rse'], False)
        rows.append(
            dict(
                record,
                member=member,
                sheet=sheet,
                excel_row=excel_row,
                grain=grain,
                naics_node_id=ni,
                soc_node_id=si,
                disposition=disposition,
                industry_disposition=ind,
                soc_disposition=occ,
                industry_reason=ir,
                soc_reason=sr,
                industry_evidence=ie,
                soc_evidence=se,
                employment=jobs,
                employment_status=es,
                employment_rse_pct=rse,
                rse_status=rs,
            )
        )
    return pl.DataFrame(rows, schema=SCHEMA)
