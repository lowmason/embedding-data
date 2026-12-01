from dataclasses import replace
from math import inf, nextafter
from random import Random

import pytest

from embedding_data.acs_target_contract import REPLICATES, STAT_KEY_COLUMNS
from embedding_data.acs_workplace_area_mix import (
    ArmScores,
    CategoryIdentity,
    CategoryKey,
    CategoryMapping,
    Cell,
    CellKey,
    FrozenInputs,
    MappingPath,
    Panel,
    PanelFrame,
    PlaceMapping,
    PumaKey,
    ReplicateRow,
    ScoreKey,
    preflight,
    score,
)

INDUSTRY = Panel.INDUSTRY
OCCUPATION = Panel.OCCUPATION
FIRST = PumaKey('01', '00100')
SECOND = PumaKey('02', '00100')
THIRD = PumaKey('04', '00100')
HIERARCHY = 'fixture-hierarchy'
FLAGS = ('size_gate_pending', 'synthetic_provenance')


def _cell(place, code, value, *, panel=INDUSTRY, se=0.015625, **changes):
    category = CategoryKey(panel.category_type, f'feature:{panel.category_type}:{code}')
    identity = CategoryIdentity(panel.value, code, f'token-{code}')
    return replace(Cell(
        key=CellKey.for_panel(panel, place, category),
        value=value,
        se=se,
        se_method='replicate',
        n_unweighted=1,
        denominator=1234.5,
        point_status='defined',
        flags=FLAGS,
        category_identity=identity,
    ), **changes)


def _replicates(cells):
    return [
        ReplicateRow(cell.key, number, cell.value + 0.015625, True)
        for number in REPLICATES
        for cell in cells
    ]


def _frame(places, cells, *, panel=INDUSTRY, rows=None, same_key_filter=True):
    replicates = _replicates(cells) if rows is None else rows

    def replicates_for(keys):
        return (row for row in replicates if not same_key_filter or row.key in keys)

    return PanelFrame(panel, tuple(places), tuple(cells), replicates_for)


def _frozen(cells, *, panel=INDUSTRY, precision=8):
    places = {cell.key.place: PlaceMapping(cell.key.place) for cell in cells}
    categories = {
        cell.key.category: CategoryMapping(
            cell.category_identity, cell.key.category, MappingPath.DIRECT,
        )
        for cell in cells
    }
    scores = {ScoreKey(cell.key.place, cell.key.category): cell.value for cell in cells}
    return FrozenInputs(
        panel,
        places,
        categories,
        ArmScores(
            scores, precision, HIERARCHY, frozenset(categories),
            hierarchy_support=frozenset(categories),
        ),
        ArmScores(scores, precision, HIERARCHY, hierarchy_support=frozenset(categories)),
    )


@pytest.mark.parametrize(
    'panel,product_id,category_type,vintage',
    [
        (
            INDUSTRY, '62dc8d653f76d49ea49c50f0051bc03e1a7f20cba41f3f4a81e0fb19b47d8b48',
            'acs_industry_category', 'acs-naics2022-puma2020',
        ),
        (
            OCCUPATION, 'ae8af6931ba0fa3c4bc985b7ffc22a0c21f20788d9156729dd1a78f13f97e7f9',
            'acs_occupation_category', 'acs-soc2018-puma2020',
        ),
    ],
)
def test_panel_has_exact_wire_statistic_identity(panel, product_id, category_type, vintage):
    cell = _cell(FIRST, 'a', 0.5, panel=panel)
    assert cell.key.product_id == panel.product.product_id == product_id
    assert dict(zip(STAT_KEY_COLUMNS, cell.key.wire_key, strict=True)) == {
        'source': 'acs',
        'family': 'area_mix',
        'view': 'observed',
        'unit_a_type': 'work_migration_puma',
        'unit_a': 'geography:2020:work_migration_puma:0100100',
        'unit_b_type': category_type,
        'unit_b': f'feature:{category_type}:a',
        'measure': 'forward_share',
        'sample_set': 'annual-core-2023-2024',
        'universe': 'civilian_employed:strict',
        'vintage': vintage,
    }
    second = _cell(FIRST, 'b', 0.25, panel=panel)
    cells = [cell, second]
    result = preflight(_frame([FIRST], cells, panel=panel), _frozen(cells, panel=panel))
    assert result.panel is panel
    assert result.resolved_pumas == {FIRST}


@pytest.mark.parametrize(
    'changes',
    [
        {'source': 'other'},
        {'family': 'staffing_pattern'},
        {'view': 'canonical'},
        {'universe': 'civilian_employed:sensitivity'},
        {'sample_set': 'annual-2024'},
        {'vintage': 'acs-soc2018-puma2020'},
        {'measure': 'annual_average_total'},
        {'product_id': 'another-product'},
        {'category': CategoryKey('other_type', 'same-text')},
    ],
)
def test_off_scope_cells_halt_panel(changes):
    cell = _cell(FIRST, 'a', 0.5)
    wrong = replace(cell, key=replace(cell.key, **changes))
    with pytest.raises(ValueError, match='panel statistic'):
        preflight(_frame([FIRST], [wrong]), _frozen([cell]))


def test_screen_uses_stored_precision_and_keeps_full_denominator():
    exact = _cell(FIRST, 'exact', 0.5, se=0.15)
    other = _cell(FIRST, 'other', 0.125, denominator=345.25)
    above = _cell(FIRST, 'above', 0.5, se=nextafter(0.15, inf))
    screened_out = [
        above,
        _cell(FIRST, 'no-count', 0.25, n_unweighted=0),
        _cell(FIRST, 'no-point', 0.25, point_status='nonpositive_denominator'),
        _cell(FIRST, 'zero-point', 0.0),
        _cell(FIRST, 'negative-point', -0.25),
        _cell(FIRST, 'no-replicate-method', 0.25, se_method='none'),
        _cell(FIRST, 'undefined-se', 0.25, se_status='undefined_replicates'),
        _cell(FIRST, 'zero-se', 0.25, se=0.0),
        _cell(SECOND, 'absent-se', 0.25, se=None),
    ]
    only = _cell(THIRD, 'only', 0.25)
    # This frozen category is entirely absent from the published target cells.
    omitted = _cell(THIRD, 'omitted', 0.125)
    frame = _frame([THIRD, SECOND, FIRST], [*screened_out, only, other, exact])
    result = preflight(frame, _frozen([*frame.cells, omitted]))
    assert result.screened_cells == (exact, other, only)
    assert tuple(cell.denominator for cell in result.screened_cells) == (1234.5, 345.25, 1234.5)
    assert all(cell.flags == FLAGS for cell in result.screened_cells)
    assert result.coverage.published_pumas == 3
    assert result.coverage.screened_pumas == 1
    assert result.coverage.screened_cells == 3
    assert result.coverage.mapped_alternatives == 3
    assert result.coverage.common_pairs == 1
    assert result.mapped_pumas == result.resolved_pumas == {FIRST}


@pytest.mark.parametrize(
    'changes',
    [
        {'state_fips': '02'},
        {'area_code': '00200'},
        {'definition_type': 'residence'},
        {'vintage': 2010},
        {'role': 'migration'},
    ],
)
def test_near_native_place_matches_lose_both_arms(changes):
    cells = [_cell(FIRST, 'a', 0.5), _cell(FIRST, 'b', 0.25)]
    frozen = _frozen(cells)
    near = replace(FIRST, **changes)
    near_scores = {
        ScoreKey(near, key.category): value for key, value in frozen.candidate.scores.items()
    }
    frozen = replace(
        frozen,
        place_map={FIRST: PlaceMapping(near, 'frozen_native_mismatch')},
        candidate=replace(frozen.candidate, scores=near_scores),
        reference=replace(frozen.reference, scores=near_scores),
    )
    result = preflight(_frame([FIRST], cells), frozen)
    assert result.coverage.published_pumas == result.coverage.screened_pumas == 1
    assert result.coverage.mapped_alternatives == result.coverage.common_pairs == 0
    assert result.coverage.losses_by_state == {'01': {'place:frozen_native_mismatch': 2}}
    assert not result.mapped_pumas


def _with_leaf(cell, leaf, **identity_changes):
    identity = replace(
        cell.category_identity, canonical_leaf_candidates=(leaf,), **identity_changes,
    )
    return replace(cell, category_identity=identity)


def test_category_paths_and_finite_scores_define_common_pairs():
    leaf = 'naics:2022:national_industry:111110'
    valid_leaf = _with_leaf(_cell(FIRST, 'leaf', 0.125), leaf)
    special = _cell(FIRST, 'special', 0.5)
    special = replace(special, category_identity=replace(special.category_identity, special=True))
    aggregate = _cell(FIRST, 'aggregate', 0.25)
    aggregate = replace(
        aggregate, category_identity=replace(aggregate.category_identity, aggregate=True),
    )
    exact = [valid_leaf, special, aggregate]
    bad_leaf = 'naics:2022:national_industry:111120'
    candidate_only_mapping = _with_leaf(_cell(FIRST, 'candidate-list', 0.375), bad_leaf)
    missing_feature = _cell(FIRST, 'missing-feature', 0.375)
    missing_candidate_hierarchy = _cell(FIRST, 'missing-candidate-hierarchy', 0.375)
    missing_reference_hierarchy = _cell(FIRST, 'missing-reference-hierarchy', 0.375)
    reference_only = _cell(FIRST, 'reference-only', 0.375)
    candidate_only = _cell(FIRST, 'candidate-only', 0.375)
    nan = _cell(FIRST, 'nan', 0.375)
    infinity = _cell(FIRST, 'infinity', 0.375)
    unmapped = _cell(FIRST, 'unmapped', 0.375)
    frozen_fallback = _cell(FIRST, 'unmatched', 0.375)
    no_place = [_cell(SECOND, 'special', 0.5, category_identity=special.category_identity)]
    cells = [
        *exact, candidate_only_mapping, missing_feature, reference_only, candidate_only,
        nan, infinity, unmapped, frozen_fallback, missing_candidate_hierarchy,
        missing_reference_hierarchy, *no_place,
    ]
    frozen = _frozen(cells)
    maps = dict(frozen.category_map)
    place_map = {FIRST: PlaceMapping(FIRST)}
    candidate = dict(frozen.candidate.scores)
    reference = dict(frozen.reference.scores)
    features = set(frozen.candidate.candidate_features)
    candidate_hierarchy = set(frozen.candidate.hierarchy_support)
    reference_hierarchy = set(frozen.reference.hierarchy_support)
    for cell, leaf_id, evidence in [
        (valid_leaf, leaf, 'verified-fixture-evidence'), (candidate_only_mapping, bad_leaf, None),
    ]:
        key = cell.key.category
        destination = CategoryKey('naics_national_industry', leaf_id)
        maps[key] = CategoryMapping(
            cell.category_identity, destination, MappingPath.LEAF, evidence, 'leaf_unverified',
        )
        for scores in candidate, reference:
            scores[ScoreKey(FIRST, destination)] = scores.pop(ScoreKey(FIRST, key))
        features.remove(key)
        features.add(destination)
        candidate_hierarchy.add(destination)
        reference_hierarchy.add(destination)
    candidate_hierarchy.remove(missing_candidate_hierarchy.key.category)
    reference_hierarchy.remove(missing_reference_hierarchy.key.category)
    features.remove(missing_feature.key.category)
    del candidate[ScoreKey(FIRST, reference_only.key.category)]
    del reference[ScoreKey(FIRST, candidate_only.key.category)]
    candidate[ScoreKey(FIRST, nan.key.category)] = float('nan')
    reference[ScoreKey(FIRST, infinity.key.category)] = inf
    del maps[unmapped.key.category]
    maps[frozen_fallback.key.category] = CategoryMapping(
        frozen_fallback.category_identity, None, fallback_reason='frozen_unmatched',
    )
    frozen = replace(
        frozen,
        place_map=place_map,
        category_map=maps,
        candidate=replace(
            frozen.candidate, scores=candidate, candidate_features=features,
            hierarchy_support=candidate_hierarchy,
        ),
        reference=replace(
            frozen.reference, scores=reference, hierarchy_support=reference_hierarchy,
        ),
    )
    result = preflight(_frame([FIRST, SECOND], list(reversed(cells))), frozen)
    assert result.coverage.mapped_alternatives == 3
    assert result.coverage.common_pairs == result.coverage.resolved_pairs == 3
    assert result.mapped_pumas == result.resolved_pumas == {FIRST}
    assert [(pair.left.category, pair.right.category) for pair in result.resolved_pairs] == [
        (aggregate.key.category, valid_leaf.key.category),
        (aggregate.key.category, special.key.category),
        (valid_leaf.key.category, special.key.category),
    ]
    assert result.coverage.losses_by_state == {
        '01': {
            'category:leaf_unverified': 1,
            'category:missing_candidate_feature': 1,
            'category:missing_candidate_hierarchy': 1,
            'category:missing_reference_hierarchy': 1,
            'category:missing_mapping': 1,
            'category:frozen_unmatched': 1,
            'prediction:missing_candidate': 1,
            'prediction:missing_reference': 1,
            'prediction:nonfinite_candidate': 1,
            'prediction:nonfinite_reference': 1,
        },
        '02': {'place:missing_mapping': 1},
    }


@pytest.mark.parametrize(
    'identity_changes,destination',
    [
        ({'aggregate': True}, 'naics:2022:national_industry:111110'),
        ({'partial': True}, 'naics:2022:national_industry:111110'),
        ({'special': True}, 'naics:2022:national_industry:111110'),
        ({'ambiguous': True}, 'naics:2022:national_industry:111110'),
        ({'canonical_leaf_candidates': ()}, 'naics:2022:national_industry:111110'),
        (
            {'canonical_leaf_candidates': (
                'naics:2022:national_industry:111110', 'naics:2022:national_industry:111120',
            )},
            'naics:2022:national_industry:111110',
        ),
        ({}, 'naics:2017:national_industry:111110'),
        ({}, 'naics:2022:industry_group:1111'),
        ({}, 'soc:2018:detailed:11-1011'),
    ],
)
def test_leaf_fallback_rejects_unverified_exact_equivalence(identity_changes, destination):
    cell = _with_leaf(_cell(FIRST, 'a', 0.5), destination)
    cell = replace(cell, category_identity=replace(cell.category_identity, **identity_changes))
    leaf = CategoryKey('naics_national_industry', destination)
    scores = {ScoreKey(FIRST, leaf): 1.0}
    frozen = FrozenInputs(
        INDUSTRY,
        {FIRST: PlaceMapping(FIRST)},
        {cell.key.category: CategoryMapping(
            cell.category_identity, leaf, MappingPath.LEAF, 'synthetic-evidence', 'unsupported',
        )},
        ArmScores(scores, 8, HIERARCHY, {leaf}, hierarchy_support={leaf}),
        ArmScores(scores, 8, HIERARCHY, hierarchy_support={leaf}),
    )
    result = preflight(_frame([FIRST], [cell]), frozen)
    assert result.coverage.mapped_alternatives == 0
    assert result.coverage.losses_by_state == {'01': {'category:unsupported': 1}}


@pytest.mark.parametrize('field', ['source_scheme', 'paired_census_code', 'source_token'])
def test_contradictory_category_registry_identity_halts_panel(field):
    cells = [_cell(FIRST, 'a', 0.5), _cell(FIRST, 'b', 0.25)]
    frozen = _frozen(cells)
    wrong = replace(
        cells[0], category_identity=replace(cells[0].category_identity, **{field: 'other'}),
    )
    with pytest.raises(ValueError, match='registry identity'):
        preflight(_frame([FIRST], [wrong, cells[1]]), frozen)


@pytest.mark.parametrize('common_support', [True, False])
def test_leaf_collision_cannot_be_cured_by_prediction_noncoverage(common_support):
    leaf_id = 'naics:2022:national_industry:111110'
    leaf = CategoryKey('naics_national_industry', leaf_id)
    a = _with_leaf(_cell(FIRST, 'a', 0.5), leaf_id)
    b = _with_leaf(_cell(SECOND, 'b', 0.5), leaf_id)
    cells = [a, b, _cell(FIRST, 'c', 0.25), _cell(SECOND, 'c', 0.25)]
    frozen = _frozen(cells)
    category_map = dict(frozen.category_map)
    candidate = dict(frozen.candidate.scores)
    reference = dict(frozen.reference.scores)
    for cell in (a, b):
        category_map[cell.key.category] = CategoryMapping(
            cell.category_identity, leaf, MappingPath.LEAF, 'synthetic-evidence',
        )
        score_key = ScoreKey(cell.key.place, leaf)
        candidate[score_key] = 1.0
        if cell is a or common_support:
            reference[score_key] = 1.0
    frozen = replace(
        frozen,
        category_map=category_map,
        candidate=replace(
            frozen.candidate, scores=candidate,
            candidate_features=frozen.candidate.candidate_features | {leaf},
            hierarchy_support=frozen.candidate.hierarchy_support | {leaf},
        ),
        reference=replace(
            frozen.reference, scores=reference,
            hierarchy_support=frozen.reference.hierarchy_support | {leaf},
        ),
    )
    result = preflight(_frame([FIRST, SECOND], cells), frozen)
    assert result.coverage.mapped_alternatives == 2
    assert result.coverage.losses_by_state == {
        '01': {'category:non_equivalent_collision': 1},
        '02': {'category:non_equivalent_collision': 1},
    }
    assert not result.mapped_pumas


@pytest.mark.parametrize(
    'competitor_state,has_collision',
    [
        ('absent', True),
        ('screened_out', True),
        ('unverified', False),
        ('ambiguous', False),
        ('wrong_observed_type', False),
    ],
)
def test_frozen_leaf_collision_is_independent_of_screening(competitor_state, has_collision):
    leaf_id = 'naics:2022:national_industry:111110'
    leaf = CategoryKey('naics_national_industry', leaf_id)
    a = _with_leaf(_cell(FIRST, 'a', 0.5), leaf_id)
    b = _with_leaf(_cell(SECOND, 'b', 0.5, n_unweighted=0), leaf_id)
    c = _cell(FIRST, 'c', 0.25)
    base = _frozen([a, c])
    competitor = b.key.category
    if competitor_state == 'wrong_observed_type':
        competitor = CategoryKey(OCCUPATION.category_type, 'feature:acs_occupation_category:b')
    b_identity = replace(b.category_identity, ambiguous=competitor_state == 'ambiguous')
    category_map = {
        **base.category_map,
        a.key.category: CategoryMapping(
            a.category_identity, leaf, MappingPath.LEAF, 'synthetic-evidence',
        ),
        competitor: CategoryMapping(
            b_identity, leaf, MappingPath.LEAF,
            None if competitor_state == 'unverified' else 'synthetic-evidence',
        ),
    }
    scores = {ScoreKey(FIRST, leaf): 1.0, ScoreKey(FIRST, c.key.category): 0.0}
    supported = {leaf, c.key.category}
    frozen = replace(
        base,
        category_map=category_map,
        candidate=ArmScores(scores, 8, HIERARCHY, supported, hierarchy_support=supported),
        reference=ArmScores(scores, 8, HIERARCHY, hierarchy_support=supported),
    )
    cells = [a, c, b] if competitor_state == 'screened_out' else [a, c]
    result = preflight(_frame([FIRST, SECOND], cells), frozen)
    assert result.coverage.published_pumas == 2
    assert result.coverage.screened_cells == 2
    if has_collision:
        assert result.coverage.mapped_alternatives == 1
        assert result.coverage.losses_by_state == {'01': {'category:non_equivalent_collision': 1}}
        assert not result.mapped_pumas
    else:
        assert result.coverage.mapped_alternatives == 2
        assert result.coverage.losses_by_state == {}
        assert result.mapped_pumas == {FIRST}


def test_pair_order_and_macro_score():
    a, b, c = (_cell(FIRST, name, value) for name, value in zip('abc', (0.5, 0.25, 0.125)))
    d, e = _cell(SECOND, 'd', 0.375), _cell(SECOND, 'e', 0.25)
    cells = [a, b, c, d, e]
    rows = [
        replace(row, value={7: 0.265625, 63: 0.140625}[row.number])
        if row.key == d.key and row.number in {7, 63} else row
        for row in _replicates(cells)
    ]
    rng = Random(1024)
    rng.shuffle(rows)
    rng.shuffle(cells)
    frozen = _frozen(cells, precision=2)
    candidate = dict(frozen.candidate.scores)
    candidate[ScoreKey(SECOND, d.key.category)] = 0.249
    reference = {
        key: -value if key.place == FIRST else value
        for key, value in frozen.reference.scores.items()
    }
    frozen = replace(
        frozen,
        candidate=replace(frozen.candidate, scores=candidate),
        reference=replace(frozen.reference, scores=reference),
    )
    checked = preflight(_frame([SECOND, FIRST], cells, rows=rows), frozen)
    assert [(pair.left, pair.right) for pair in checked.resolved_pairs] == [
        (a.key, b.key), (a.key, c.key), (b.key, c.key), (d.key, e.key),
    ]
    assert checked.resolved_pairs[-1].point_direction == 1
    assert checked.resolved_pairs[-1].replicate_directions[6] == 0
    assert checked.resolved_pairs[-1].replicate_directions[62] == -1
    result = score(checked, frozen)
    assert result.candidate == 0.75
    assert result.reference == 0.5
    assert result.contrast == 0.25
    assert len(result.replicate_contrasts) == 80
    assert (result.replicate_min, result.replicate_max) == (0.25, 0.75)
    assert result.replicate_positive == 80
    assert result.pair_count_histogram == {1: 1, 3: 1}
    assert result.replicate_contrasts == tuple(
        {7: 0.5, 63: 0.75}.get(number, 0.25) for number in REPLICATES
    )
    assert result.directional_advantage


@pytest.mark.parametrize(
    'difference,replicate_shift,counts',
    [
        (0.0, 0.0, (1, 0, 0)),
        (1.96 * 0.0625, 0.03125, (0, 1, 0)),
        (0.0625, 0.03125, (0, 1, 0)),
        (0.125, 0.0, (0, 0, 1)),
    ],
    ids=['exact-tie', 'at-threshold', 'below-threshold', 'zero-difference-se'],
)
def test_pair_resolution_boundary(difference, replicate_shift, counts):
    base = 2.0 ** -20
    a = _cell(FIRST, 'a', base + difference, se=0.06 * (base + difference))
    b = _cell(FIRST, 'b', base, se=0.06 * base)
    rows = [
        replace(row, value=row.value - replicate_shift) if row.key == a.key else row
        for row in _replicates([a, b])
    ]
    result = preflight(_frame([FIRST], [a, b], rows=rows), _frozen([a, b]))
    assert result.coverage.common_pairs == 1
    assert result.mapped_pumas == {FIRST}
    assert (
        result.coverage.observed_ties,
        result.coverage.unresolved_pairs,
        result.coverage.resolved_pairs,
    ) == counts
    assert result.resolved_pumas == ({FIRST} if counts[-1] else set())


@pytest.mark.parametrize(
    'malformation',
    [
        'missing', 'duplicate', 'undefined', 'nonfinite',
        'wrong_measure', 'wrong_product', 'bad_number',
    ],
)
@pytest.mark.parametrize('point_difference', [0.0, 0.25])
def test_required_replicates_are_verified_even_for_no_observed_direction(
    malformation, point_difference,
):
    a, b = _cell(FIRST, 'a', 0.25 + point_difference), _cell(FIRST, 'b', 0.25)
    cells = [a, b]
    rows = _replicates(cells)
    first, *rest = rows
    wrong_measure = replace(first, key=replace(first.key, measure='annual_average_total'))
    wrong_product = replace(first, key=replace(first.key, product_id='other-product'))
    rows = {
        'missing': rest,
        'duplicate': [*rows, first],
        'undefined': [replace(first, defined=False), *rest],
        'nonfinite': [replace(first, value=inf), *rest],
        'wrong_measure': [wrong_measure, *rest],
        'wrong_product': [wrong_product, *rest],
        'bad_number': [replace(first, number=81), *rest],
    }[malformation]
    frame = _frame([FIRST], cells, rows=rows, same_key_filter=False)
    with pytest.raises(ValueError, match='replicate'):
        preflight(frame, _frozen(cells))


def test_unneeded_replicates_do_not_create_an_alternative_or_a_pair():
    a, b = _cell(FIRST, 'a', 0.5), _cell(FIRST, 'b', 0.25)
    missing = _cell(FIRST, 'absent-from-target', 0.25)
    cells = [a, b]
    row = ReplicateRow(missing.key, 1, None, False)
    rows = [*_replicates(cells), row, row]
    frame = _frame([FIRST], cells, rows=rows, same_key_filter=False)
    checked = preflight(frame, _frozen([*cells, missing]))
    assert checked.coverage.mapped_alternatives == 2
    assert checked.coverage.resolved_pairs == 1


@pytest.mark.parametrize('zero_on_point', [True, False])
def test_zero_contrast_prevents_directional_advantage(zero_on_point):
    a, b = _cell(FIRST, 'a', 0.5), _cell(FIRST, 'b', 0.375)
    cells = [a, b]
    rows = [
        replace(row, value=b.value + 0.015625)
        if row.key == a.key and row.number == 7 else row
        for row in _replicates(cells)
    ]
    frozen = _frozen(cells)
    if not zero_on_point:
        reference = {key: -value for key, value in frozen.reference.scores.items()}
        frozen = replace(frozen, reference=replace(frozen.reference, scores=reference))
    result = score(preflight(_frame([FIRST], cells, rows=rows), frozen), frozen)
    assert result.contrast == (0.0 if zero_on_point else 1.0)
    assert result.replicate_contrasts[6] == 0.0
    assert result.replicate_positive == (0 if zero_on_point else 79)
    assert not result.directional_advantage


def test_pair_credits_cancel_exactly_before_conversion_to_floats():
    cells = [
        _cell(place, name, value)
        for place, places_cells in [
            (FIRST, {'a': 0.5, 'b': 0.25, 'c': 0.125}),
            (SECOND, {'a': 0.5, 'b': 0.25, 'c': 0.125}),
            (THIRD, {'a': 0.5, 'b': 0.25}),
        ]
        for name, value in places_cells.items()
    ]
    frozen = _frozen(cells)
    a, b, c = (cell.key.category for cell in cells[:3])
    candidate = {
        ScoreKey(place, category): value
        for place, values in [(FIRST, (3, 2, 1)), (SECOND, (3, 2, 3)), (THIRD, (1, 1))]
        for category, value in zip((a, b, c), values)
    }
    reference = {
        ScoreKey(place, category): value
        for place, values in [(FIRST, (3, 1, 2)), (SECOND, (2, 1, 3)), (THIRD, (2, 1))]
        for category, value in zip((a, b, c), values)
    }
    frozen = replace(
        frozen,
        candidate=replace(frozen.candidate, scores=candidate),
        reference=replace(frozen.reference, scores=reference),
    )
    result = score(preflight(_frame([FIRST, SECOND, THIRD], cells), frozen), frozen)
    assert result.candidate == result.reference == 2 / 3
    assert result.contrast == 0.0
    assert (result.replicate_min, result.replicate_max, result.replicate_positive) == (0.0, 0.0, 0)
    assert not result.directional_advantage


def test_frozen_inputs_snapshot_their_mutable_mappings_and_feature_set():
    a, b = _cell(FIRST, 'a', 0.5), _cell(FIRST, 'b', 0.25)
    cells = [a, b]
    fixture = _frozen(cells)
    places = dict(fixture.place_map)
    categories = dict(fixture.category_map)
    scores = dict(fixture.candidate.scores)
    features = set(fixture.candidate.candidate_features)
    hierarchy_support = set(fixture.candidate.hierarchy_support)
    frozen = FrozenInputs(
        INDUSTRY, places, categories,
        ArmScores(scores, 8, HIERARCHY, features, hierarchy_support=hierarchy_support),
        fixture.reference,
    )
    for collection in (places, categories, scores, features, hierarchy_support):
        collection.clear()
    checked = preflight(_frame([FIRST], cells), frozen)
    assert checked.resolved_pumas == {FIRST}
    assert score(checked, frozen).candidate == 1.0


def test_frame_cannot_use_the_sibling_frozen_panel():
    with pytest.raises(ValueError, match='panel'):
        preflight(_frame([FIRST], []), _frozen([], panel=OCCUPATION))


def test_duplicate_statistic_key_halts_panel():
    cell = _cell(FIRST, 'a', 0.5)
    with pytest.raises(ValueError, match='duplicate.*statistic'):
        preflight(_frame([FIRST], [cell, cell]), _frozen([cell]))


@pytest.mark.parametrize('reference_hierarchy', ['', 'another-fixture-hierarchy'])
def test_frozen_arms_require_the_same_nonblank_hierarchy(reference_hierarchy):
    frozen = _frozen([])
    candidate = replace(frozen.candidate, hierarchy=HIERARCHY if reference_hierarchy else '')
    reference = replace(frozen.reference, hierarchy=reference_hierarchy)
    with pytest.raises(ValueError, match='hierarchy'):
        replace(frozen, candidate=candidate, reference=reference)


@pytest.mark.parametrize(
    'places', [(FIRST, FIRST), (replace(FIRST, role='migration'),), (PumaKey('1', '00100'),)],
)
def test_published_frame_requires_unique_native_workplace_keys(places):
    with pytest.raises(ValueError, match='published native workplace PUMA'):
        preflight(_frame(places, []), _frozen([]))


def test_occupation_accepts_exact_detailed_soc_leaf():
    leaf_id = 'soc:2018:detailed:11-1011'
    leaf = CategoryKey('soc_detailed', leaf_id)
    a = _with_leaf(_cell(FIRST, 'a', 0.5, panel=OCCUPATION), leaf_id)
    b = _cell(FIRST, 'b', 0.25, panel=OCCUPATION)
    cells = [a, b]
    frozen = _frozen(cells, panel=OCCUPATION)
    category_map = {
        **frozen.category_map,
        a.key.category: CategoryMapping(
            a.category_identity, leaf, MappingPath.LEAF, 'verified-fixture-evidence',
        ),
    }
    scores = {
        ScoreKey(FIRST, leaf): 1.0,
        ScoreKey(FIRST, b.key.category): 0.0,
    }
    support = {leaf, b.key.category}
    frozen = replace(
        frozen,
        category_map=category_map,
        candidate=ArmScores(scores, 8, HIERARCHY, support, hierarchy_support=support),
        reference=ArmScores(scores, 8, HIERARCHY, hierarchy_support=support),
    )
    checked = preflight(_frame([FIRST], cells, panel=OCCUPATION), frozen)
    assert checked.mapped_pumas == checked.resolved_pumas == {FIRST}
    assert score(checked, frozen).candidate == 1.0


@pytest.mark.parametrize('change', ['predictions', 'support'])
def test_score_refuses_a_different_frozen_comparison(change):
    cells = [_cell(FIRST, 'a', 0.5), _cell(FIRST, 'b', 0.25)]
    frozen = _frozen(cells)
    checked = preflight(_frame([FIRST], cells), frozen)
    if change == 'predictions':
        scores = {key: -value for key, value in frozen.candidate.scores.items()}
        candidate = replace(frozen.candidate, scores=scores)
    else:
        candidate = replace(frozen.candidate, candidate_features=frozenset())
    replacement = replace(frozen, candidate=candidate)
    with pytest.raises(ValueError, match='frozen comparison'):
        score(checked, replacement)
    assert score(checked, frozen).candidate == 1.0
