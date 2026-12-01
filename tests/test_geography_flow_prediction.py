'''Directed predictions use only the independently frozen native workplace domain.'''

import json
import math
from dataclasses import replace

import polars as pl
import pytest
from geography_flow_fixtures import repin_predictors, write_predictors

from embedding_data.geography_flow_evidence import EndpointKey, FlowRefused
from embedding_data.geography_flow_prediction import load_predictors
from embedding_data.manifest import sha256_file

def origin(state):
    return EndpointKey('residence_puma', state, '00001', 2020)


def workplace(state):
    return EndpointKey('work_migration_puma', state, '00001', 2020)


@pytest.fixture
def package(tmp_path):
    return write_predictors(tmp_path)


def change_rows(package, name, change):
    path = package.root / (name + '.parquet')
    frame = pl.read_parquet(path)
    rows = frame.to_dicts()
    change(rows)
    pl.DataFrame(rows, schema=frame.schema).write_parquet(path)
    return repin_predictors(package)


def change_envelope(package, change):
    path = package.root / 'package.json'
    data = json.loads(path.read_bytes())
    change(data)
    path.write_text(json.dumps(data).replace('"overflow-float"', '1e999'))
    return replace(package, package_sha256=sha256_file(path))


def test_full_frame_normalizes_unobserved_and_within_area_destinations(package):
    predictors = load_predictors(package)
    assert predictors.frame == tuple(workplace(state) for state in ('01', '02', '04'))
    prediction = predictors.predict_origin(origin('01'))
    assert tuple(prediction.reference) == tuple(prediction.candidate) == predictors.frame
    assert tuple(prediction.reference.values()) == pytest.approx((1/3, 1/3, 1/3))
    assert tuple(prediction.candidate.values()) == pytest.approx((1/7, 2/7, 4/7))
    assert (prediction.reference_reason, prediction.candidate_reason) == (None, None)
    reverse = predictors.predict_origin(origin('02'))
    assert tuple(reverse.candidate.values()) == pytest.approx((4/7, 1/7, 2/7))
    assert prediction.candidate[workplace('02')] != reverse.candidate[workplace('01')]


def test_gravity_formula_and_stability(package):
    def set_features(rows):
        for row in rows:
            row['longitude_deg'] = 179.
            if row['feature_id'] == 'workplace-02':
                row.update(longitude_deg=-179., jobs=3.)

    package = change_rows(package, 'features', set_features)
    package = change_rows(package, 'frame', lambda rows: rows.pop(0))
    first = load_predictors(package).predict_origin(origin('01'))
    weight = 4 / (1 + 6371 * math.radians(2))
    assert tuple(first.reference.values()) == pytest.approx((1 / (1 + weight), weight/(1+weight)))
    expected = (1 / (1 + 2*weight), 2*weight / (1 + 2*weight))
    assert tuple(first.candidate.values()) == pytest.approx(expected)
    package = change_envelope(package, lambda data: data['W'][0].__setitem__(2, 1000.))
    offset = load_predictors(package).predict_origin(origin('01'))
    assert tuple(offset.candidate.values()) == pytest.approx(expected, abs=1e-12, rel=0)


def test_distinct_frozen_coefficients_and_latitude(package):
    def set_features(rows):
        rows[0].update(latitude_deg=60.)
        rows[2].update(latitude_deg=60.)
        rows[3].update(latitude_deg=60., longitude_deg=180., jobs=7.)
        rows[4].update(latitude_deg=-30.)
    package = change_rows(package, 'features', set_features)
    package = change_envelope(package, lambda data: data.update(alpha=.5, beta=2.))
    prediction = load_predictors(package).predict_origin(origin('01'))
    weights = (1., 64 / math.sqrt(1+6371*math.pi/3), 1 / math.sqrt(1+6371*math.pi/2))
    directed = (weights[0], weights[1]*2, weights[2]*4)
    assert tuple(prediction.reference.values()) == pytest.approx([v/sum(weights) for v in weights])
    assert tuple(prediction.candidate.values()) == pytest.approx(
        [v/sum(directed) for v in directed])


def test_frame_only_destination_requires_both_models(package):
    package = change_rows(package, 'features', lambda rows: rows[-1].update(vector=None))
    predictors = load_predictors(package)
    reasons = predictors.endpoint_disposition(workplace('04'), 'workplace')
    assert reasons == (None, 'missing_vector')
    for state in ('01', '02'):
        prediction = predictors.predict_origin(origin(state))
        assert tuple(prediction.reference) == predictors.frame
        assert prediction.reference_reason is None
        assert prediction.candidate is None and prediction.candidate_reason == 'missing_vector'


@pytest.mark.parametrize(('edit', 'expected'), [
    ('missing', 'missing'), ('ambiguous', 'ambiguous'), ('absent-map', 'missing'),
    ('absent-feature', 'missing'),
])
def test_unresolved_origin_has_no_fallback(package, edit, expected):
    if edit == 'absent-feature':
        package = change_rows(package, 'features', lambda rows: rows.pop(0))
    elif edit == 'absent-map':
        package = change_rows(package, 'endpoint_map', lambda rows: rows.pop(0))
    else:
        package = change_rows(package, 'endpoint_map', lambda rows: rows[0].update(
            feature_id=None, unresolved_reason=edit))
    predictors = load_predictors(package)
    assert predictors.endpoint_disposition(origin('01'), 'origin') == (expected, expected)
    result = predictors.predict_origin(origin('01'))
    assert result.reference is result.candidate is None
    assert (result.reference_reason, result.candidate_reason) == (expected, expected)
    assert predictors.predict_origin(origin('02')).candidate is not None


@pytest.mark.parametrize(('index', 'field', 'value', 'expected'), [
    (0, 'latitude_deg', None, 'missing_point'), (2, 'longitude_deg', None, 'missing_point'),
    (3, 'jobs', None, 'missing_jobs'), (0, 'vector', [None, 1.], 'missing_vector'),
])
def test_missing_input_disposition(package, index, field, value, expected):
    package = change_rows(package, 'features', lambda rows: rows[index].update({field: value}))
    prediction = load_predictors(package).predict_origin(origin('01'))
    assert prediction.candidate is None and prediction.candidate_reason == expected
    if field == 'vector':
        assert prediction.reference is not None and prediction.reference_reason is None
    else:
        assert prediction.reference is None and prediction.reference_reason == expected


def duplicate(rows):
    rows.append(rows[0].copy())


@pytest.mark.parametrize(('table', 'change', 'reason'), [
    ('frame', duplicate, 'frame'), ('frame', list.clear, 'frame'),
    ('frame', lambda r: r[0].update(unit_type='residence_puma'), 'frame'),
    ('frame', lambda r: r[0].update(state_fips='1'), 'frame'),
    ('frame', lambda r: r[0].update(area_code='1'), 'frame'),
    ('frame', lambda r: r[0].update(puma_vintage=2010), 'frame'),
    ('endpoint_map', duplicate, 'mapping'),
    ('endpoint_map', lambda r: r[0].update(role='workplace'), 'mapping'),
    ('endpoint_map', lambda r: r[0].update(unresolved_reason='missing'), 'mapping'),
    ('endpoint_map', lambda r: r[0].update(feature_id=None), 'mapping'),
    ('endpoint_map', lambda r: r[0].update(feature_id=None, unresolved_reason='x'), 'mapping'),
    ('features', lambda r: r[0].update(state_fips='06'), 'mapping'),
    ('features', lambda r: r[0].update(area_code='00002'), 'mapping'),
    ('features', lambda r: r[0].update(role='workplace'), 'mapping'),
    ('features', duplicate, 'mapping'),
    ('features', lambda r: r.append(r[0] | {'feature_id': 'another'}), 'mapping'),
    ('features', lambda r: r[0].update(latitude_deg=90.1), 'features'),
    ('features', lambda r: r[0].update(longitude_deg=-180.1), 'features'),
    ('features', lambda r: r[2].update(jobs=-1.), 'features'),
    ('features', lambda r: r[2].update(jobs=math.inf), 'features'),
    ('features', lambda r: r[2].update(latitude_deg=math.nan), 'features'),
    ('features', lambda r: r[2].update(longitude_deg=math.nan), 'features'),
    ('features', lambda r: r[2].update(vector=[1., math.inf, 1.]), 'features'),
    ('features', lambda r: r[0].update(vector=[1.]), 'features'),
    ('features', lambda r: r[2].update(vector=[1., 1.]), 'features'),
], ids=['repeat-frame', 'empty-frame', 'frame-role', 'state-width', 'area-width', 'vintage',
        'repeat-map', 'map-role', 'both-map-values', 'neither-map-value', 'unknown-map-reason',
        'different-state', 'different-area', 'feature-role', 'repeat-feature', 'ambiguous-feature',
        'latitude-range', 'longitude-range', 'negative-jobs', 'infinite-jobs', 'nan-latitude',
        'nan-longitude', 'infinite-vector', 'origin-dimension', 'workplace-dimension'])
def test_invalid_prediction_package(package, table, change, reason):
    package = change_rows(package, table, change)
    with pytest.raises(FlowRefused, match='^prediction_' + reason + '$'):
        load_predictors(package)


@pytest.mark.parametrize(('field', 'value'), [
    ('alpha', 'overflow-float'), ('beta', True), ('W', []), ('W', [[], []]),
    ('W', [[1., 0.], [0.]]), ('W', [[1., 0., 0.], [0., 'overflow-float', 0.]]),
], ids=['alpha-infinite', 'beta-boolean', 'empty-matrix', 'empty-row', 'ragged',
        'matrix-infinite'])
def test_invalid_parameters(package, field, value):
    package = change_envelope(package, lambda data: data.update({field: value}))
    with pytest.raises(FlowRefused, match='^prediction_parameters$'):
        load_predictors(package)


@pytest.mark.parametrize(('field', 'value'), [
    ('schema_version', 'other'), ('artifact_sha256', 'unverified'),
    ('preprocessing_sha256', 'b'*63), ('prediction_code_sha256', None),
    ('training_lineage', ' '), ('eligibility_evidence', None), ('feature_sources', []),
    ('reference_receipt', ''), ('point_receipt', ''), ('jobs_receipt', ''),
    ('calibration_receipt', None), ('source', ''), ('scope', ''), ('objective', 'unspecified'),
    ('fit_order', ['W', 'reference']), ('reference_version', ''), ('candidate_version', ''),
    ('independence_evidence', None), ('descriptive_overlap_evidence', None),
], ids=['schema', 'artifact-digest', 'preprocessing-digest', 'code-digest', 'training-lineage',
        'eligibility', 'sources', 'reference', 'point', 'jobs', 'calibration', 'source', 'scope',
        'objective', 'fit-order', 'reference-version', 'candidate-version', 'independence',
        'descriptive-overlap'])
def test_invalid_lineage_receipt(package, field, value):
    def edit(data):
        record = data if field in data else data['calibration_receipt']
        if value is None:
            del record[field]
        else:
            record[field] = value
    with pytest.raises(FlowRefused, match='^prediction_receipt$'):
        load_predictors(change_envelope(package, edit))


def test_package_pins_precede_all_parsing(package, monkeypatch):
    (package.root / 'features.parquet').write_bytes(b'invalid unpinned bytes')
    def unexpected(*args, **kwargs):
        pytest.fail('parsed before authentication')
    monkeypatch.setattr(pl, 'read_parquet', unexpected)
    monkeypatch.setattr(pl, 'read_parquet_schema', unexpected)
    with pytest.raises(FlowRefused, match='^member_identity$'):
        load_predictors(package)


def test_nonfinite_logit_refuses_even_with_another_model_unavailable(package):
    package = change_rows(package, 'features', lambda r: r[2].update(jobs=10., vector=None))
    package = change_envelope(package, lambda data: data.update(beta=1e308))
    with pytest.raises(FlowRefused, match='^prediction_normalization$'):
        load_predictors(package).predict_origin(origin('01'))


def test_bilinear_overflow_refuses(package):
    package = change_rows(package, 'features', lambda r: r[0].update(vector=[1e308, 1.]))
    package = change_envelope(package, lambda data: data['W'][0].__setitem__(0, 10.))
    with pytest.raises(FlowRefused, match='^prediction_normalization$'):
        load_predictors(package).predict_origin(origin('01'))


@pytest.mark.parametrize(('name', 'reason'), [('frame', 'frame'), ('endpoint_map', 'mapping'),
                                             ('features', 'features')])
def test_typed_columns_are_required(package, name, reason):
    path = package.root / (name + '.parquet')
    pl.read_parquet(path).with_columns(pl.col('puma_vintage').cast(pl.Int32)).write_parquet(path)
    with pytest.raises(FlowRefused, match='^prediction_' + reason + '$'):
        load_predictors(repin_predictors(package))


def test_files_stay_pinned_through_parsing(package, monkeypatch):
    original = pl.read_parquet
    def replacing_read(path, *args, **kwargs):
        parsed = original(path, *args, **kwargs)
        if path.name == 'features.parquet':
            replacement = package.root / 'identical-copy'
            replacement.write_bytes(path.read_bytes())
            replacement.replace(path)
        return parsed
    monkeypatch.setattr(pl, 'read_parquet', replacing_read)
    with pytest.raises(FlowRefused, match='^member_identity$'):
        load_predictors(package)


@pytest.mark.parametrize('field', [
    'package_id', 'package_version', 'artifact_id', 'artifact_version', 'frame_id',
    'frame_version', 'map_version', 'predictor_version',
])
def test_package_versions_and_ids_are_required(package, field):
    with pytest.raises(FlowRefused, match='^prediction_receipt$'):
        load_predictors(change_envelope(package, lambda data: data.pop(field)))


@pytest.mark.parametrize(('logits', 'frame_size'), [((0.,), 2), ((0., 1., 2.), 2)])
def test_incomplete_or_excess_logits_cannot_normalize(logits, frame_size):
    from embedding_data.geography_flow_prediction import _shares
    with pytest.raises(FlowRefused, match='^prediction_normalization$'):
        _shares((workplace('01'), workplace('02'))[:frame_size], logits)


@pytest.mark.parametrize('shares', [
    (float('nan'), .5), (float('inf'), 0.), (-.125, 1.125), (.5, .5 + 2e-12),
], ids=['nan', 'infinite', 'negative-with-unit-sum', 'outside-unit-tolerance'])
def test_normalized_probabilities_meet_postconditions(shares):
    from embedding_data.geography_flow_prediction import _validated_shares
    frame = (workplace('01'), workplace('02'))
    with pytest.raises(FlowRefused, match='^prediction_normalization$'):
        _validated_shares(frame, shares)
    assert tuple(_validated_shares(frame, (.5, .5 + .5e-12))) == frame


@pytest.mark.parametrize('parameter', ['alpha', 'beta'])
def test_each_frozen_gravity_coefficient_is_finite(package, parameter):
    with pytest.raises(FlowRefused, match='^prediction_parameters$'):
        load_predictors(change_envelope(package, lambda data: data.update(
            {parameter: 'overflow-float'})))


def test_prediction_reads_literal_authenticated_root(tmp_path):
    literal = tmp_path / 'package[12]'
    package = write_predictors(literal)
    sibling = write_predictors(tmp_path / 'package1')
    change_rows(sibling, 'features', lambda rows: rows[-1].update(vector=None))
    actual = load_predictors(package).predict_origin(origin('01'))
    assert tuple(actual.candidate.values()) == pytest.approx((1/7, 2/7, 4/7))


def test_evidence_reads_literal_authenticated_root(tmp_path):
    from geography_flow_fixtures import write_evidence

    from embedding_data.acs_target_contract import STAT_KEY_COLUMNS
    from embedding_data.geography_flow_evidence import (
        authenticate_evidence,
        read_panel,
        read_replicates,
    )

    source = write_evidence(tmp_path / 'bundle')
    literal = tmp_path / 'bundle[12]'
    source.data_root.rename(literal)
    sibling = write_evidence(tmp_path / 'bundle1')
    directory = sibling.data_root / 'derived/acs/targets' / sibling.run_id
    for path in directory.glob('*.parquet'):
        path.write_bytes(b'not the authenticated evidence member')
    evidence = authenticate_evidence(replace(source, data_root=literal))
    cells = read_panel(evidence).cells
    assert cells.height == 3
    replicates = read_replicates(evidence, cells.select(STAT_KEY_COLUMNS))
    assert replicates.height == 240


def test_feature_ids_are_scoped_to_the_ordered_role(package):
    def remap(rows):
        for row in rows:
            if row['state_fips'] == '01':
                row['feature_id'] = 'shared'
    package = change_rows(package, 'endpoint_map', remap)
    def keep_only_workplace(rows):
        remap(rows)
        rows.pop(0)
    package = change_rows(package, 'features', keep_only_workplace)
    predictors = load_predictors(package)
    assert predictors.endpoint_disposition(origin('01'), 'origin') == ('missing', 'missing')
    assert predictors.endpoint_disposition(workplace('01'), 'workplace') == (None, None)
    missing = predictors.predict_origin(origin('01'))
    assert missing.candidate is missing.reference is None
    other = predictors.predict_origin(origin('02'))
    assert tuple(other.candidate.values()) == pytest.approx((4/7, 1/7, 2/7))


@pytest.mark.parametrize(('latitude', 'lon_a', 'lon_b'), [
    (42., 180., -180.), (90., 123., -47.), (-90., -15., 92.),
], ids=['antimeridian', 'north-pole', 'south-pole'])
def test_equivalent_coordinates_have_zero_distance(package, latitude, lon_a, lon_b):
    def place_endpoints(rows):
        for row in rows:
            row.update(latitude_deg=latitude, longitude_deg=lon_a)
        rows[3].update(longitude_deg=lon_b)
    package = change_rows(package, 'features', place_endpoints)
    package = change_envelope(package, lambda data: data.update(alpha=1e20))
    result = load_predictors(package).predict_origin(origin('01'))
    assert tuple(result.reference.values()) == (1/3, 1/3, 1/3)
    assert tuple(result.candidate.values()) == pytest.approx((1/7, 2/7, 4/7))
