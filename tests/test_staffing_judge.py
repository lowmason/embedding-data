import random
from dataclasses import replace
from fractions import Fraction

import numpy as np
import pytest
from staffing_fixtures import StaffingFixture, typed, unit_row
from test_staffing_predictions import fixture_inputs

from embedding_data.acs_target_contract import REPLICATES
from embedding_data.staffing_evidence import (
    PAYLOAD_MEMBERS,
    PRODUCT_ID,
    FixtureApproval,
    FixtureSource,
    StaffingRefused,
)
from embedding_data.staffing_judge import (
    concordance_credit,
    evaluate_fixture,
    score_staffing,
    staffing_decision,
)
from embedding_data.staffing_panel import UnitIdentity
from embedding_data.staffing_predictions import FrozenInputs, MappingEntry, make_pairs

def test_point_concordance_weights_industries_equally():
    rows = [('A', 'x', .6), ('A', 'y', .3), ('A', 'z', .1), ('B', 'x', .6), ('B', 'y', .4)]
    panel, frozen = fixture_inputs(rows + [(str(i), 'x', .5) for i in range(255)])
    keys = [(i, o) for i, o, _ in rows]
    frozen = replace(
        frozen, candidate_scores=dict(frozen.candidate_scores) | dict(zip(keys, (3, 3, 1, 0, 1))),
        reference_scores=dict(frozen.reference_scores) | dict(zip(keys, (2, 1, 3, 2, 1))),
    )
    replicates = {point.key: (point.value,) * 80 for point in panel.retained}
    summary = score_staffing(make_pairs(panel, frozen), replicates)
    assert summary.waterfall == (257, 2, 2, 2)
    assert summary.pair_count == 4
    assert (summary.candidate_score_ties, summary.reference_score_ties) == (1, 0)
    assert summary.candidate_mean == pytest.approx(5 / 12)
    assert summary.reference_mean == pytest.approx(2 / 3)
    assert summary.delta == pytest.approx(-1 / 4)
    assert summary.coverage == pytest.approx(2 / 257)
    assert summary.replicate_range == (-.25, -.25)
    assert summary.exclusions == panel.screen_exclusions


def test_coordinated_replicates_keep_the_point_pairs():
    panel, frozen = fixture_inputs([('A', 'x', .6), ('A', 'y', .4)])
    pairs = make_pairs(panel, replace(frozen, reference_scores={('A', 'x'): 0, ('A', 'y'): 1}))
    replicates = {('A', 'x'): (.6,) * 78 + (.3, .4), ('A', 'y'): (.4,) * 80}
    summary = score_staffing(pairs, replicates)
    assert concordance_credit(0, 1) == concordance_credit(0, -1) == 1
    assert summary.delta == 1
    assert summary.replicate_range == (-1., 1.)
    assert summary.replicate_positive == 78
    assert summary.replicate_se == pytest.approx(.5)
    assert not summary.decision.positive


@pytest.mark.parametrize('usable,gain,last,reason', [
    (232, Fraction(1, 50), (1,), None),
    (231, Fraction(1, 50), (1,), 'coverage_below_floor'),
    (232, Fraction(199, 10_000), (1,), 'gain_below_floor'),
    (232, Fraction(1, 50), (0,), 'replicates_not_all_positive'),
    (232, Fraction(1, 50), (-1,), 'replicates_not_all_positive'),
    (232, Fraction(1, 50), (), 'replicate_integrity'),
])
def test_decision_thresholds(usable, gain, last, reason):
    decision = staffing_decision(usable, gain, (Fraction(1),) * 79 + last)
    assert decision.positive == (reason is None)
    assert decision.reasons == (() if reason is None else (reason,))


def test_no_usable_pairs_has_no_score():
    panel, frozen = fixture_inputs([('A', 'x', .6)])
    summary = score_staffing(make_pairs(panel, frozen), {})
    assert summary.candidate_mean is summary.reference_mean is summary.delta is None
    assert summary.replicate_se is summary.replicate_range is summary.replicate_positive is None
    assert summary.coverage == summary.pair_count == 0
    assert not summary.decision.positive
    assert 'no_usable_pairs' in summary.decision.reasons


def sealed_fixture():
    fixture = StaffingFixture()
    industries = [str(1000 + i) for i in range(257)]
    scores = {(i, o): v for i in industries for o, v in [('21', 2), ('22', 1)]}
    mapping = {}
    for role, tokens in [('industry', industries), ('occupation', ['21', '22'])]:
        for token in tokens:
            row = unit_row(role, token)
            identity = UnitIdentity(*(row['code_' + field] for field in (
                'system', 'source_scheme', 'native_vintage', 'code_lookup_id',
                'source_token', 'paired_census_code',
            )))
            mapping[typed(row)] = MappingEntry(identity, 'mapped', token, 'fixture crosswalk')
    for index, industry in enumerate(industries):
        for occupation, value in [('21', .6), ('22', .4)]:
            if index >= 232 and occupation == '22':
                continue
            key = fixture.cell(industry, occupation, value, se=.01)
            if index < 232:
                fixture.replicates.extend(
                    key | dict(product_id=PRODUCT_ID, pool_divisor=2, replicate=n,
                               status='defined', estimate=value) for n in REPLICATES
                )
    return fixture, mapping, scores


def fixture_opening(fixture, path):
    path.mkdir()
    with fixture.open(path) as evidence:
        request = evidence.receipt.request
    names = ('outputs.json', *PAYLOAD_MEMBERS)
    source = FixtureSource({name: (path / name).read_bytes() for name in names})
    return request, FixtureApproval(request), source


def test_end_to_end_staffing_fixture(tmp_path):
    fixture, mapping, scores = sealed_fixture()
    opening = fixture_opening(fixture, tmp_path / 'original')
    request, approval, _ = opening
    frozen = FrozenInputs(
        request.frozen, mapping, frozenset(i for i, _ in scores), frozenset(['21', '22']),
        scores, {k: -v for k, v in scores.items()},
    )
    log = []
    report = evaluate_fixture(*opening, frozen, log.append)
    assert log == [request]
    assert report.receipt.request == request
    assert report.evidence_kind == 'fixture'
    assert report.summary.waterfall == (257, 232, 232, 232)
    assert (report.summary.candidate_mean, report.summary.reference_mean) == (1., 0.)
    assert report.summary.replicate_positive == 80
    assert report.summary.decision.positive

    class Unreadable:
        def open_member(self, name):
            pytest.fail(f'unexpected evidence access: {name}')

    with pytest.raises(StaffingRefused, match='^frozen_identity$'):
        evaluate_fixture(request, approval, Unreadable(), replace(
            frozen, identity=replace(frozen.identity, rules='b' * 64),
        ), log.append)
    assert log == [request]

    singleton = fixture.targets[-1]['unit_a']
    rng = random.Random(42)
    for rows in (fixture.targets, fixture.support, fixture.replicates):
        rng.shuffle(rows)
    shuffled = fixture_opening(fixture, tmp_path / 'shuffled')
    assert evaluate_fixture(*shuffled, frozen, log.append).summary == report.summary
    missing = fixture.replicates.pop()
    with pytest.raises(StaffingRefused, match='^replicate_integrity$'):
        evaluate_fixture(*fixture_opening(fixture, tmp_path / 'missing'), frozen, log.append)
    fixture.replicates.append(missing)
    fixture.targets = [row for row in fixture.targets if row['unit_a'] != singleton]
    fixture.support = [row for row in fixture.support if row['unit_a'] != singleton]
    with pytest.raises(StaffingRefused, match='^published_roster$'):
        evaluate_fixture(*fixture_opening(fixture, tmp_path / 'short'), frozen, log.append)


@pytest.mark.parametrize('left,right,valid', [
    (np.float64(.6), np.float64(.4), True),
    (10**400 + 1, 10**400, True),
    (True, .4, False),
    (np.float64('nan'), .4, False),
    (.6, np.float64('inf'), False),
])
def test_replicate_scalar_order(left, right, valid):
    panel, frozen = fixture_inputs([('A', 'x', .6), ('A', 'y', .4)])
    pairs = make_pairs(panel, replace(frozen, reference_scores={('A', 'x'): 0, ('A', 'y'): 1}))
    vectors = {('A', 'x'): (left,) * 80, ('A', 'y'): (right,) * 80}
    if valid:
        summary = score_staffing(pairs, vectors)
        assert summary.replicate_range == (1., 1.)
        assert summary.replicate_positive == 80
    else:
        with pytest.raises(StaffingRefused, match='^replicate_integrity$'):
            score_staffing(pairs, vectors)
