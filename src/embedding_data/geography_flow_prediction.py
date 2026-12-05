'''Prediction from an independently pinned fixture package on its complete workplace frame.'''

import math
import re
from collections import Counter
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType

import polars as pl

from embedding_data.geography_flow_evidence import (
    AuthenticatedFiles,
    EndpointKey,
    FlowRefused,
    authenticate_files,
)

EARTH_RADIUS_KM = 6371.
SHARE_SUM_TOLERANCE = 1e-12
UNIT_TYPE = {'origin': 'residence_puma', 'workplace': 'work_migration_puma'}
KEY_SCHEMA = {
    'unit_type': pl.String, 'state_fips': pl.String, 'area_code': pl.String,
    'puma_vintage': pl.Int64,
}
MAP_SCHEMA = KEY_SCHEMA | {
    'role': pl.String, 'feature_id': pl.String, 'unresolved_reason': pl.String,
}
FEATURE_SCHEMA = KEY_SCHEMA | {
    'role': pl.String, 'feature_id': pl.String, 'latitude_deg': pl.Float64,
    'longitude_deg': pl.Float64, 'jobs': pl.Float64, 'vector': pl.List(pl.Float64),
}
MEMBERS = ('frame.parquet', 'endpoint_map.parquet', 'features.parquet')

type Vector = tuple[float, ...]
type Matrix = tuple[Vector, ...]
type Shares = Mapping[EndpointKey, float]


@dataclass(frozen=True)
class PredictionSelection:
    root: Path
    package_sha256: str


@dataclass(frozen=True)
class OriginPrediction:
    reference: Shares | None
    candidate: Shares | None
    reference_reason: str | None
    candidate_reason: str | None


@dataclass(frozen=True)
class _Feature:
    point: tuple[float, float] | None
    jobs: float | None
    vector: Vector | None


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _receipts(envelope):
    fields = ('package_id', 'package_version', 'artifact_id', 'artifact_version',
              'training_lineage', 'frame_id', 'frame_version', 'eligibility_evidence',
              'map_version', 'predictor_version', 'reference_receipt', 'point_receipt',
              'jobs_receipt')
    digests = ('artifact_sha256', 'preprocessing_sha256', 'prediction_code_sha256')
    sources = envelope.get('feature_sources')
    if (envelope.get('schema_version') != 'geography-flow-fixture-v1'
            or not all(_text(envelope.get(name)) for name in fields)
            or not all(isinstance(envelope.get(name), str) and
                       re.fullmatch(r'[a-f0-9]{64}', envelope[name]) for name in digests)
            or not isinstance(sources, list) or not sources or not all(map(_text, sources))):
        raise FlowRefused('prediction_receipt')
    calibration = envelope.get('calibration_receipt')
    fields = ('source', 'scope', 'reference_version', 'candidate_version',
              'independence_evidence', 'descriptive_overlap_evidence')
    if (not isinstance(calibration, dict)
            or not all(_text(calibration.get(name)) for name in fields)
            or calibration.get('objective') != 'conditional_likelihood'
            or calibration.get('fit_order') != ['reference', 'W']):
        raise FlowRefused('prediction_receipt')


def _finite(value):
    try:
        return type(value) in (float, int) and math.isfinite(value)
    except OverflowError:
        return False


def _parameters(envelope):
    alpha, beta, matrix = (envelope.get(name) for name in ('alpha', 'beta', 'W'))
    if (not _finite(alpha) or not _finite(beta) or not isinstance(matrix, list) or not matrix
            or not all(isinstance(row, list) and row and len(row) == len(matrix[0])
                       and all(map(_finite, row)) for row in matrix)):
        raise FlowRefused('prediction_parameters')
    return float(alpha), float(beta), tuple(tuple(map(float, row)) for row in matrix)


def _table(files, name, schema, reason):
    try:
        frame = pl.read_parquet(files.paths[name], glob=False)
    except (OSError, pl.exceptions.PolarsError):
        raise FlowRefused(reason) from None
    if dict(frame.schema) != schema:
        raise FlowRefused(reason)
    return frame.iter_rows(named=True)


def _endpoint(row, role, reason):
    key = EndpointKey(**{name: row[name] for name in KEY_SCHEMA})
    if (role not in UNIT_TYPE or key.unit_type != UNIT_TYPE[role] or key.puma_vintage != 2020
            or not re.fullmatch(r'[0-9]{2}', key.state_fips or '')
            or not re.fullmatch(r'[0-9]{5}', key.area_code or '')):
        raise FlowRefused(reason)
    return key


def _frame(files):
    keys = [_endpoint(row, 'workplace', 'prediction_frame')
            for row in _table(files, 'frame.parquet', KEY_SCHEMA, 'prediction_frame')]
    if not keys or len(set(keys)) != len(keys):
        raise FlowRefused('prediction_frame')
    return tuple(sorted(keys, key=lambda key: (key.state_fips, key.area_code)))


def _feature(row, dimension):
    lat, lon, jobs, vector = (row[name] for name in ('latitude_deg', 'longitude_deg', 'jobs',
                                                     'vector'))
    invalid_vector = vector is not None and (
        len(vector) != dimension or any(v is not None and not _finite(v) for v in vector))
    if ((lat is not None and not -90 <= lat <= 90)
            or (lon is not None and not -180 <= lon <= 180)
            or (jobs is not None and (not _finite(jobs) or jobs < 0))
            or invalid_vector):
        raise FlowRefused('prediction_features')
    point = None
    if lat is not None and lon is not None:
        # Longitudes at either pole and the two date-line labels denote identical locations.
        if abs(lat) == 90.:
            lon = 0.
        elif lon == 180.:
            lon = -180.
        point = (math.radians(lat), math.radians(lon))
    return _Feature(point, jobs, None if vector is None or None in vector else tuple(vector))


def _mapping(files, matrix):
    records, counts = {}, Counter()
    for row in _table(files, 'features.parquet', FEATURE_SCHEMA, 'prediction_features'):
        role, ident = row['role'], row['feature_id']
        key = _endpoint(row, role, 'prediction_mapping')
        if not _text(ident) or (role, ident) in records:
            raise FlowRefused('prediction_mapping')
        size = len(matrix) if role == 'origin' else len(matrix[0])
        records[role, ident] = (key, _feature(row, size))
        counts[role, key] += 1

    mapping = {}
    for row in _table(files, 'endpoint_map.parquet', MAP_SCHEMA, 'prediction_mapping'):
        role, ident, reason = row['role'], row['feature_id'], row['unresolved_reason']
        key = _endpoint(row, role, 'prediction_mapping')
        if ((role, key) in mapping or (ident is None) == (reason is None)
                or (reason is not None and reason not in ('missing', 'ambiguous'))
                or (ident is not None and not _text(ident))):
            raise FlowRefused('prediction_mapping')
        if reason is not None:
            mapping[role, key] = reason
            continue
        record = records.get((role, ident))
        if record is None:
            mapping[role, key] = 'missing'
        else:
            actual_key, feature = record
            if actual_key != key or counts[role, key] != 1:
                raise FlowRefused('prediction_mapping')
            mapping[role, key] = feature
    return MappingProxyType(mapping)


def _distance_km(origin, destination):
    lat1, lon1 = origin
    lat2, lon2 = destination
    haversine = (math.sin((lat2-lat1)/2)**2
                 + math.cos(lat1)*math.cos(lat2)*math.sin((lon2-lon1)/2)**2)
    return EARTH_RADIUS_KM * 2 * math.asin(math.sqrt(min(1., max(0., haversine))))


def _shares(frame, logits):
    if len(logits) != len(frame) or not all(map(math.isfinite, logits)):
        raise FlowRefused('prediction_normalization')
    peak = max(logits)
    weights = tuple(math.exp(score - peak) for score in logits)
    total = math.fsum(weights)
    shares = tuple(weight / total for weight in weights)
    return _validated_shares(frame, shares)


def _validated_shares(frame, shares):
    if (not all(math.isfinite(p) and p >= 0 for p in shares)
            or abs(math.fsum(shares) - 1.) > SHARE_SUM_TOLERANCE):
        raise FlowRefused('prediction_normalization')
    return MappingProxyType(dict(zip(frame, shares, strict=True)))


@dataclass(frozen=True)
class FrozenPredictors:
    files: AuthenticatedFiles
    frame: tuple[EndpointKey, ...]
    _mapping: Mapping[tuple[str, EndpointKey], _Feature | str]
    _alpha: float
    _beta: float
    _matrix: Matrix

    def endpoint_disposition(self, key: EndpointKey, role: str) -> tuple[str | None, str | None]:
        record = self._mapping.get((role, key), 'missing')
        if isinstance(record, str):
            return record, record
        if record.point is None:
            return 'missing_point', 'missing_point'
        if role == 'workplace' and record.jobs is None:
            return 'missing_jobs', 'missing_jobs'
        return None, 'missing_vector' if record.vector is None else None

    def predict_origin(self, origin: EndpointKey) -> OriginPrediction:
        reference_reason, candidate_reason = self.endpoint_disposition(origin, 'origin')
        for key in self.frame:
            ref_gap, cand_gap = self.endpoint_disposition(key, 'workplace')
            reference_reason = reference_reason or ref_gap
            candidate_reason = candidate_reason or cand_gap
        if reference_reason:
            return OriginPrediction(None, None, reference_reason, candidate_reason)

        start = self._mapping['origin', origin]
        stops = tuple(self._mapping['workplace', key] for key in self.frame)
        reference = tuple(self._beta * math.log1p(stop.jobs)
                          - self._alpha * math.log1p(_distance_km(start.point, stop.point))
                          for stop in stops)
        ref_shares = _shares(self.frame, reference)
        if candidate_reason:
            return OriginPrediction(ref_shares, None, None, candidate_reason)
        try:
            # Project once per origin. Matrix columns align with workplace vector components.
            projected = tuple(math.sumprod(start.vector, col) for col in zip(*self._matrix))
            candidate = tuple(score + math.sumprod(projected, stop.vector)
                              for score, stop in zip(reference, stops, strict=True))
        except (OverflowError, ValueError):
            raise FlowRefused('prediction_normalization') from None
        return OriginPrediction(ref_shares, _shares(self.frame, candidate), None, None)


def load_predictors(
    selection: PredictionSelection, *,
    on_authenticated: Callable[[AuthenticatedFiles], None] | None = None,
) -> FrozenPredictors:
    '''Report verified file identities before validating the package contents.'''
    files = authenticate_files(selection.root, 'package.json', selection.package_sha256, MEMBERS,
                               inventory_key='files')
    if on_authenticated is not None:
        on_authenticated(files)
    _receipts(files.manifest)
    alpha, beta, matrix = _parameters(files.manifest)
    frame = _frame(files)
    mapping = _mapping(files, matrix)
    files.recheck()
    return FrozenPredictors(files, frame, mapping, alpha, beta, matrix)
