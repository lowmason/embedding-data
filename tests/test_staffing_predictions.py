from dataclasses import replace

import pytest

from embedding_data.staffing_evidence import FrozenIdentity, StaffingRefused
from embedding_data.staffing_panel import PointShare, StaffPanel, UnitIdentity
from embedding_data.staffing_predictions import FrozenInputs, MappingEntry, make_pairs

IND = 'acs_industry_category'
OCC = 'acs_occupation_category'


def fixture_inputs(rows, screened_out=()):
    retained = tuple(
        PointShare((i, o), (IND, i), (OCC, o), v, .01, 2, 150., 40, ('size_gate_pending',))
        for i, o, v in rows
    )
    keys = {key for point in retained for key in (point.industry, point.occupation)}
    keys.update(screened_out)
    units = {}
    for role, label in keys:
        system, scheme, vintage = (
            ('naics', 'naics2022', 2022) if role == IND else ('soc', 'soc2018', 2018)
        )
        units[role, label] = UnitIdentity(system, scheme, vintage, label, label, label)
    panel = StaffPanel(
        frozenset(k for k in keys if k[0] == IND), retained, units, {'zero_se': 1}
    )
    mapping = {k: MappingEntry(v, 'mapped', k[1], 'fixture crosswalk') for k, v in units.items()}
    scores = {(i, o): v for i, o, v in rows}
    frozen = FrozenInputs(
        FrozenIdentity(*('fixture',) * 7), mapping, frozenset(i for i, _, _ in rows),
        frozenset(o for _, o, _ in rows), scores, dict(scores),
    )
    return panel, frozen


def test_mapping_exclusions_preserve_published_roster():
    panel, frozen = fixture_inputs([
        ('A', 'z', .1), ('B', 'd', .1), ('A', 'y', .2), ('B', 'e', .2),
        ('A', 'x', .3), ('B', 'f', .3),
    ])
    mapping = dict(frozen.mapping)
    del mapping[OCC, 'd']
    mapping[OCC, 'e'] = MappingEntry(panel.units[OCC, 'e'], 'one_to_many')
    result = make_pairs(panel, replace(frozen, mapping=mapping,
                                       fit_occupations=frozen.fit_occupations - {'f'}))
    assert (result.published, result.screened, result.mapped, result.usable) == (2, 2, 1, 1)
    assert [(p.left.occupation[1], p.right.occupation[1]) for p in result.pairs] == [
        ('x', 'y'), ('x', 'z'), ('y', 'z'),
    ]
    assert all(p.candidate_order == p.reference_order == 1 for p in result.pairs)
    assert result.pairs[0].left is panel.retained[4]
    assert dict(result.exclusions) == {
        'zero_se': 1, 'mapping_unlisted': 1, 'mapping_one_to_many': 1, 'unsupported_score': 1,
    }


@pytest.mark.parametrize('role,label', [(OCC, 'x'), (IND, 'A')])
def test_collision_excludes_mapped_label_even_when_other_label_fails_screen(role, label):
    key = (role, 'other')
    panel, frozen = fixture_inputs([('A', 'x', .4), ('A', 'y', .2)], [key])
    mapping = dict(frozen.mapping)
    mapping[key] = replace(mapping[key], matched_id=label)
    result = make_pairs(panel, replace(frozen, mapping=mapping))
    assert result.exclusions['mapping_collision'] == (1 if role == OCC else 2)
    assert result.published == (1 if role == OCC else 2)
    assert result.screened == 1
    assert result.mapped == result.usable == 0
    assert result.pairs == ()


def test_prefix_only_parent_is_unresolved_until_equivalence_declared():
    panel, frozen = fixture_inputs([('3112', 'x', .2), ('3112', 'y', .1)])
    key = (IND, '3112')
    mapping = dict(frozen.mapping)
    mapping[key] = MappingEntry(panel.units[key], 'mapped', '311')
    scores = {('311', 'x'): 1., ('311', 'y'): 2.}
    frozen = replace(frozen, mapping=mapping, fit_industries=frozenset({'311'}),
                     candidate_scores=scores, reference_scores=scores)
    assert make_pairs(panel, frozen).exclusions['mapping_unresolved'] == 2
    mapping[key] = replace(mapping[key], equivalence_provenance='independent fixture equivalence')
    assert make_pairs(panel, replace(frozen, mapping=mapping)).pairs[0].candidate_order == -1


@pytest.mark.parametrize('change', [
    {'system': 'naics'}, {'source_scheme': 'soc2010'}, {'native_vintage': 2010},
])
def test_declared_identity_conflict_refuses(change):
    key = (OCC, 'screened-out')
    panel, frozen = fixture_inputs([('A', 'x', .1)], [key])
    entry = replace(frozen.mapping[key], expected=replace(panel.units[key], **change))
    with pytest.raises(StaffingRefused) as error:
        make_pairs(panel, replace(frozen, mapping=dict(frozen.mapping) | {key: entry}))
    assert error.value.reason == 'mapping_identity'


@pytest.mark.parametrize('arm', ['candidate_scores', 'reference_scores'])
@pytest.mark.parametrize('bad', [None, float('nan'), float('inf'), -float('inf')])
@pytest.mark.parametrize('tied', [False, True])
def test_declared_support_requires_two_finite_scores(arm, bad, tied):
    rows = [('A', 'x', .2)]
    if tied:
        rows.append(('A', 'y', .2))
    panel, frozen = fixture_inputs(rows)
    scores = dict(getattr(frozen, arm))
    if bad is None:
        del scores['A', 'x']
    else:
        scores['A', 'x'] = bad
    with pytest.raises(StaffingRefused) as error:
        make_pairs(panel, replace(frozen, **{arm: scores}))
    assert error.value.reason == 'score_integrity'


def test_share_tie_excludes_both_arms_and_score_tie_is_kept():
    panel, frozen = fixture_inputs([('A', 'x', .2), ('A', 'y', .2), ('A', 'z', .1)])
    result = make_pairs(panel, replace(
        frozen, candidate_scores={('A', 'x'): 0., ('A', 'y'): -1., ('A', 'z'): 0.},
        reference_scores={('A', 'x'): 1., ('A', 'y'): 0., ('A', 'z'): 0.},
    ))
    assert result.exclusions['share_tied_pairs'] == 1
    assert [(p.candidate_order, p.reference_order) for p in result.pairs] == [(0, 1), (-1, 0)]


def test_finite_scalar_scores_preserve_exact_order():
    import numpy as np

    panel, frozen = fixture_inputs([('A', 'x', .2), ('A', 'y', .1)])
    large = 10**400
    result = make_pairs(panel, replace(
        frozen, candidate_scores={('A', 'x'): np.float64(.1), ('A', 'y'): np.float64(.2)},
        reference_scores={('A', 'x'): large + 1, ('A', 'y'): large},
    ))
    pair, = result.pairs
    assert (pair.candidate_order, pair.reference_order) == (-1, 1)
    assert type(pair.candidate_order) is type(pair.reference_order) is int
