'''Authenticate selected aggregate fixtures and independently pinned prediction packages.'''

import json
import re
import stat
from collections.abc import Mapping
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from pathlib import Path

import polars as pl

from embedding_data.acs_mapping_inputs import _read_json
from embedding_data.acs_mapping_io import safe_path
from embedding_data.acs_target_contract import (
    MEASURES,
    PRODUCTS,
    REPLICATE_SCHEMA,
    SCHEMA_VERSION,
    STAT_KEY_COLUMNS,
    SUPPORT_SCHEMA,
    UNIT_SCHEMA,
)
from embedding_data.manifest import sha256_file
from embedding_data.target_contract import TARGET_SCHEMA

REQUIRED_MEMBERS = (
    'report.json',
    'targets_observed.parquet',
    'target_support.parquet',
    'target_units.parquet',
    'replicate_estimates.parquet',
)


class FlowRefused(ValueError):
    '''A fixed, publishable reason for withholding a result.'''

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class EvidenceSelection:
    data_root: Path
    run_id: str
    outputs_sha256: str
    member_pins: Mapping[str, str]


type FileIdentity = tuple[int, int, int, int, int]


def _identity(path: Path, reason: str) -> FileIdentity:
    try:
        safe_path(path)
        info = path.lstat()
    except (OSError, ValueError):
        raise FlowRefused(reason) from None
    if not stat.S_ISREG(info.st_mode):
        raise FlowRefused(reason)
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, info.st_mtime_ns


@dataclass(frozen=True)
class AuthenticatedFiles:
    manifest: dict
    records: dict[str, dict]
    paths: dict[str, Path]
    _identities: dict[Path, FileIdentity] = field(repr=False)

    def recheck(self) -> None:
        '''Recheck all selected members and their manifest after parsing or before publication.'''
        for path, initial in self._identities.items():
            if _identity(path, 'member_identity') != initial:
                raise FlowRefused('member_identity')


@dataclass(frozen=True)
class AuthenticatedEvidence:
    run_id: str
    files: AuthenticatedFiles


def require_fixture_run(run_id: str) -> None:
    if not isinstance(run_id, str) or not re.fullmatch(r'fixture-[A-Za-z0-9_-]+', run_id):
        raise FlowRefused('admission_pending')


def _digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None


def _nonnegative_integer(value: object) -> bool:
    return type(value) is int and value >= 0


def _verify_file(path: Path, digest: str, reason: str, size: int | None = None) -> FileIdentity:
    before = _identity(path, reason)
    if size is not None and before[2] != size:
        raise FlowRefused(reason)
    try:
        actual = sha256_file(path)
    except OSError:
        raise FlowRefused(reason) from None
    if actual != digest or _identity(path, reason) != before:
        raise FlowRefused(reason)
    return before


def _selected_records(manifest: dict, members: tuple[str, ...],
                      inventory_key: str | None) -> dict[str, dict]:
    inventory = manifest if inventory_key is None else manifest.get(inventory_key)
    if not isinstance(inventory, dict):
        raise FlowRefused('inventory')
    # The Stage 9 producer inventories other outputs. Packages declare exactly their inputs.
    if inventory_key is not None and set(inventory) != set(members):
        raise FlowRefused('inventory')
    records = {}
    for name in members:
        entry = inventory.get(name)
        needs_rows = inventory_key is None and name.endswith('.parquet')
        if (not isinstance(entry, dict) or not _nonnegative_integer(entry.get('size'))
                or not _digest(entry.get('sha256'))
                or (needs_rows and not _nonnegative_integer(entry.get('rows')))):
            raise FlowRefused('inventory')
        records[name] = entry
    return records


def authenticate_files(directory: Path, manifest_name: str, detached_sha256: str,
                       members: tuple[str, ...], *, inventory_key: str | None = None,
                       member_pins: Mapping[str, str] | None = None) -> AuthenticatedFiles:
    '''Hash the detached manifest before parsing it, then hash only the named members.'''
    names = (manifest_name, *members)
    if (any(not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', name)
            for name in names) or len(set(names)) != len(names)):
        raise FlowRefused('inventory')
    if not _digest(detached_sha256):
        raise FlowRefused('detached_pin')
    manifest_path = directory / manifest_name
    initial = _verify_file(manifest_path, detached_sha256, 'detached_pin')
    try:
        manifest = _read_json(manifest_path)
    except (OSError, ValueError, RecursionError):
        raise FlowRefused('inventory') from None
    if _identity(manifest_path, 'member_identity') != initial:
        raise FlowRefused('member_identity')

    records = _selected_records(manifest, members, inventory_key)
    if member_pins is not None and (not isinstance(member_pins, Mapping) or any(
        name not in records or records[name]['sha256'] != pin for name, pin in member_pins.items()
    )):
        raise FlowRefused('member_identity')
    paths = {name: directory / name for name in members}
    identities = {manifest_path: initial}
    for name, entry in records.items():
        path = paths[name]
        identities[path] = _verify_file(path, entry['sha256'], 'member_identity', entry['size'])

    files = AuthenticatedFiles(manifest, records, paths, identities)
    files.recheck()
    return files


def authenticate_evidence(selection: EvidenceSelection) -> AuthenticatedEvidence:
    require_fixture_run(selection.run_id)
    directory = selection.data_root / 'derived/acs/targets' / selection.run_id
    files = authenticate_files(directory, 'outputs.json', selection.outputs_sha256,
                               REQUIRED_MEMBERS, member_pins=selection.member_pins)
    return AuthenticatedEvidence(selection.run_id, files)


PRODUCT_ID = '8d38d5d4875b7d3082d94d3d1e442153feb841e1a66bc852dd64598b4ca7116a'
PRODUCT = next(p for p in PRODUCTS if p.product_id == PRODUCT_ID)
TABLE_SCHEMAS = {
    'targets_observed': TARGET_SCHEMA,
    'target_support': SUPPORT_SCHEMA,
    'target_units': UNIT_SCHEMA,
    'replicate_estimates': REPLICATE_SCHEMA,
}
SCOPE = {
    'view': PRODUCT.view, 'source': 'acs', 'family': PRODUCT.family,
    'universe': PRODUCT.base_universe + ':' + PRODUCT.evidence_policy,
    'sample_set': PRODUCT.sample_set, 'vintage': PRODUCT.vintage,
}
WEIGHT_FIELDS = ['cell_mass', 'denominator_mass', 'cell_weight_sum_exact',
                 'denominator_weight_sum_exact']


@dataclass(frozen=True)
class EndpointKey:
    unit_type: str
    state_fips: str
    area_code: str
    puma_vintage: int


@dataclass(frozen=True)
class PublishedPanel:
    cells: pl.DataFrame


def _check_table(evidence, name, reported):
    member = name + '.parquet'
    path = evidence.files.paths[member]
    schema = TABLE_SCHEMAS[name]
    if list(pl.read_parquet_schema(path).items()) != list(schema.items()):
        raise FlowRefused('report_identity')
    rows = pl.scan_parquet(path).select(pl.len()).collect().item()
    for metadata in (reported, evidence.files.records[member]):
        if (not isinstance(metadata, dict) or not _nonnegative_integer(metadata.get('rows'))
                or metadata['rows'] != rows or metadata.get('columns') != list(schema)
                or metadata.get('schema') != {key: str(dtype) for key, dtype in schema.items()}):
            raise FlowRefused('report_identity')


def _reported_target_count(evidence):
    try:
        report = _read_json(evidence.files.paths['report.json'])
        if (report.get('schema_version') != SCHEMA_VERSION
                or report.get('run_id') != evidence.run_id
                or not isinstance(report.get('products'), list)
                or not isinstance(report.get('tables'), dict)):
            raise FlowRefused('report_identity')
        matches = [entry for entry in report['products'] if isinstance(entry, dict)
                   and isinstance(entry.get('product'), dict)
                   and entry['product'].get('product_id') == PRODUCT_ID]
        if len(matches) != 1:
            raise FlowRefused('report_identity')
        entry = matches[0]
        # JSON serialization preserves numeric types and represents registered years as an array.
        if (json.dumps(entry['product'], sort_keys=True) != json.dumps(asdict(PRODUCT),
                                                                       sort_keys=True)
                or not _nonnegative_integer(entry.get('target_rows'))):
            raise FlowRefused('report_identity')
        for name in TABLE_SCHEMAS:
            _check_table(evidence, name, report['tables'].get(name))
        return entry['target_rows']
    except (OSError, ValueError, RecursionError, pl.exceptions.PolarsError):
        raise FlowRefused('report_identity') from None


def _scan(evidence, name):
    return pl.scan_parquet(evidence.files.paths[name + '.parquet'])


def _observed_support(evidence, reported_count):
    observed = (_scan(evidence, 'targets_observed').with_columns(pl.lit('observed').alias('view'))
                .filter(**SCOPE))
    points = (observed.filter(measure='forward_share')
              .select(*STAT_KEY_COLUMNS, 'value', 'n_unweighted', 'n_weighted', 'flags').collect())
    support = (_scan(evidence, 'target_support').filter(
        **SCOPE, measure='forward_share', record_kind='cell', component_year=0,
        point_status='defined').select(*STAT_KEY_COLUMNS, 'product_id', 'pool_divisor',
                                       'n_unweighted', 'flags', *WEIGHT_FIELDS).collect())
    if any(frame.select(STAT_KEY_COLUMNS).is_duplicated().any() for frame in (points, support)):
        raise FlowRefused('panel_key')
    joined = points.join(support, on=STAT_KEY_COLUMNS, how='inner', suffix='_support')
    if joined.height != points.height or joined.height != support.height:
        raise FlowRefused('panel_key')
    flags = pl.col('flags')
    valid = (
        (pl.col('product_id') == PRODUCT_ID) & (pl.col('pool_divisor') == PRODUCT.pool_divisor)
        & (pl.col('n_unweighted') == pl.col('n_unweighted_support'))
        & (pl.col('n_unweighted') > 0) & (flags == pl.col('flags_support'))
        & flags.list.contains('size_gate_pending') & (flags == flags.list.unique().list.sort())
        & ~flags.list.eval(pl.element().is_null() | (pl.element().str.strip_chars() == ''))
        .list.any()
    )
    if joined.filter(~valid.fill_null(False)).height:
        raise FlowRefused('panel_support')
    # The producer counts both published measures in this single product record.
    totals = observed.filter(pl.col('measure').is_in(MEASURES))
    total_rows = totals.select(pl.len()).collect().item()
    if total_rows != reported_count:
        raise FlowRefused('report_identity')
    return joined.drop('n_unweighted_support', 'flags_support', 'pool_divisor')


def _resolve_endpoint(cells, registry, side, role, unit_type, area_type, required_role):
    kind, unit = f'unit_{side}_type', f'unit_{side}'
    keys = cells.select(kind, unit).unique()
    identities = registry.rename({'unit_type': kind, 'unit': unit}).join(
        keys.lazy(), on=[kind, unit], how='semi').collect()
    if identities.height != keys.height or identities.select(kind, unit).is_duplicated().any():
        raise FlowRefused('unit_identity')
    allowed = ['residence'] if required_role == 'residence' else ['workplace', 'migration']
    roles = pl.col('roles')
    canonical = pl.concat_str(pl.lit('geography:2020:'), pl.col(kind), pl.lit(':'),
                              'state_fips', 'area_code')
    valid = (
        (pl.col(kind) == unit_type) & (pl.col('kind') == 'native_area')
        & (pl.col('area_type') == area_type) & (pl.col('puma_vintage') == 2020)
        & pl.col('state_fips').str.contains(r'^[0-9]{2}$')
        & pl.col('area_code').str.contains(r'^[0-9]{5}$') & (pl.col(unit) == canonical)
        & roles.list.contains(required_role)
        & roles.list.eval(pl.element().is_in(allowed).fill_null(False)).list.all()
    )
    if identities.filter(~valid.fill_null(False)).height:
        raise FlowRefused('unit_identity')
    native_fields = ('state_fips', 'area_code', 'puma_vintage')
    return cells.join(identities.select(kind, unit, *(
        pl.col(name).alias(role + '_' + name) for name in native_fields)), on=[kind, unit])


# Native Decimal weights are serialized in fixed-point notation with trailing zeroes removed.
_NATIVE_WEIGHT = re.compile(r'(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?')


def _native_weight(raw):
    if not isinstance(raw, str) or len(raw) > 40 or not _NATIVE_WEIGHT.fullmatch(raw):
        raise FlowRefused('denominator_reconciliation')
    return Fraction(raw)


def _reconcile_denominators(cells):
    mass, denominator = pl.col('cell_mass'), pl.col('denominator_mass')
    pooled_cell = (pl.col('cell_weight_sum_exact').cast(pl.Float64, strict=False)
                   / PRODUCT.pool_divisor)
    pooled_denominator = (pl.col('denominator_weight_sum_exact').cast(pl.Float64, strict=False)
                          / PRODUCT.pool_divisor)
    valid = (
        mass.is_finite() & denominator.is_finite() & (mass > 0) & (denominator > 0)
        & (mass == pooled_cell) & (denominator == pooled_denominator)
        & (pl.col('value') == mass / denominator) & (pl.col('n_weighted') == mass)
    )
    if cells.filter(~valid.fill_null(False)).height:
        raise FlowRefused('denominator_reconciliation')
    sums, denominators = {}, {}
    for origin, cell_raw, denominator_raw in cells.select(
        'unit_a', 'cell_weight_sum_exact', 'denominator_weight_sum_exact'
    ).iter_rows():
        exact = _native_weight(denominator_raw)
        if denominators.setdefault(origin, exact) != exact:
            raise FlowRefused('denominator_reconciliation')
        sums[origin] = sums.get(origin, 0) + _native_weight(cell_raw)
    if sums != denominators:
        raise FlowRefused('denominator_reconciliation')


def read_panel(evidence: AuthenticatedEvidence) -> PublishedPanel:
    '''Reconcile every original published directed share before applying any scoring floor.'''
    evidence.files.recheck()
    report_count = _reported_target_count(evidence)
    cells = _observed_support(evidence, report_count)
    registry = _scan(evidence, 'target_units').select(
        'unit_type', 'unit', 'kind', 'roles', 'area_type', 'puma_vintage', 'state_fips',
        'area_code')
    cells = _resolve_endpoint(cells, registry, 'a', 'origin', 'residence_puma', 'residence',
                              'residence')
    cells = _resolve_endpoint(cells, registry, 'b', 'destination', 'work_migration_puma',
                              'work_migration', 'workplace')
    _reconcile_denominators(cells)
    evidence.files.recheck()
    return PublishedPanel(cells)


def read_replicates(evidence: AuthenticatedEvidence, score_keys: pl.DataFrame) -> pl.DataFrame:
    '''Retain every replicate row for the scored keys, including evidence of conflicts.'''
    evidence.files.recheck()
    member = 'replicate_estimates.parquet'
    if list(pl.read_parquet_schema(evidence.files.paths[member]).items()) != list(
            REPLICATE_SCHEMA.items()):
        raise FlowRefused('report_identity')
    projected = (_scan(evidence, 'replicate_estimates').filter(**SCOPE, measure='forward_share')
                 .select(*STAT_KEY_COLUMNS, 'product_id', 'replicate', 'estimate', 'status',
                         'reason').join(score_keys.lazy().select(STAT_KEY_COLUMNS),
                                        on=STAT_KEY_COLUMNS, how='semi').collect())
    evidence.files.recheck()
    return projected
