'''Read the published observed staffing stratum from authenticated fixture evidence.'''

import json
import math
from collections import Counter
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from types import MappingProxyType

import polars as pl

from embedding_data.acs_mapping_contract import lookup_id
from embedding_data.acs_target_contract import (
    MEASURES,
    PRODUCTS,
    REPLICATE_SCHEMA,
    REPLICATES,
    SCHEMA_VERSION,
    STAT_KEY_COLUMNS,
    SUPPORT_SCHEMA,
    UNIT_SCHEMA,
)
from embedding_data.staffing_evidence import PRODUCT_ID, OpenedEvidence, StaffingRefused
from embedding_data.target_contract import TARGET_SCHEMA

type UnitKey = tuple[str, str]
type StatKey = tuple[str, ...]
_PRODUCT = next(p for p in PRODUCTS if p.product_id == PRODUCT_ID)
_SCOPE = dict(
    source='acs',
    family=_PRODUCT.family,
    sample_set=_PRODUCT.sample_set,
    vintage=_PRODUCT.vintage,
    universe=f'{_PRODUCT.base_universe}:{_PRODUCT.evidence_policy}',
)
_FORWARD = 'forward_share'
_MAX_RELATIVE_SE = 0.30
_TABLE_SCHEMAS = {
    'targets_observed': TARGET_SCHEMA,
    'target_support': SUPPORT_SCHEMA,
    'target_units': UNIT_SCHEMA,
    'replicate_estimates': REPLICATE_SCHEMA,
}
_ROLES = {
    'acs_industry_category': ('naics', 'naics2022', 2022),
    'acs_occupation_category': ('soc', 'soc2018', 2018),
}


@dataclass(frozen=True)
class UnitIdentity:
    system: str
    source_scheme: str
    native_vintage: int
    lookup_id: str
    source_token: str
    paired_census_code: str


@dataclass(frozen=True)
class PointShare:
    key: StatKey
    industry: UnitKey
    occupation: UnitKey
    value: float
    se: float
    n_unweighted: int
    denominator_mass: float
    denominator_n_unweighted: int
    flags: tuple[str, ...]


@dataclass(frozen=True)
class StaffPanel:
    published_industries: frozenset[UnitKey]
    retained: tuple[PointShare, ...]
    units: Mapping[UnitKey, UnitIdentity]
    screen_exclusions: Mapping[str, int]


def _published_count(evidence):
    stream = evidence.members['report.json']
    stream.seek(0)
    try:
        report = json.load(stream)
        (entry,) = (e for e in report['products'] if e['product']['product_id'] == PRODUCT_ID)
        expected = asdict(_PRODUCT) | {'years': list(_PRODUCT.years)}
        count = entry['target_rows']
        if (
            report['schema_version'] == SCHEMA_VERSION
            and report['run_id'] == evidence.receipt.request.run_id
            and entry['product'] == expected
            and type(count) is int
            and count >= 0
        ):
            return count
    except KeyError, ValueError, TypeError:
        pass
    raise StaffingRefused('product_scope')


def _rows(evidence, table, reason, filters=None):
    stream = evidence.members[table + '.parquet']
    stream.seek(0)
    try:
        frame = pl.scan_parquet(stream).select(*_TABLE_SCHEMAS[table])
        if filters:
            frame = frame.filter(**filters)
        return frame.collect().iter_rows(named=True)
    except (pl.exceptions.PolarsError, OSError, ValueError) as exc:
        raise StaffingRefused(reason) from exc


def _key(row):
    return tuple(row[c] for c in STAT_KEY_COLUMNS)


def _unique(rows):
    indexed = {}
    for row in rows:
        key = _key(row)
        if key in indexed:
            raise StaffingRefused('point_support')
        indexed[key] = row
    return indexed


def _point_support(evidence, points):
    filters = _SCOPE | dict(
        view='observed',
        measure=_FORWARD,
        product_id=PRODUCT_ID,
        record_kind='cell',
        component_year=0,
    )
    support = _unique(_rows(evidence, 'target_support', 'point_support', filters))
    defined = {k: s for k, s in support.items() if s['point_status'] == 'defined'}
    if defined.keys() != points.keys():
        raise StaffingRefused('point_support')
    return defined


def _finite(value):
    return isinstance(value, (int, float)) and math.isfinite(value)


def _check_support(point, support):
    se = point['se']
    missing = support['undefined_replicates']
    if se is None:
        valid_se = (
            point['se_method'] == 'none'
            and support['se_status'] == 'undefined_replicates'
            and support['se_reason'] == 'undefined_replicates'
            and missing
            and len(set(missing)) == len(missing)
            and set(missing) <= set(REPLICATES)
        )
    else:
        valid_se = (
            _finite(se)
            and se >= 0
            and point['se_method'] == 'replicate'
            and support['se_status'] == 'defined'
            and support['se_reason'] is None
            and missing == []
        )
    mass = support['denominator_mass']
    count = support['denominator_n_unweighted']
    if (
        not valid_se
        or support['pool_divisor'] != _PRODUCT.pool_divisor
        or support['point_reason'] is not None
        or not _finite(point['value'])
        or not _finite(mass)
        or mass <= 0
        or count is None
        or count <= 0
        or point['n_unweighted'] is None
        or point['n_unweighted'] != support['n_unweighted']
        or not point['flags']
        or 'size_gate_pending' not in point['flags']
        or point['flags'] != support['flags']
        or not _finite(support['cell_mass'])
        or point['n_weighted'] != support['cell_mass']
        or point['value'] != support['cell_mass'] / mass
    ):
        raise StaffingRefused('point_support')
    return mass, count


def _exclusion(row):
    if row['value'] <= 0:
        return 'nonpositive_share'
    if row['n_unweighted'] < 1:
        return 'insufficient_count'
    if row['se'] is None:
        return 'undefined_se'
    if row['se'] == 0:
        return 'zero_se'
    if row['se'] / row['value'] > _MAX_RELATIVE_SE:
        return 'relative_se'
    return None


def _registry(evidence, endpoints):
    units = {}
    seen = set()
    for row in _rows(evidence, 'target_units', 'unit_registry'):
        key = row['unit_type'], row['unit']
        if key in seen:
            raise StaffingRefused('unit_registry')
        seen.add(key)
        if key not in endpoints:
            continue
        identity = UnitIdentity(
            row['code_system'],
            row['code_source_scheme'],
            row['code_native_vintage'],
            row['code_code_lookup_id'],
            row['code_source_token'],
            row['code_paired_census_code'],
        )
        natural = [
            identity.system,
            identity.source_scheme,
            identity.paired_census_code,
            identity.source_token,
        ]
        if (
            row['kind'] != 'observed_code'
            or not all(natural)
            or (identity.system, identity.source_scheme, identity.native_vintage)
            != _ROLES.get(key[0])
            or identity.lookup_id != lookup_id(natural)
            or key[1] != f'feature:{key[0]}:{identity.lookup_id}'
        ):
            raise StaffingRefused('unit_registry')
        units[key] = identity
    if units.keys() != endpoints:
        raise StaffingRefused('unit_registry')
    return MappingProxyType(units)


def read_staffing_panel(evidence: OpenedEvidence) -> StaffPanel:
    count = _published_count(evidence)
    published = list(_rows(evidence, 'targets_observed', 'product_scope', _SCOPE))
    if len(published) != count or any(row['measure'] not in MEASURES for row in published):
        raise StaffingRefused('product_scope')
    points = _unique(row | {'view': 'observed'} for row in published if row['measure'] == _FORWARD)
    support = _point_support(evidence, points)
    denominators = {}
    endpoints = set()
    retained = []
    exclusions = Counter()
    for key, row in points.items():
        industry = row['unit_a_type'], row['unit_a']
        occupation = row['unit_b_type'], row['unit_b']
        if industry[0] != 'acs_industry_category' or occupation[0] != 'acs_occupation_category':
            raise StaffingRefused('unit_registry')
        endpoints.update((industry, occupation))
        denominator = _check_support(row, support[key])
        if denominators.setdefault(industry, denominator) != denominator:
            raise StaffingRefused('point_support')
        reason = _exclusion(row)
        if reason:
            exclusions[reason] += 1
        else:
            retained.append(
                PointShare(
                    key,
                    industry,
                    occupation,
                    row['value'],
                    row['se'],
                    row['n_unweighted'],
                    *denominator,
                    tuple(row['flags']),
                )
            )
    units = _registry(evidence, endpoints)
    return StaffPanel(
        frozenset(denominators),
        tuple(sorted(retained, key=lambda share: share.key)),
        units,
        MappingProxyType(dict(exclusions)),
    )


def read_replicates(
    evidence: OpenedEvidence, required: frozenset[StatKey]
) -> Mapping[StatKey, tuple[float, ...]]:
    vectors = {key: {} for key in required}
    filters = _SCOPE | dict(
        view='observed',
        measure=_FORWARD,
        product_id=PRODUCT_ID,
        pool_divisor=_PRODUCT.pool_divisor,
    )
    for row in _rows(evidence, 'replicate_estimates', 'replicate_integrity', filters):
        key = _key(row)
        if key not in vectors:
            continue
        number = row['replicate']
        if (
            number not in REPLICATES
            or number in vectors[key]
            or row['status'] != 'defined'
            or row['reason'] is not None
            or not _finite(row['estimate'])
        ):
            raise StaffingRefused('replicate_integrity')
        vectors[key][number] = row['estimate']
    if any(len(vector) != len(REPLICATES) for vector in vectors.values()):
        raise StaffingRefused('replicate_integrity')
    return MappingProxyType({k: tuple(v[n] for n in REPLICATES) for k, v in vectors.items()})
