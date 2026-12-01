'''Resolve frozen fixture crosswalks and form the common staffing comparison pairs.'''

import math
from collections import Counter, defaultdict
from collections.abc import Mapping
from dataclasses import dataclass
from itertools import combinations
from types import MappingProxyType
from typing import Literal

from embedding_data.staffing_evidence import FrozenIdentity, StaffingRefused
from embedding_data.staffing_panel import PointShare, StaffPanel, UnitIdentity, UnitKey

type ScoreKey = tuple[str, str]
_MAPPING_REASONS = ('mapping_unlisted', 'mapping_unresolved', 'mapping_one_to_many',
                    'mapping_collision')


@dataclass(frozen=True)
class MappingEntry:
    expected: UnitIdentity
    disposition: Literal['mapped', 'unresolved', 'one_to_many']
    matched_id: str | None = None
    equivalence_provenance: str | None = None


@dataclass(frozen=True)
class FrozenInputs:
    identity: FrozenIdentity
    mapping: Mapping[UnitKey, MappingEntry]
    fit_industries: frozenset[str]
    fit_occupations: frozenset[str]
    candidate_scores: Mapping[ScoreKey, float]
    reference_scores: Mapping[ScoreKey, float]

    def __post_init__(self):
        for field in ('mapping', 'candidate_scores', 'reference_scores'):
            object.__setattr__(self, field, MappingProxyType(dict(getattr(self, field))))


@dataclass(frozen=True)
class Pair:
    left: PointShare
    right: PointShare
    candidate_order: int
    reference_order: int


@dataclass(frozen=True)
class PairPanel:
    pairs: tuple[Pair, ...]
    published: int
    screened: int
    mapped: int
    usable: int
    exclusions: Mapping[str, int]


def _resolve_units(panel, frozen):
    resolved = {}
    issues = {}
    targets = defaultdict(list)
    for key, identity in panel.units.items():
        entry = frozen.mapping.get(key)
        if entry is None:
            issues[key] = 'mapping_unlisted'
            continue
        if entry.expected != identity:
            raise StaffingRefused('mapping_identity')
        if entry.disposition == 'one_to_many':
            issues[key] = 'mapping_one_to_many'
        elif (
            entry.disposition == 'mapped' and entry.matched_id and entry.matched_id.strip()
            and entry.equivalence_provenance and entry.equivalence_provenance.strip()
        ):
            resolved[key] = entry.matched_id
            targets[key[0], entry.matched_id].append(key)
        else:
            issues[key] = 'mapping_unresolved'
    for labels in targets.values():
        if len(labels) > 1:
            issues.update(dict.fromkeys(labels, 'mapping_collision'))
    return resolved, issues


def _score(scores, key):
    value = scores.get(key)
    if isinstance(value, int) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, float) and math.isfinite(value):
        return float(value)
    raise StaffingRefused('score_integrity')


def _order(left, right):
    return (left > right) - (left < right)


def make_pairs(panel: StaffPanel, frozen: FrozenInputs) -> PairPanel:
    resolved, issues = _resolve_units(panel, frozen)
    exclusions = Counter(panel.screen_exclusions)
    screened_counts = Counter(point.industry for point in panel.retained)
    alternatives = defaultdict(list)
    for point in panel.retained:
        problems = (issues.get(point.industry), issues.get(point.occupation))
        reason = next((reason for reason in _MAPPING_REASONS if reason in problems), None)
        if reason:
            exclusions[reason] += 1
            continue
        industry = resolved[point.industry]
        occupation = resolved[point.occupation]
        if industry not in frozen.fit_industries or occupation not in frozen.fit_occupations:
            exclusions['unsupported_score'] += 1
            continue
        key = (industry, occupation)
        alternatives[point.industry].append((
            point, _score(frozen.candidate_scores, key), _score(frozen.reference_scores, key),
        ))

    pairs = []
    usable = 0
    for industry in sorted(alternatives):
        before = len(pairs)
        ordered = sorted(alternatives[industry], key=lambda cell: cell[0].occupation)
        for (left, lc, lr), (right, rc, rr) in combinations(ordered, 2):
            if left.value == right.value:
                exclusions['share_tied_pairs'] += 1
            else:
                pairs.append(Pair(left, right, _order(lc, rc), _order(lr, rr)))
        usable += len(pairs) > before
    return PairPanel(
        tuple(pairs), len(panel.published_industries),
        sum(n >= 2 for n in screened_counts.values()),
        sum(len(cells) >= 2 for cells in alternatives.values()),
        usable, MappingProxyType(dict(exclusions)),
    )
