'''Judge paired share orders in a typed, already normalized workplace frame.'''

import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from fractions import Fraction
from itertools import combinations
from types import MappingProxyType

from embedding_data.acs_target_contract import PRODUCTS, REPLICATES, STAT_KEY_COLUMNS, Product
from embedding_data.acs_target_estimation import replicate_se

METHOD_VERSION = 'workplace-area-mix-pair-order-v1'
PUBLISHED_PUMAS = 1_004
MIN_COVERED_PUMAS = 904
MAX_RELATIVE_SE = 0.30
PAIR_Z = 1.96

_FAMILY = 'area_mix'
_VIEW = 'observed'
_SAMPLE_SET = 'annual-core-2023-2024'
_BASE_UNIVERSE = 'civilian_employed'
_POLICY = 'strict'
_UNIVERSE = f'{_BASE_UNIVERSE}:{_POLICY}'
_SOURCE = 'acs'
_MEASURE = 'forward_share'
_DEFINITION_TYPE = 'work_migration'
_PUMA_VINTAGE = 2020
_PLACE_ROLE = 'workplace'
_EXPECTED_REPLICATES = frozenset(REPLICATES)


class Panel(StrEnum):
    INDUSTRY = 'industry'
    OCCUPATION = 'occupation'

    @property
    def product(self) -> Product:
        return _PANEL_PRODUCTS[self]

    @property
    def category_type(self) -> str:
        return f'acs_{self.value}_category'


_PANEL_PRODUCTS = {
    Panel(product.dimension): product
    for product in PRODUCTS
    if (
        product.family == _FAMILY
        and product.view == _VIEW
        and product.base_universe == _BASE_UNIVERSE
        and product.evidence_policy == _POLICY
        and product.sample_set == _SAMPLE_SET
    )
}

_LEAF_TYPES = {
    Panel.INDUSTRY: ('naics_national_industry', r'naics:2022:national_industry:[0-9]{6}'),
    Panel.OCCUPATION: ('soc_detailed', r'soc:2018:detailed:[0-9]{2}-[0-9]{4}'),
}


@dataclass(frozen=True, order=True)
class PumaKey:
    state_fips: str
    area_code: str
    definition_type: str = _DEFINITION_TYPE
    vintage: int = _PUMA_VINTAGE
    role: str = _PLACE_ROLE

    @property
    def unit_type(self) -> str:
        return f'{self.definition_type}_puma'

    @property
    def unit_id(self) -> str:
        return f'geography:{self.vintage}:{self.unit_type}:{self.state_fips}{self.area_code}'


@dataclass(frozen=True, order=True)
class CategoryKey:
    unit_type: str
    unit_id: str


@dataclass(frozen=True)
class CellKey:
    product_id: str
    place: PumaKey
    category: CategoryKey
    vintage: str
    source: str = _SOURCE
    family: str = _FAMILY
    view: str = _VIEW
    universe: str = _UNIVERSE
    sample_set: str = _SAMPLE_SET
    measure: str = _MEASURE

    @classmethod
    def for_panel(cls, panel: Panel, place: PumaKey, category: CategoryKey) -> CellKey:
        product = panel.product
        return cls(product.product_id, place, category, product.vintage)

    @property
    def wire_key(self) -> tuple[str, ...]:
        endpoints = {
            'unit_a_type': self.place.unit_type, 'unit_a': self.place.unit_id,
            'unit_b_type': self.category.unit_type, 'unit_b': self.category.unit_id,
        }
        return tuple(
            endpoints[column] if column in endpoints else getattr(self, column)
            for column in STAT_KEY_COLUMNS
        )


@dataclass(frozen=True)
class CategoryIdentity:
    '''Observed registry identity and canonical leaf node IDs used to check equivalence.'''

    source_scheme: str
    paired_census_code: str | None
    source_token: str | None
    canonical_leaf_candidates: tuple[str, ...] = ()
    aggregate: bool = False
    partial: bool = False
    special: bool = False
    ambiguous: bool = False

    def __post_init__(self) -> None:
        candidates = tuple(self.canonical_leaf_candidates)
        object.__setattr__(self, 'canonical_leaf_candidates', candidates)


@dataclass(frozen=True)
class Cell:
    key: CellKey
    value: float | None
    se: float | None
    se_method: str
    n_unweighted: int
    denominator: float | None
    point_status: str
    flags: tuple[str, ...]
    category_identity: CategoryIdentity
    se_status: str = 'defined'


@dataclass(frozen=True)
class ReplicateRow:
    key: CellKey
    number: int
    value: float | None
    defined: bool


@dataclass(frozen=True)
class PanelFrame:
    panel: Panel
    published_pumas: tuple[PumaKey, ...]
    cells: tuple[Cell, ...]
    replicates_for: Callable[[frozenset[CellKey]], Iterable[ReplicateRow]]


@dataclass(frozen=True, order=True)
class ScoreKey:
    place: PumaKey
    category: CategoryKey


@dataclass(frozen=True)
class PlaceMapping:
    place: PumaKey | None
    fallback_reason: str | None = None


class MappingPath(StrEnum):
    DIRECT = 'direct'
    LEAF = 'leaf'


@dataclass(frozen=True)
class CategoryMapping:
    expected_identity: CategoryIdentity
    category: CategoryKey | None
    path: MappingPath | None = None
    equivalence_evidence: str | None = None
    fallback_reason: str | None = None


@dataclass(frozen=True)
class ArmScores:
    '''Synthetic inference scores rounded to the declared number of decimal places.'''

    scores: Mapping[ScoreKey, float]
    decimal_places: int
    hierarchy: str
    candidate_features: frozenset[CategoryKey] = frozenset()
    manifest_sha256: str | None = None
    hierarchy_support: frozenset[CategoryKey] = frozenset()

    def __post_init__(self) -> None:
        if type(self.decimal_places) is not int or self.decimal_places < 0:
            raise ValueError('score precision must be a nonnegative number of decimal places')
        object.__setattr__(self, 'scores', MappingProxyType(dict(self.scores)))
        object.__setattr__(self, 'candidate_features', frozenset(self.candidate_features))
        object.__setattr__(self, 'hierarchy_support', frozenset(self.hierarchy_support))


@dataclass(frozen=True)
class FrozenInputs:
    panel: Panel
    place_map: Mapping[PumaKey, PlaceMapping]
    category_map: Mapping[CategoryKey, CategoryMapping]
    candidate: ArmScores
    reference: ArmScores

    def __post_init__(self) -> None:
        if not self.candidate.hierarchy.strip() or (
            self.candidate.hierarchy != self.reference.hierarchy
        ):
            raise ValueError('comparison arms require a common nonblank hierarchy pin')
        object.__setattr__(self, 'place_map', MappingProxyType(dict(self.place_map)))
        object.__setattr__(self, 'category_map', MappingProxyType(dict(self.category_map)))


@dataclass(frozen=True)
class Coverage:
    '''PUMA counts, pair counts, and cell exclusions grouped by state and reason.'''

    published_pumas: int
    screened_pumas: int
    mapped_pumas: int
    resolved_pumas: int
    screened_cells: int
    mapped_alternatives: int
    common_pairs: int
    resolved_pairs: int
    observed_ties: int
    unresolved_pairs: int
    losses_by_state: Mapping[str, Mapping[str, int]]


@dataclass(frozen=True)
class ResolvedPair:
    puma: PumaKey
    left: CellKey
    right: CellKey
    point_direction: int
    replicate_directions: tuple[int, ...]


@dataclass(frozen=True)
class Preflight:
    panel: Panel
    coverage: Coverage
    mapped_pumas: frozenset[PumaKey]
    resolved_pumas: frozenset[PumaKey]
    resolved_pairs: tuple[ResolvedPair, ...]
    screened_cells: tuple[Cell, ...]
    _frozen: FrozenInputs | None = field(default=None, repr=False, compare=False)


@dataclass(frozen=True)
class PanelScore:
    panel: Panel
    candidate: float
    reference: float
    contrast: float
    replicate_contrasts: tuple[float, ...]
    replicate_min: float
    replicate_max: float
    replicate_positive: int
    pair_count_histogram: dict[int, int]
    directional_advantage: bool


def _native_workplace(place: PumaKey) -> bool:
    return (
        place.definition_type == _DEFINITION_TYPE
        and place.vintage == _PUMA_VINTAGE
        and place.role == _PLACE_ROLE
        and re.fullmatch(r'[0-9]{2}', place.state_fips) is not None
        and re.fullmatch(r'[0-9]{5}', place.area_code) is not None
    )


def _passes_screen(cell: Cell) -> bool:
    return (
        cell.point_status == 'defined'
        and cell.value is not None
        and math.isfinite(cell.value)
        and cell.value > 0
        and cell.n_unweighted >= 1
        and cell.se_method == 'replicate'
        and cell.se_status == 'defined'
        and cell.se is not None
        and math.isfinite(cell.se)
        and cell.se > 0
        and cell.se / cell.value <= MAX_RELATIVE_SE
    )


def _observed_category(category: CategoryKey, category_type: str) -> bool:
    prefix = f'feature:{category_type}:'
    return (
        category.unit_type == category_type
        and category.unit_id.startswith(prefix)
        and bool(category.unit_id.removeprefix(prefix).strip())
    )


def _screen(frame: PanelFrame) -> tuple[Cell, ...]:
    published = set(frame.published_pumas)
    if len(published) != len(frame.published_pumas) or not all(map(_native_workplace, published)):
        raise ValueError('invalid published native workplace PUMA frame')
    seen = set()
    retained = []
    product = frame.panel.product
    category_type = frame.panel.category_type
    for cell in frame.cells:
        key = cell.key
        if (
            key != CellKey(product.product_id, key.place, key.category, product.vintage)
            or key.place not in published
            or not _observed_category(key.category, category_type)
        ):
            raise ValueError(f'off-scope panel statistic: {key}')
        if key in seen:
            raise ValueError(f'duplicate panel statistic: {key}')
        seen.add(key)
        if _passes_screen(cell):
            retained.append(cell)
    return tuple(sorted(retained, key=lambda cell: (cell.key.place, cell.key.category)))


def _category_destination(
    source: CategoryKey, mapping: CategoryMapping, panel: Panel,
) -> CategoryKey | None:
    category = mapping.category
    if category is None or not _observed_category(source, panel.category_type):
        return None
    identity = mapping.expected_identity
    if mapping.path is MappingPath.DIRECT:
        return category if category == source else None
    unit_type, leaf_pattern = _LEAF_TYPES[panel]
    if (
        mapping.path is MappingPath.LEAF
        and mapping.equivalence_evidence
        and mapping.equivalence_evidence.strip()
        and not (identity.aggregate or identity.partial or identity.special or identity.ambiguous)
        and category.unit_type == unit_type
        and re.fullmatch(leaf_pattern, category.unit_id)
        and identity.canonical_leaf_candidates == (category.unit_id,)
    ):
        return category
    return None


def _prediction_loss(key: ScoreKey, frozen: FrozenInputs) -> str | None:
    for name, arm in (('candidate', frozen.candidate), ('reference', frozen.reference)):
        if key not in arm.scores:
            return f'prediction:missing_{name}'
        if not math.isfinite(arm.scores[key]):
            return f'prediction:nonfinite_{name}'
    return None


def _coverage_loss(
    key: CellKey,
    destination: CategoryKey | None,
    collisions: set[CategoryKey],
    frozen: FrozenInputs,
) -> str | None:
    place = frozen.place_map.get(key.place)
    if place is None:
        return 'place:missing_mapping'
    if place.place != key.place:
        reason = place.fallback_reason or ('missing_native' if place.place is None else 'mismatch')
        return f'place:{reason}'
    if destination is None:
        mapping = frozen.category_map.get(key.category)
        if mapping is None:
            return 'category:missing_mapping'
        return f'category:{mapping.fallback_reason or "unsupported_mapping"}'
    if destination in collisions:
        return 'category:non_equivalent_collision'
    if destination not in frozen.candidate.candidate_features:
        return 'category:missing_candidate_feature'
    for name, arm in (('candidate', frozen.candidate), ('reference', frozen.reference)):
        if destination not in arm.hierarchy_support:
            return f'category:missing_{name}_hierarchy'
    return _prediction_loss(ScoreKey(key.place, destination), frozen)


def _map_cells(
    cells: tuple[Cell, ...], frozen: FrozenInputs,
) -> tuple[dict[PumaKey, list[Cell]], dict[str, Counter[str]]]:
    destinations = {
        source: destination
        for source, mapping in frozen.category_map.items()
        if (destination := _category_destination(source, mapping, frozen.panel)) is not None
    }
    # A frozen mapping's one-to-one identity cannot depend on target or prediction coverage.
    collisions = {key for key, count in Counter(destinations.values()).items() if count > 1}

    common = defaultdict(list)
    losses_by_state = defaultdict(Counter)
    for cell in cells:
        key = cell.key
        mapping = frozen.category_map.get(key.category)
        if (
            mapping is not None
            and mapping.category is not None
            and mapping.expected_identity != cell.category_identity
        ):
            raise ValueError(f'category registry identity contradicts frozen map: {key.category}')
        loss = _coverage_loss(key, destinations.get(key.category), collisions, frozen)
        if loss is None:
            common[key.place].append(cell)
        else:
            losses_by_state[key.place.state_fips][loss] += 1
    return dict(common), dict(losses_by_state)


def _replicate_vectors(
    frame: PanelFrame, keys: frozenset[CellKey],
) -> dict[CellKey, tuple[float, ...]]:
    if not keys:
        return {}
    numbered: dict[CellKey, dict[int, float]] = {key: {} for key in keys}
    for row in frame.replicates_for(keys):
        if row.key not in numbered:
            continue
        values = numbered[row.key]
        if type(row.number) is not int or row.number not in _EXPECTED_REPLICATES:
            raise ValueError(f'invalid replicate number {row.number} for {row.key}')
        if row.number in values:
            raise ValueError(f'duplicate replicate {row.number} for {row.key}')
        if not row.defined or row.value is None or not math.isfinite(row.value):
            raise ValueError(f'undefined replicate {row.number} for {row.key}')
        values[row.number] = row.value
    for key, values in numbered.items():
        if missing := sorted(_EXPECTED_REPLICATES - values.keys()):
            raise ValueError(f'missing replicates {missing} for {key}')
    return {
        key: tuple(values[number] for number in REPLICATES) for key, values in numbered.items()
    }


def _direction(difference: float) -> int:
    return int(difference > 0) - int(difference < 0)


def _resolve_pairs(
    common: Mapping[PumaKey, list[Cell]], vectors: Mapping[CellKey, tuple[float, ...]],
) -> tuple[tuple[ResolvedPair, ...], int, int]:
    resolved = []
    ties = unresolved = 0
    for place, cells in common.items():
        for left, right in combinations(cells, 2):
            difference = left.value - right.value
            if difference == 0:
                ties += 1
                continue
            differences = tuple(
                a - b for a, b in zip(vectors[left.key], vectors[right.key], strict=True)
            )
            if abs(difference) <= PAIR_Z * replicate_se(difference, differences):
                unresolved += 1
                continue
            resolved.append(ResolvedPair(
                place,
                left.key,
                right.key,
                _direction(difference),
                tuple(map(_direction, differences)),
            ))
    return tuple(resolved), ties, unresolved


def preflight(frame: PanelFrame, frozen: FrozenInputs) -> Preflight:
    '''Apply the screen, common support and observed order rule without scoring either arm.'''
    if frame.panel is not frozen.panel:
        raise ValueError('frozen comparison and frame name different panels')
    screened = _screen(frame)
    common, losses = _map_cells(screened, frozen)
    paired = {place: cells for place, cells in common.items() if len(cells) >= 2}
    keys = frozenset(cell.key for cells in paired.values() for cell in cells)
    pairs, ties, unresolved = _resolve_pairs(paired, _replicate_vectors(frame, keys))
    mapped_pumas = frozenset(paired)
    resolved_pumas = frozenset(pair.puma for pair in pairs)
    screened_by_puma = Counter(cell.key.place for cell in screened)
    coverage = Coverage(
        published_pumas=len(frame.published_pumas),
        screened_pumas=sum(count >= 2 for count in screened_by_puma.values()),
        mapped_pumas=len(mapped_pumas),
        resolved_pumas=len(resolved_pumas),
        screened_cells=len(screened),
        mapped_alternatives=sum(map(len, common.values())),
        common_pairs=len(pairs) + ties + unresolved,
        resolved_pairs=len(pairs),
        observed_ties=ties,
        unresolved_pairs=unresolved,
        losses_by_state={state: dict(counts) for state, counts in losses.items()},
    )
    return Preflight(frame.panel, coverage, mapped_pumas, resolved_pumas, pairs, screened, frozen)


def _prediction_direction(arm: ArmScores, left: ScoreKey, right: ScoreKey) -> int:
    a = round(arm.scores[left], arm.decimal_places)
    b = round(arm.scores[right], arm.decimal_places)
    return int(a > b) - int(a < b)


def _pair_credit(observed: int, predicted: int) -> int:
    # Express credit in half units so an exact zero contrast survives aggregation.
    return 1 + observed * predicted


def _puma_scores(
    pairs: list[ResolvedPair], frozen: FrozenInputs,
) -> tuple[Fraction, Fraction, tuple[Fraction, ...]]:
    candidate = reference = 0
    contrasts = [0] * len(REPLICATES)
    for pair in pairs:
        left, right = (
            ScoreKey(pair.puma, frozen.category_map[key.category].category)
            for key in (pair.left, pair.right)
        )
        candidate_order = _prediction_direction(frozen.candidate, left, right)
        reference_order = _prediction_direction(frozen.reference, left, right)
        candidate += _pair_credit(pair.point_direction, candidate_order)
        reference += _pair_credit(pair.point_direction, reference_order)
        for index, direction in enumerate(pair.replicate_directions):
            contrasts[index] += (
                _pair_credit(direction, candidate_order) - _pair_credit(direction, reference_order)
            )
    denominator = 2 * len(pairs)
    return (
        Fraction(candidate, denominator),
        Fraction(reference, denominator),
        tuple(Fraction(contrast, denominator) for contrast in contrasts),
    )


def score(result: Preflight, frozen: FrozenInputs) -> PanelScore:
    '''Score the full estimate and aligned replicates on the fixed resolved pair set.'''
    if result.panel is not frozen.panel or result._frozen is not frozen:
        raise ValueError('scoring requires the frozen comparison used in preflight')
    if not result.resolved_pairs:
        raise ValueError('cannot score a panel without resolved pairs')

    groups = defaultdict(list)
    for pair in result.resolved_pairs:
        groups[pair.puma].append(pair)
    puma_scores = [_puma_scores(pairs, frozen) for pairs in groups.values()]
    candidate = sum(row[0] for row in puma_scores) / len(groups)
    reference = sum(row[1] for row in puma_scores) / len(groups)
    replicate_contrasts = tuple(
        sum(contrasts) / len(groups)
        for contrasts in zip(*(row[2] for row in puma_scores), strict=True)
    )
    positive = sum(contrast > 0 for contrast in replicate_contrasts)
    contrast = candidate - reference
    return PanelScore(
        panel=result.panel,
        candidate=float(candidate),
        reference=float(reference),
        contrast=float(contrast),
        replicate_contrasts=tuple(map(float, replicate_contrasts)),
        replicate_min=float(min(replicate_contrasts)),
        replicate_max=float(max(replicate_contrasts)),
        replicate_positive=positive,
        pair_count_histogram=dict(Counter(map(len, groups.values()))),
        directional_advantage=contrast > 0 and positive == len(REPLICATES),
    )
