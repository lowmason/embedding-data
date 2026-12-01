'''Fixture-only checks for the private workplace area-mix opening.'''

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, replace
from threading import Event
from unittest.mock import Mock, patch

import pytest

from embedding_data import acs_workplace_area_mix_opening as opening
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
)
from embedding_data.acs_workplace_area_mix_opening import (
    CONSUMER_SPEC,
    INVENTORY_SHA256,
    MEMBER_NAMES,
    RUN,
    Admission,
    LoadedPanel,
    MemberIdentity,
    OpeningRefused,
    OpeningStore,
    Separation,
    comparison_fingerprint,
    open_panel,
    publish_aggregates,
    shared_coverage,
)

INDUSTRY = Panel.INDUSTRY
OCCUPATION = Panel.OCCUPATION
PUBLISHED = tuple(PumaKey('01', f'{index:05}') for index in range(1, 1005))
MEMBERS = tuple(
    MemberIdentity(name, number, f'{number:064x}')
    for number, name in enumerate(sorted(MEMBER_NAMES), start=1)
)


def categories_for(panel):
    return tuple(
        CategoryKey(panel.category_type, f'feature:{panel.category_type}:{code}')
        for code in ('0010', '0020')
    )


def comparison(panel=INDUSTRY, places=PUBLISHED):
    categories = categories_for(panel)
    identities = {
        category: CategoryIdentity(panel.category_type, category.unit_id, category.unit_id)
        for category in categories
    }
    candidate = {
        ScoreKey(place, category): 1 - index
        for place in places
        for index, category in enumerate(categories)
    }
    reference = {key: 1 - value for key, value in candidate.items()}
    return FrozenInputs(
        panel,
        {place: PlaceMapping(place) for place in places},
        {category: CategoryMapping(identity, category, MappingPath.DIRECT)
         for category, identity in identities.items()},
        ArmScores(
            candidate, 4, 'same-hierarchy', frozenset(categories), 'c' * 64,
            hierarchy_support=frozenset(categories),
        ),
        ArmScores(
            reference, 4, 'same-hierarchy', manifest_sha256='d' * 64,
            hierarchy_support=frozenset(categories),
        ),
    )


def frame(panel, mapped=(), resolved=(), *, published=PUBLISHED, on_replicates=None):
    categories = categories_for(panel)
    resolved_places = frozenset(resolved)
    cells = []
    for place in mapped:
        values = (0.5, 0.25) if place in resolved_places else (0.375, 0.375)
        for category, value in zip(categories, values, strict=True):
            cells.append(Cell(
                CellKey.for_panel(panel, place, category),
                value, 0.015625, 'replicate', 10, 200, 'defined', ('size_gate_pending',),
                CategoryIdentity(panel.category_type, category.unit_id, category.unit_id),
            ))
    values_by_key = {cell.key: cell.value for cell in cells}

    def rows(keys):
        if on_replicates is not None:
            on_replicates()
        return (
            ReplicateRow(key, number, values_by_key[key] + 0.0078125, True)
            for key in keys
            for number in range(1, 81)
        )

    return PanelFrame(panel, tuple(published), tuple(cells), rows)


def admission_for(frozen):
    return Admission(
        panel=frozen.panel,
        product=frozen.panel.product.product_id,
        protocol_commit='a' * 40,
        protocol_entry=f'fixture-approval-{frozen.panel}',
        consumer_spec=CONSUMER_SPEC,
        admitting_commit='b' * 40,
        run=RUN,
        inventory_sha256=INVENTORY_SHA256,
        member_allowlist=MEMBER_NAMES,
        comparison_sha256=comparison_fingerprint(frozen),
    )


def private_store(tmp_path, *admissions, replay=None, separation=None):
    approvals = {admission.panel: admission for admission in admissions}
    return OpeningStore(
        tmp_path / 'operator',
        resolve_approval=approvals.get,
        authorize_replay=replay,
        resolve_separation=separation,
    )


def fixture_loader(panel_frame, *, verify=None, members=MEMBERS):
    return Mock(return_value=LoadedPanel(
        panel_frame, members, verify if verify is not None else Mock()
    ))


def separation_for(first, sibling, *, isolated=True):
    return Separation(
        run=first.run,
        first_panel=first.panel,
        first_comparison_sha256=first.comparison_sha256,
        sibling_comparison_sha256=sibling.comparison_sha256,
        evidence='Reviewed fixture separation and frozen sibling decision',
        isolated=isolated,
    )


@pytest.mark.parametrize(
    'refusal',
    ('absent', 'sibling', 'wrong_commit', 'wrong_run', 'wrong_members',
     'wrong_comparison', 'wrong_protocol', 'wrong_inventory', 'wrong_product', 'wrong_role'),
)
def test_refusal_never_visits_loader(tmp_path, refusal):
    frozen = comparison()
    request = admission_for(frozen)
    trusted = (request,)
    match refusal:
        case 'absent':
            trusted = ()
        case 'sibling':
            trusted = (admission_for(comparison(OCCUPATION)),)
        case 'wrong_commit':
            request = replace(request, admitting_commit='e' * 40)
        case 'wrong_run':
            request = replace(request, run='another-run')
        case 'wrong_members':
            request = replace(request, member_allowlist=frozenset({'report.json'}))
        case 'wrong_comparison':
            request = replace(request, comparison_sha256='e' * 64)
        case 'wrong_protocol':
            request = replace(request, protocol_commit='e' * 40)
        case 'wrong_inventory':
            request = replace(request, inventory_sha256='e' * 64)
        case 'wrong_product':
            request = replace(request, product=OCCUPATION.product.product_id)
        case 'wrong_role':
            request = replace(request, role='training')
    loader = Mock()

    with pytest.raises(OpeningRefused):
        open_panel(request, frozen, private_store(tmp_path, *trusted), loader)

    assert loader.call_count == 0


def test_one_panel_opens_while_sibling_waits(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    loader = fixture_loader(frame(INDUSTRY))

    record = open_panel(request, frozen, store, loader)

    assert record.disposition == 'below_floor'
    assert store.read_record(INDUSTRY) == record
    assert store.read_record(OCCUPATION) is None
    assert record.attempts[0].software
    loader.assert_called_once_with(request)


@pytest.mark.parametrize('change_pins', [False, True])
def test_completed_opening_cannot_be_claimed_again(tmp_path, change_pins):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    completed = open_panel(request, frozen, store, fixture_loader(frame(INDUSTRY)))
    if change_pins:
        frozen = replace(frozen, candidate=replace(frozen.candidate, manifest_sha256='e' * 64))
        request = admission_for(frozen)
        store = private_store(tmp_path, request)
    loader = Mock()

    with pytest.raises(OpeningRefused):
        open_panel(request, frozen, store, loader)

    assert loader.call_count == 0
    assert store.read_record(INDUSTRY) == completed


@pytest.mark.parametrize('mapped,resolved', [(903, 902), (904, 903), (904, 904)])
def test_both_coverage_floors_precede_agreement(tmp_path, mapped, resolved):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    loader = fixture_loader(frame(INDUSTRY, PUBLISHED[:mapped], PUBLISHED[:resolved]))

    actual_score = opening.score

    def check_saved_coverage(preflight, frozen):
        assert store.read_record(INDUSTRY).resolved_pumas == preflight.resolved_pumas
        return actual_score(preflight, frozen)

    with patch.object(opening, 'score', wraps=check_saved_coverage) as scorer:
        record = open_panel(request, frozen, store, loader)

    assert scorer.call_count == int((mapped, resolved) == (904, 904))
    assert record.coverage.published_pumas == 1004
    assert record.coverage.mapped_pumas == mapped
    assert record.coverage.resolved_pumas == resolved
    saved = store.read_record(INDUSTRY)
    assert saved.mapped_pumas == frozenset(PUBLISHED[:mapped])
    assert saved.resolved_pumas == frozenset(PUBLISHED[:resolved])
    assert (saved.score is None) == (scorer.call_count == 0)


@pytest.mark.parametrize('field', ['candidate', 'reference', 'place_map', 'category_map'])
def test_admission_compares_actual_frozen_contents(tmp_path, field):
    frozen = comparison()
    request = admission_for(frozen)
    changes = {
        'candidate': replace(frozen.candidate, manifest_sha256='e' * 64),
        'reference': replace(frozen.reference, decimal_places=5),
        'place_map': {},
        'category_map': {},
    }
    changed = replace(frozen, **{field: changes[field]})
    loader = Mock()

    with pytest.raises(OpeningRefused):
        open_panel(request, changed, private_store(tmp_path, request), loader)

    assert loader.call_count == 0


def test_frozen_comparison_fingerprint_is_independent_of_map_insertion_order():
    frozen = comparison(places=PUBLISHED[:3])
    permuted = replace(
        frozen,
        place_map=dict(reversed(tuple(frozen.place_map.items()))),
        category_map=dict(reversed(tuple(frozen.category_map.items()))),
        candidate=replace(
            frozen.candidate, scores=dict(reversed(tuple(frozen.candidate.scores.items())))
        ),
    )

    assert comparison_fingerprint(frozen) == comparison_fingerprint(permuted)


@pytest.mark.parametrize('change', ['name', 'bytes', 'hash', 'duplicate'])
def test_member_identity_mismatch_cannot_reach_preflight(tmp_path, change):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    first, *rest = MEMBERS
    changed = {
        'name': (replace(first, name='unexpected.parquet'), *rest),
        'bytes': (replace(first, byte_count=-1), *rest),
        'hash': (replace(first, sha256='bad-hash'), *rest),
        'duplicate': MEMBERS + (first,),
    }[change]
    loader = fixture_loader(frame(INDUSTRY), members=changed)

    with patch.object(opening, 'preflight', wraps=opening.preflight) as preflight:
        with pytest.raises(opening.OpeningFailed):
            open_panel(request, frozen, store, loader)

    record = store.read_record(INDUSTRY)
    assert preflight.call_count == 0
    assert record.disposition == 'input_failed'
    assert record.coverage is None


def test_identity_is_rechecked_after_lazy_preflight_before_valid_coverage(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    events = []

    def verify():
        events.append('verify')
        assert store.read_record(INDUSTRY).coverage is None
        raise OSError('fixture member replaced during scan')

    loader = fixture_loader(
        frame(
            INDUSTRY, PUBLISHED[:2], PUBLISHED[:1],
            on_replicates=lambda: events.append('replicates'),
        ),
        verify=verify,
    )
    with patch.object(opening, 'score', wraps=opening.score) as scorer:
        with pytest.raises(opening.OpeningFailed):
            open_panel(request, frozen, store, loader)

    assert events == ['replicates', 'verify']
    assert scorer.call_count == 0
    assert store.read_record(INDUSTRY).coverage is None


def test_only_explicitly_authorized_replay_can_resume_unchanged_failure(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    failed_loader = Mock(side_effect=OSError('fixture read failed'))
    with pytest.raises(opening.OpeningFailed):
        open_panel(request, frozen, store, failed_loader)
    recorded_failure = store.read_record(INDUSTRY)
    recovering_loader = fixture_loader(frame(INDUSTRY))

    with pytest.raises(OpeningRefused):
        open_panel(request, frozen, store, recovering_loader, replay=True)
    assert recovering_loader.call_count == 0

    store = private_store(tmp_path, request, replay=lambda *_: 'fixture replay review')
    with pytest.raises(OpeningRefused):
        open_panel(request, frozen, store, recovering_loader)
    assert recovering_loader.call_count == 0

    recovered = open_panel(request, frozen, store, recovering_loader, replay=True)

    assert recovered.admission == recorded_failure.admission
    assert recovered.attempts[:1] == recorded_failure.attempts
    assert tuple(attempt.disposition for attempt in recovered.attempts) == (
        'input_failed', 'below_floor'
    )
    assert all(attempt.software for attempt in recovered.attempts)
    recovering_loader.assert_called_once_with(request)


def test_same_opening_cannot_replay_a_failure_with_changed_pins(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    with pytest.raises(opening.OpeningFailed):
        open_panel(request, frozen, store, Mock(side_effect=OSError('fixture read failed')))
    changed = replace(frozen, candidate=replace(frozen.candidate, manifest_sha256='e' * 64))
    changed_request = admission_for(changed)
    store = private_store(tmp_path, changed_request, replay=lambda *_: 'fixture replay review')
    loader = Mock()

    with pytest.raises(OpeningRefused):
        open_panel(changed_request, changed, store, loader, replay=True)

    assert loader.call_count == 0
    assert len(store.read_record(INDUSTRY).attempts) == 1


def test_a_software_failure_preserves_only_verified_preflight(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    loader = fixture_loader(frame(INDUSTRY, PUBLISHED[:904], PUBLISHED[:904]))

    with patch.object(opening, 'score', side_effect=RuntimeError('fixture scoring error')):
        with pytest.raises(opening.OpeningFailed):
            open_panel(request, frozen, store, loader)

    record = store.read_record(INDUSTRY)
    assert record.disposition == 'software_failed'
    assert record.verified_members == MEMBERS
    assert record.score is None
    assert record.mapped_pumas == record.resolved_pumas == frozenset(PUBLISHED[:904])
    assert record.attempts[0].software


def test_only_one_concurrent_claim_visits_the_loader(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    second_store = private_store(tmp_path, request, replay=lambda *_: 'reviewed replay')
    entered = Event()
    release = Event()
    loaded = LoadedPanel(frame(INDUSTRY), MEMBERS, Mock())

    def hold_open(_request):
        entered.set()
        assert release.wait(5), 'fixture did not release the first claim'
        return loaded

    second_loader = Mock()
    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(open_panel, request, frozen, store, hold_open)
        try:
            assert entered.wait(5)
            with pytest.raises(OpeningRefused):
                open_panel(request, frozen, second_store, second_loader, replay=True)
        finally:
            release.set()
        record = first.result(timeout=5)

    assert second_loader.call_count == 0
    assert len(record.attempts) == 1


def test_shared_coverage_uses_saved_exact_typed_sets_even_below_floor(tmp_path):
    p1, p2, p3 = PUBLISHED[:3]
    near_p1 = replace(p1, state_fips='02')
    published = (*PUBLISHED[:-1], near_p1)
    industry = comparison(INDUSTRY, published)
    occupation = comparison(OCCUPATION, published)
    first = admission_for(industry)
    sibling = admission_for(occupation)
    store = private_store(
        tmp_path, first, sibling, separation=lambda *_: separation_for(first, sibling)
    )
    industry_load = fixture_loader(frame(
        INDUSTRY, (p1, p2), (p1,), published=published
    ))
    occupation_load = fixture_loader(frame(
        OCCUPATION, (p2, p3, near_p1), (near_p1,), published=published
    ))
    open_panel(first, industry, store, industry_load)
    open_panel(sibling, occupation, store, occupation_load)
    industry_record = store.read_record(INDUSTRY)
    occupation_record = store.read_record(OCCUPATION)
    industry_load.reset_mock()
    occupation_load.reset_mock()

    counts = shared_coverage(industry_record, occupation_record)

    assert (counts.mapped_pumas, counts.resolved_pumas) == (1, 0)
    assert industry_load.call_count == occupation_load.call_count == 0
    assert shared_coverage(industry_record, industry_record) is None
    other_frame = replace(occupation_record, frame_sha256='e' * 64)
    assert shared_coverage(industry_record, other_frame) is None


def test_disclosure_waits_for_separation_and_exact_sibling_freeze(tmp_path):
    industry = comparison()
    occupation = comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(tmp_path, first)
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    with pytest.raises(OpeningRefused):
        publish_aggregates(store, INDUSTRY)

    store = private_store(
        tmp_path, first, sibling,
        separation=lambda *_: replace(
            separation_for(first, sibling), sibling_comparison_sha256='e' * 64
        ),
    )
    with pytest.raises(OpeningRefused):
        publish_aggregates(store, INDUSTRY)
    assert not store.read_record(INDUSTRY).disclosed


@pytest.mark.parametrize('separation', [None, 'compromised'])
def test_unisolated_later_panel_needs_new_independent_evidence(tmp_path, separation):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(tmp_path, first, sibling)
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    if separation is not None:
        store = private_store(
            tmp_path, first, sibling,
            separation=lambda *_: separation_for(first, sibling, isolated=False),
        )
    loader = Mock()

    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        open_panel(sibling, occupation, store, loader)

    assert loader.call_count == 0
    assert store.read_record(OCCUPATION) is None


def test_aggregate_disclosure_spends_opening_and_omits_restricted_details(tmp_path):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(
        tmp_path, first, sibling,
        replay=lambda *_: 'fixture replay review',
        separation=lambda *_: separation_for(first, sibling),
    )
    open_panel(
        first, industry, store,
        fixture_loader(frame(INDUSTRY, PUBLISHED[:904], PUBLISHED[:904])),
    )

    report = publish_aggregates(store, INDUSTRY)

    assert store.read_record(INDUSTRY).disclosed
    assert report.attribution == 'IPUMS USA'
    assert report.coverage.published_pumas == 1004
    assert report.coverage.mapped_pumas == report.coverage.resolved_pumas == 904
    assert report.agreement.contrast == 1
    assert report.agreement.replicate_range == (1, 1)
    assert report.agreement.positive_replicates == 80
    report_fields = asdict(report)
    assert set(report_fields) == {
        'panel', 'attribution', 'coverage', 'agreement', 'claim', 'disposition'
    }
    assert 'replicate_contrasts' not in report_fields['agreement']
    assert 'resolved_pairs' not in report_fields
    loader = Mock()
    with pytest.raises(OpeningRefused):
        open_panel(first, industry, store, loader, replay=True)
    with pytest.raises(OpeningRefused):
        publish_aggregates(store, INDUSTRY)
    assert loader.call_count == 0



def test_disclosure_can_use_separately_reviewed_freeze_before_sibling_admission(tmp_path):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(
        tmp_path, first, separation=lambda *_: separation_for(first, sibling)
    )
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))

    report = publish_aggregates(store, INDUSTRY)

    assert report.agreement is None
    assert store.read_record(INDUSTRY).disclosed

    changed_candidate = replace(occupation.candidate, manifest_sha256='e' * 64)
    changed = replace(occupation, candidate=changed_candidate)
    changed_sibling = admission_for(changed)
    store = private_store(
        tmp_path, first, changed_sibling,
        separation=lambda *_: separation_for(first, changed_sibling),
    )
    loader = Mock()
    with pytest.raises(OpeningRefused):
        open_panel(changed_sibling, changed, store, loader)
    assert loader.call_count == 0


def test_recorded_separation_failure_cannot_be_replaced_for_the_same_evidence(tmp_path):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(
        tmp_path, first, sibling,
        separation=lambda *_: separation_for(first, sibling, isolated=False),
    )
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    loader = Mock()
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        open_panel(sibling, occupation, store, loader)
    store = private_store(
        tmp_path, first, sibling, separation=lambda *_: separation_for(first, sibling)
    )
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        open_panel(sibling, occupation, store, loader)
    assert loader.call_count == 0


def test_private_directory_cannot_live_in_another_git_checkout(tmp_path):
    checkout = tmp_path / 'other-checkout'
    checkout.mkdir()
    (checkout / '.git').write_text('gitdir: ../synthetic-git-directory\n')
    operator_directory = checkout / 'operator'

    with pytest.raises(OpeningRefused, match='outside'):
        OpeningStore(operator_directory)

    assert not operator_directory.exists()


def test_release_checks_current_approval_even_after_both_panels_open(tmp_path):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(
        tmp_path, first, sibling,
        separation=lambda *_: separation_for(first, sibling),
    )
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    open_panel(sibling, occupation, store, fixture_loader(frame(OCCUPATION)))
    changed = replace(sibling, comparison_sha256='e' * 64)
    new_store = private_store(tmp_path, first, changed)

    with pytest.raises(OpeningRefused):
        publish_aggregates(new_store, INDUSTRY)

    assert not store.read_record(INDUSTRY).disclosed


def test_shared_counts_require_both_saved_approved_panel_identities(tmp_path):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    store = private_store(
        tmp_path, first, sibling, separation=lambda *_: separation_for(first, sibling)
    )
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    open_panel(sibling, occupation, store, fixture_loader(frame(OCCUPATION)))
    industry_record = store.read_record(INDUSTRY)
    occupation_record = store.read_record(OCCUPATION)
    forged_admission = replace(sibling, comparison_sha256='e' * 64)
    compatibility_failure = replace(occupation_record, admission=forged_admission)

    assert shared_coverage(industry_record, compatibility_failure) is None


def test_receipt_without_a_configured_trust_source_cannot_open(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    loader = Mock()

    with pytest.raises(OpeningRefused):
        open_panel(request, frozen, OpeningStore(tmp_path / 'operator'), loader)

    assert loader.call_count == 0


@pytest.mark.parametrize(('field', 'value'), [
    ('run', 'unexpected-run'),
    ('inventory_sha256', 'e' * 64),
    ('member_allowlist', frozenset({'report.json'})),
    ('product', OCCUPATION.product.product_id),
    ('role', 'training'),
    ('consumer_spec', 'another-consumer.md'),
])
def test_trusted_admission_must_match_the_frozen_judging_scope(tmp_path, field, value):
    frozen = comparison()
    request = replace(admission_for(frozen), **{field: value})
    loader = Mock()

    with pytest.raises(OpeningRefused):
        open_panel(request, frozen, private_store(tmp_path, request), loader)

    assert loader.call_count == 0


def test_verified_preflight_must_cover_entire_published_denominator(tmp_path):
    frozen = comparison()
    request = admission_for(frozen)
    store = private_store(tmp_path, request)
    loader = fixture_loader(frame(INDUSTRY, published=PUBLISHED[:-1]))

    with patch.object(opening, 'score', wraps=opening.score) as scorer:
        with pytest.raises(opening.OpeningFailed):
            open_panel(request, frozen, store, loader)

    assert scorer.call_count == 0
    assert store.read_record(INDUSTRY).coverage is None


def test_public_fallback_summary_groups_private_mapping_reasons(tmp_path):
    private_reason = 'fixture work area and individual category key'
    frozen = comparison()
    mappings = dict(frozen.place_map)
    mappings[PUBLISHED[0]] = PlaceMapping(None, private_reason)
    frozen = replace(frozen, place_map=mappings)
    first = admission_for(frozen)
    sibling = admission_for(comparison(OCCUPATION))
    store = private_store(
        tmp_path, first, separation=lambda *_: separation_for(first, sibling)
    )
    loaded = fixture_loader(frame(INDUSTRY, PUBLISHED[:1], PUBLISHED[:1]))
    restricted = open_panel(first, frozen, store, loaded)

    report = publish_aggregates(store, INDUSTRY)

    assert restricted.coverage.losses_by_state == {'01': {f'place:{private_reason}': 2}}
    assert report.coverage.losses_by_state == {'01': {'place:other_fallback': 2}}


def test_store_stays_at_bound_directory_after_ancestor_alias_is_retargeted(tmp_path):
    original = tmp_path / 'original'
    original.mkdir()
    checkout = tmp_path / 'other-checkout'
    checkout.mkdir()
    (checkout / '.git').write_text('gitdir: ../synthetic-git-directory\n')
    diverted = checkout / 'operator'
    diverted.mkdir(mode=0o700)
    alias = tmp_path / 'alias'
    alias.symlink_to(original, target_is_directory=True)
    frozen = comparison()
    request = admission_for(frozen)
    store = OpeningStore(
        alias / 'operator', resolve_approval={INDUSTRY: request}.get,
    )
    alias.unlink()
    alias.symlink_to(checkout, target_is_directory=True)

    open_panel(request, frozen, store, fixture_loader(frame(INDUSTRY)))

    assert tuple(diverted.iterdir()) == ()
    assert (original / 'operator' / f'{RUN}-industry.json').is_file()


def test_negative_isolation_without_sibling_fingerprint_remains_binding(tmp_path):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    breach = replace(
        separation_for(first, sibling, isolated=False), sibling_comparison_sha256=None,
    )
    store = private_store(tmp_path, first, separation=lambda *_: breach)
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))

    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        publish_aggregates(store, INDUSTRY)

    assert store.read_record(INDUSTRY).separation == breach
    later_store = private_store(
        tmp_path, first, sibling, separation=lambda *_: separation_for(first, sibling)
    )
    loader = Mock()
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        open_panel(sibling, occupation, later_store, loader)
    assert loader.call_count == 0


def test_store_rejects_group_readable_journal_directory(tmp_path):
    operator_directory = tmp_path / 'operator'
    operator_directory.mkdir()
    operator_directory.chmod(0o750)

    with pytest.raises(OpeningRefused, match='operator-only'):
        OpeningStore(operator_directory)


@pytest.mark.parametrize('action', ['publish', 'sibling_replay'])
def test_trusted_breach_corrects_saved_positive_separation(tmp_path, action):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    positive = separation_for(first, sibling)
    store = private_store(tmp_path, first, sibling, separation=lambda *_: positive)
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    failed_loader = Mock(side_effect=OSError('fixture read failed'))
    with pytest.raises(opening.OpeningFailed):
        open_panel(sibling, occupation, store, failed_loader)
    assert store.read_record(INDUSTRY).separation == positive

    negative = replace(positive, isolated=False, evidence='Exposure documented before freeze')
    corrected = private_store(
        tmp_path, first, sibling, replay=lambda *_: 'reviewed replay',
        separation=lambda *_: negative,
    )
    replay_loader = fixture_loader(frame(OCCUPATION))
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        if action == 'publish':
            publish_aggregates(corrected, INDUSTRY)
        else:
            open_panel(sibling, occupation, corrected, replay_loader, replay=True)

    assert replay_loader.call_count == 0
    assert corrected.read_record(INDUSTRY).separation == negative
    assert not corrected.read_record(INDUSTRY).disclosed
    assert len(corrected.read_record(OCCUPATION).attempts) == 1
    restored_resolver = private_store(
        tmp_path, first, sibling, replay=lambda *_: 'reviewed replay',
        separation=lambda *_: positive,
    )
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        publish_aggregates(restored_resolver, INDUSTRY)
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        open_panel(sibling, occupation, restored_resolver, replay_loader, replay=True)
    assert replay_loader.call_count == 0


@pytest.mark.parametrize('issue', ['panel', 'product', 'allowlist', 'first_admission'])
def test_disclosure_rejects_wrong_sibling_scope_from_trusted_resolver(tmp_path, issue):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    invalid = {
        'panel': replace(sibling, panel=INDUSTRY, product=first.product),
        'product': replace(sibling, product=first.product),
        'allowlist': replace(sibling, member_allowlist=frozenset({'report.json'})),
        'first_admission': first,
    }[issue]
    approvals = {INDUSTRY: first, OCCUPATION: invalid}
    store = OpeningStore(
        tmp_path / 'operator', resolve_approval=approvals.get,
        resolve_separation=lambda *_: separation_for(first, invalid),
    )
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))

    with pytest.raises(OpeningRefused):
        publish_aggregates(store, INDUSTRY)

    assert not store.read_record(INDUSTRY).disclosed


def test_disclosure_without_sibling_admission_requires_distinct_frozen_fingerprint(tmp_path):
    frozen = comparison()
    first = admission_for(frozen)
    store = private_store(tmp_path, first, separation=lambda *_: separation_for(first, first))
    open_panel(first, frozen, store, fixture_loader(frame(INDUSTRY)))

    with pytest.raises(OpeningRefused):
        publish_aggregates(store, INDUSTRY)

    assert not store.read_record(INDUSTRY).disclosed


@pytest.mark.skipif(sys.platform != 'darwin', reason='requires Darwin extended ACLs')
def test_operator_directory_with_extended_acl_is_refused_before_any_opening(tmp_path):
    directory = tmp_path / 'operator'
    directory.mkdir(mode=0o700)
    subprocess.run([
        '/bin/chmod', '+a', 'group:everyone allow read,execute,file_inherit,directory_inherit',
        str(directory),
    ], check=True)
    assert directory.stat().st_mode & 0o777 == 0o700
    frozen = comparison()
    first = admission_for(frozen)
    loader = Mock()

    with pytest.raises(OpeningRefused, match='operator-only'):
        store = OpeningStore(directory, resolve_approval={INDUSTRY: first}.get)
        open_panel(first, frozen, store, loader)

    assert loader.call_count == 0
    assert tuple(directory.iterdir()) == ()


@pytest.mark.skipif(sys.platform != 'darwin', reason='requires Darwin extended ACLs')
@pytest.mark.parametrize('file_kind', ['record', 'lock'])
def test_private_journal_files_with_extended_acl_are_refused(tmp_path, file_kind):
    frozen = comparison()
    first = admission_for(frozen)
    store = private_store(tmp_path, first)
    directory = tmp_path / 'operator'
    if file_kind == 'record':
        open_panel(first, frozen, store, fixture_loader(frame(INDUSTRY)))
        path = directory / f'{RUN}-industry.json'
    else:
        path = directory / f'{RUN}.lock'
        path.touch(mode=0o600)
    subprocess.run(['/bin/chmod', '+a', 'group:everyone allow read', str(path)], check=True)
    assert path.stat().st_mode & 0o777 == 0o600
    loader = Mock()

    with pytest.raises(OpeningRefused, match='operator-only'):
        if file_kind == 'record':
            store.read_record(INDUSTRY)
        else:
            open_panel(first, frozen, store, loader)

    assert loader.call_count == 0


@pytest.mark.parametrize('new_review', ['absent', 'conflicting_positive'])
def test_cached_positive_separation_keeps_its_original_sibling_binding(tmp_path, new_review):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    positive = separation_for(first, sibling)
    store = private_store(tmp_path, first, sibling, separation=lambda *_: positive)
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    open_panel(sibling, occupation, store, fixture_loader(frame(OCCUPATION)))
    unamended = private_store(tmp_path, first, sibling)
    if new_review == 'conflicting_positive':
        contradicting = replace(positive, sibling_comparison_sha256='e' * 64)
        amended = private_store(tmp_path, first, sibling, separation=lambda *_: contradicting)
        with pytest.raises(OpeningRefused, match='saved sibling fingerprint'):
            publish_aggregates(amended, INDUSTRY)
        assert unamended.read_record(INDUSTRY).separation == positive

    assert publish_aggregates(unamended, INDUSTRY).panel is INDUSTRY


@pytest.mark.parametrize('earlier_panel', [INDUSTRY, OCCUPATION])
def test_shared_coverage_withdrawn_after_durable_isolation_breach(tmp_path, earlier_panel):
    panel_order = (INDUSTRY, OCCUPATION) if earlier_panel is INDUSTRY else (OCCUPATION, INDUSTRY)
    earlier, later = (comparison(panel) for panel in panel_order)
    first, sibling = admission_for(earlier), admission_for(later)
    positive = separation_for(first, sibling)
    store = private_store(tmp_path, first, sibling, separation=lambda *_: positive)
    pair_place = PUBLISHED[:1]
    open_panel(first, earlier, store, fixture_loader(frame(earlier.panel, pair_place, pair_place)))
    open_panel(sibling, later, store, fixture_loader(frame(later.panel, pair_place, pair_place)))

    counts = shared_coverage(store.read_record(INDUSTRY), store.read_record(OCCUPATION))
    assert (counts.mapped_pumas, counts.resolved_pumas) == (1, 1)

    negative = replace(positive, isolated=False, evidence='Exposure documented before freeze')
    corrected = private_store(tmp_path, first, sibling, separation=lambda *_: negative)
    with pytest.raises(OpeningRefused, match='new independent judging evidence'):
        publish_aggregates(corrected, first.panel)

    assert corrected.read_record(first.panel).separation == negative
    assert shared_coverage(
        corrected.read_record(INDUSTRY), corrected.read_record(OCCUPATION)
    ) is None


@pytest.mark.parametrize('change', [
    None,
    {'run': 'unexpected-run'},
    {'first_panel': OCCUPATION},
    {'first_comparison_sha256': 'e' * 64},
    {'sibling_comparison_sha256': 'e' * 64},
])
def test_shared_coverage_requires_the_persisted_exact_positive_binding(tmp_path, change):
    industry, occupation = comparison(), comparison(OCCUPATION)
    first, sibling = admission_for(industry), admission_for(occupation)
    positive = separation_for(first, sibling)
    store = private_store(tmp_path, first, sibling, separation=lambda *_: positive)
    open_panel(first, industry, store, fixture_loader(frame(INDUSTRY)))
    open_panel(sibling, occupation, store, fixture_loader(frame(OCCUPATION)))
    record = store.read_record(INDUSTRY)
    other = store.read_record(OCCUPATION)
    changed_proof = None if change is None else replace(positive, **change)

    assert shared_coverage(replace(record, separation=changed_proof), other) is None
