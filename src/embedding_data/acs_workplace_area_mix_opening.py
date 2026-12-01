'''Restrict and journal openings of the frozen workplace area-mix comparison.'''

import ctypes
import errno
import fcntl
import hashlib
import json
import os
import re
import stat
import sys
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, dataclass, fields, is_dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

from embedding_data import acs_target_contract, acs_target_estimation
from embedding_data import acs_workplace_area_mix as judge
from embedding_data.acs_workplace_area_mix import (
    Coverage,
    FrozenInputs,
    Panel,
    PanelFrame,
    PanelScore,
    PumaKey,
    preflight,
    score,
)
from embedding_data.manifest import sha256_file
from embedding_data.paths import PROJECT_ROOT

CONSUMER_SPEC = 'specs/independent-workplace-area-mix.md'
RUN = 'stage9_acs_targets_20261126_r5'
INVENTORY_SHA256 = '674b8ab76a231d3c7751a7828df7554be5d3d62368b0b9e4ad37486db9484c26'
MEMBER_NAMES = frozenset({
    'report.json', 'targets_observed.parquet', 'target_support.parquet',
    'target_units.parquet', 'replicate_estimates.parquet',
})
_JUDGE_ROLE = 'judge-only'
_DARWIN_ACL_TYPE_EXTENDED = 0x100
_REPORT_RULE = 'directional-advantage-if-point-and-all-replicates-positive'
_COMPLETE = frozenset({'below_floor', 'scored'})


class OpeningRefused(RuntimeError):
    '''An admission, journal, or disclosure rule prevents the operation.'''


class OpeningFailed(RuntimeError):
    '''An attempted opening failed and was recorded in the private journal.'''


@dataclass(frozen=True)
class Admission:
    panel: Panel
    product: str
    protocol_commit: str
    protocol_entry: str
    consumer_spec: str
    admitting_commit: str
    run: str
    inventory_sha256: str
    member_allowlist: frozenset[str]
    comparison_sha256: str
    role: str = _JUDGE_ROLE

    def __post_init__(self) -> None:
        object.__setattr__(self, 'member_allowlist', frozenset(self.member_allowlist))


@dataclass(frozen=True)
class MemberIdentity:
    name: str
    byte_count: int
    sha256: str


@dataclass(frozen=True)
class LoadedPanel:
    frame: PanelFrame
    members: tuple[MemberIdentity, ...]
    verify_unchanged: Callable[[], None]


@dataclass(frozen=True)
class Separation:
    '''Trusted review of containment and the sibling's exact frozen comparison.'''

    run: str
    first_panel: Panel
    first_comparison_sha256: str
    sibling_comparison_sha256: str | None
    evidence: str
    isolated: bool


@dataclass(frozen=True)
class Attempt:
    started_utc: str
    software: dict[str, str]
    disposition: str = 'opening'
    finished_utc: str | None = None
    error_type: str | None = None
    replay_evidence: str | None = None


@dataclass(frozen=True)
class OpeningRecord:
    admission: Admission
    attempts: tuple[Attempt, ...]
    opened_after: Admission | None = None
    approved_sibling: Admission | None = None
    verified_members: tuple[MemberIdentity, ...] = ()
    frame_sha256: str | None = None
    coverage: Coverage | None = None
    mapped_pumas: frozenset[PumaKey] = frozenset()
    resolved_pumas: frozenset[PumaKey] = frozenset()
    score: PanelScore | None = None
    separation: Separation | None = None
    disclosed: bool = False

    @property
    def disposition(self) -> str:
        return self.attempts[-1].disposition


@dataclass(frozen=True)
class SharedCounts:
    mapped_pumas: int
    resolved_pumas: int


@dataclass(frozen=True)
class AgreementSummary:
    candidate: float
    reference: float
    contrast: float
    replicate_range: tuple[float, float]
    positive_replicates: int
    pair_count_histogram: dict[int, int]
    directional_advantage: bool


@dataclass(frozen=True)
class PanelReport:
    panel: Panel
    disposition: str
    attribution: str
    coverage: Coverage
    agreement: AgreementSummary | None
    claim: str


def _json(value: object) -> str:
    return json.dumps(value, allow_nan=False, separators=(',', ':'), sort_keys=True)


def _canonical(value: object) -> object:
    if is_dataclass(value):
        return [type(value).__name__, [
            [field.name, _canonical(getattr(value, field.name))] for field in fields(value)
        ]]
    if isinstance(value, Mapping):
        items = [(_canonical(key), _canonical(item)) for key, item in value.items()]
        return ['mapping', sorted(items, key=lambda item: _json(item[0]))]
    if isinstance(value, (set, frozenset)):
        return ['set', sorted(map(_canonical, value), key=_json)]
    if isinstance(value, (list, tuple)):
        return [_canonical(item) for item in value]
    if isinstance(value, float):
        return ['float', value.hex()]
    return value


def _fingerprint(value: object) -> str:
    return hashlib.sha256(_json(_canonical(value)).encode()).hexdigest()


def comparison_fingerprint(frozen: FrozenInputs) -> str:
    '''Bind both typed arms, maps, and the judging and disclosure rules.'''
    return _fingerprint((
        frozen, judge.METHOD_VERSION, judge.PUBLISHED_PUMAS, judge.MIN_COVERED_PUMAS,
        judge.MAX_RELATIVE_SE, judge.PAIR_Z, judge.REPLICATES, _REPORT_RULE,
    ))


def _approved_scope(admission: Admission) -> bool:
    return (
        isinstance(admission.panel, Panel)
        and admission.product == admission.panel.product.product_id
        and admission.role == _JUDGE_ROLE
        and admission.consumer_spec == CONSUMER_SPEC
        and admission.run == RUN
        and admission.inventory_sha256 == INVENTORY_SHA256
        and admission.member_allowlist == MEMBER_NAMES
        and re.fullmatch(r'[0-9a-f]{40}', admission.protocol_commit) is not None
        and admission.protocol_entry.strip() != ''
        and re.fullmatch(r'[0-9a-f]{40}', admission.admitting_commit) is not None
        and _is_sha256(admission.comparison_sha256)
    )


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def _software() -> dict[str, str]:
    paths = (
        Path(__file__), Path(judge.__file__), Path(acs_target_contract.__file__),
        Path(acs_target_estimation.__file__),
    )
    return {'python': sys.version, **{path.name: sha256_file(path) for path in paths}}


def _now() -> str:
    return datetime.now(UTC).isoformat()


def _encode(record: OpeningRecord) -> str:
    wire = asdict(record)
    for field in ('admission', 'opened_after', 'approved_sibling'):
        if (admission := getattr(record, field)) is not None:
            wire[field]['member_allowlist'] = sorted(admission.member_allowlist)
    wire['mapped_pumas'] = [asdict(key) for key in sorted(record.mapped_pumas)]
    wire['resolved_pumas'] = [asdict(key) for key in sorted(record.resolved_pumas)]
    return _json(wire)


def _decode(wire: dict) -> OpeningRecord:
    for field in ('admission', 'opened_after', 'approved_sibling'):
        if (admission := wire[field]) is not None:
            admission['panel'] = Panel(admission['panel'])
            wire[field] = Admission(**admission)
    wire['attempts'] = tuple(Attempt(**attempt) for attempt in wire['attempts'])
    wire['verified_members'] = tuple(
        MemberIdentity(**member) for member in wire['verified_members']
    )
    if (coverage := wire['coverage']) is not None:
        wire['coverage'] = Coverage(**coverage)
    for field in ('mapped_pumas', 'resolved_pumas'):
        wire[field] = frozenset(PumaKey(**key) for key in wire[field])
    if (result := wire['score']) is not None:
        result['panel'] = Panel(result['panel'])
        result['replicate_contrasts'] = tuple(result['replicate_contrasts'])
        result['pair_count_histogram'] = {
            int(count): pumas for count, pumas in result['pair_count_histogram'].items()
        }
        wire['score'] = PanelScore(**result)
    if (separation := wire['separation']) is not None:
        separation['first_panel'] = Panel(separation['first_panel'])
        wire['separation'] = Separation(**separation)
    return OpeningRecord(**wire)


def _has_darwin_acl(fd: int) -> bool:
    # Darwin sys/acl.h exposes extended ACLs on the open descriptor.
    libc = ctypes.CDLL(None, use_errno=True)
    get_acl = libc.acl_get_fd_np
    get_acl.argtypes = (ctypes.c_int, ctypes.c_int)
    get_acl.restype = ctypes.c_void_p
    acl = get_acl(fd, _DARWIN_ACL_TYPE_EXTENDED)
    if acl:
        free_acl = libc.acl_free
        free_acl.argtypes = (ctypes.c_void_p,)
        free_acl.restype = ctypes.c_int
        free_acl(acl)
        return True
    if ctypes.get_errno() != errno.ENOENT:
        raise OpeningRefused('cannot verify operator-only permissions on the opening journal')
    return False


def _require_private(fd: int, is_kind: Callable[[int], bool]) -> None:
    info = os.fstat(fd)
    if not is_kind(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
        raise OpeningRefused('opening journal requires an operator-only directory and files')
    if sys.platform == 'darwin' and _has_darwin_acl(fd):
        raise OpeningRefused('opening journal requires operator-only access without extended ACLs')


def _require_outside_checkouts(path: Path) -> None:
    # A linked worktree and the primary checkout both have a .git marker.
    if path.is_relative_to(PROJECT_ROOT) or any(
        (parent / '.git').exists() for parent in (path, *path.parents)
    ):
        raise OpeningRefused('operator directory must be outside Git checkouts')


def _directory_identity(fd: int) -> tuple[int, int]:
    identity = os.fstat(fd)
    return identity.st_dev, identity.st_ino


class OpeningStore:
    '''A private journal and its separately configured trust sources.

    Approval resolves one exact entry already reviewed by the shared protocol owner.
    Separation and replay supply reviewed evidence from the operator's control plane.
    With no such sources configured the store only permits reading existing records.
    '''

    def __init__(
        self,
        private_directory: Path,
        *,
        resolve_approval: Callable[[Panel], Admission | None] | None = None,
        authorize_replay: Callable[[OpeningRecord], str | None] | None = None,
        resolve_separation: Callable[[Admission], Separation | None] | None = None,
    ) -> None:
        self._directory = Path(private_directory).resolve()
        _require_outside_checkouts(self._directory)
        self._directory.mkdir(mode=0o700, exist_ok=True)
        self._identity: tuple[int, int] | None = None
        self.resolve_approval = resolve_approval
        self.authorize_replay = authorize_replay
        self.resolve_separation = resolve_separation
        with self._directory_fd() as fd:
            self._identity = _directory_identity(fd)

    @contextmanager
    def _directory_fd(self) -> Iterator[int]:
        resolved = self._directory.resolve(strict=True)
        if resolved != self._directory:
            raise OpeningRefused('operator directory path changed')
        _require_outside_checkouts(resolved)
        fd = os.open(self._directory, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            _require_private(fd, stat.S_ISDIR)
            if self._identity is not None and _directory_identity(fd) != self._identity:
                raise OpeningRefused('operator directory was replaced')
            yield fd
        finally:
            os.close(fd)

    @contextmanager
    def _claim(self) -> Iterator[int]:
        # The lock covers both panels so that the first opening and disclosure order
        # stay unambiguous even when two operators' processes start together.
        with self._directory_fd() as directory:
            fd = os.open(
                f'{RUN}.lock', os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600,
                dir_fd=directory,
            )
            try:
                _require_private(fd, stat.S_ISREG)
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError as error:
                    raise OpeningRefused('a judging operation is already in progress') from error
                yield directory
            finally:
                os.close(fd)

    def read_record(self, panel: Panel) -> OpeningRecord | None:
        '''Read the restricted record in the operator-only directory.'''
        with self._directory_fd() as directory:
            return self._read(directory, panel)

    @staticmethod
    def _name(panel: Panel) -> str:
        return f'{RUN}-{Panel(panel)}.json'

    def _read(self, directory: int, panel: Panel) -> OpeningRecord | None:
        try:
            fd = os.open(
                self._name(panel), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory
            )
        except FileNotFoundError:
            return None
        with os.fdopen(fd, encoding='utf-8') as stream:
            _require_private(stream.fileno(), stat.S_ISREG)
            record = _decode(json.load(stream))
        if not record.attempts or record.admission.panel is not panel:
            raise OpeningRefused('journal entry does not match the requested panel')
        return record

    def _write(self, directory: int, record: OpeningRecord) -> None:
        data = _encode(record)
        temporary = f'.opening-{uuid4().hex}'
        fd = os.open(
            temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600, dir_fd=directory,
        )
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as stream:
                _require_private(stream.fileno(), stat.S_ISREG)
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(
                temporary, self._name(record.admission.panel),
                src_dir_fd=directory, dst_dir_fd=directory,
            )
            os.fsync(directory)
        finally:
            try:
                os.unlink(temporary, dir_fd=directory)
            except FileNotFoundError:
                pass


def _sibling(panel: Panel) -> Panel:
    return Panel.OCCUPATION if panel is Panel.INDUSTRY else Panel.INDUSTRY


def _require_approval(
    admission: Admission, frozen: FrozenInputs, store: OpeningStore,
) -> None:
    if not _approved_scope(admission) or admission.panel is not frozen.panel:
        raise OpeningRefused('admission lies outside the approved judging scope')
    if store.resolve_approval is None or store.resolve_approval(admission.panel) != admission:
        raise OpeningRefused('no exact independently reviewed panel approval')
    if admission.comparison_sha256 != comparison_fingerprint(frozen):
        raise OpeningRefused('frozen comparison does not match the approved fingerprint')


def _separation_matches(proof: Separation, admission: Admission) -> bool:
    return (
        proof.run == admission.run
        and proof.first_panel is admission.panel
        and proof.first_comparison_sha256 == admission.comparison_sha256
        and bool(proof.evidence.strip())
    )


def _separation(
    store: OpeningStore,
    directory: int,
    prior: OpeningRecord,
    sibling: Admission | None,
) -> Separation:
    proof = prior.separation
    if proof is not None and not proof.isolated:
        raise OpeningRefused('later panel requires new independent judging evidence')
    current = (
        store.resolve_separation(prior.admission) if store.resolve_separation is not None else None
    )
    if current is not None:
        if not _separation_matches(current, prior.admission):
            raise OpeningRefused('document separation or use new independent judging evidence')
        if not current.isolated:
            store._write(directory, replace(prior, separation=current))
            raise OpeningRefused('later panel requires new independent judging evidence')
        if (
            proof is not None
            and current.sibling_comparison_sha256 != proof.sibling_comparison_sha256
        ):
            raise OpeningRefused('reviewed separation differs from the saved sibling fingerprint')
        proof = proof or current
    if proof is None or not _separation_matches(proof, prior.admission):
        raise OpeningRefused('document separation or use new independent judging evidence')
    if (
        not _is_sha256(proof.sibling_comparison_sha256)
        or proof.sibling_comparison_sha256 == prior.admission.comparison_sha256
    ):
        raise OpeningRefused('document the exact frozen sibling before using this opening')
    if sibling is not None and proof.sibling_comparison_sha256 != sibling.comparison_sha256:
        raise OpeningRefused('sibling differs from the comparison frozen under separation')
    return proof

def _start(
    store: OpeningStore, directory: int, admission: Admission, replay: bool,
) -> OpeningRecord:
    previous = store._read(directory, admission.panel)
    earlier = store._read(directory, _sibling(admission.panel))
    replay_evidence = None
    if previous is None:
        if replay:
            raise OpeningRefused('no existing failed opening can be replayed')
        previous = OpeningRecord(
            admission, (), opened_after=earlier.admission if earlier is not None else None
        )
    else:
        if (
            not replay or previous.disclosed or previous.disposition in _COMPLETE
            or previous.admission != admission or store.authorize_replay is None
        ):
            raise OpeningRefused('existing opening cannot be reopened')
        replay_evidence = store.authorize_replay(previous)
        if not isinstance(replay_evidence, str) or not replay_evidence.strip():
            raise OpeningRefused('same-input replay lacks explicit authorization')
        if previous.disposition == 'opening':
            interrupted = replace(
                previous.attempts[-1], disposition='software_failed',
                finished_utc=_now(), error_type='InterruptedOpening',
            )
            previous = replace(previous, attempts=previous.attempts[:-1] + (interrupted,))
    if previous.opened_after is not None:
        if earlier is None or earlier.admission != previous.opened_after:
            raise OpeningRefused('earlier sibling opening does not match the journal')
        if earlier.approved_sibling is not None and earlier.approved_sibling != admission:
            raise OpeningRefused('later panel approval differs from the journal')
        proof = _separation(store, directory, earlier, admission)
        if earlier.approved_sibling is None:
            store._write(directory, replace(earlier, separation=proof, approved_sibling=admission))
    attempt = Attempt(_now(), _software(), replay_evidence=replay_evidence)
    record = replace(previous, attempts=previous.attempts + (attempt,))
    store._write(directory, record)
    return record


def _checked_members(
    loaded: LoadedPanel, admission: Admission,
) -> tuple[MemberIdentity, ...]:
    members = tuple(loaded.members)
    if (
        len(members) != len(admission.member_allowlist)
        or frozenset(member.name for member in members) != admission.member_allowlist
        or any(
            type(member.byte_count) is not int or member.byte_count < 0
            or not _is_sha256(member.sha256)
            for member in members
        )
    ):
        raise ValueError('loader did not verify exactly the admitted member identities')
    return tuple(sorted(members, key=lambda member: member.name))


def _finish(
    store: OpeningStore, directory: int, record: OpeningRecord, disposition: str,
    error: Exception | None = None,
) -> OpeningRecord:
    attempt = replace(
        record.attempts[-1], disposition=disposition, finished_utc=_now(),
        error_type=type(error).__name__ if error is not None else None,
    )
    record = replace(record, attempts=record.attempts[:-1] + (attempt,))
    store._write(directory, record)
    return record


def open_panel(
    admission: Admission,
    frozen: FrozenInputs,
    store: OpeningStore,
    load: Callable[[Admission], LoadedPanel],
    *,
    replay: bool = False,
) -> OpeningRecord:
    '''Claim an admitted panel before reading and keep the result in the private journal.'''
    _require_approval(admission, frozen, store)
    with store._claim() as directory:
        record = _start(store, directory, admission, replay)
        try:
            loaded = load(admission)
            members = _checked_members(loaded, admission)
            if record.verified_members and members != record.verified_members:
                raise ValueError('verified member identity changed on replay')
            if loaded.frame.panel is not admission.panel:
                raise ValueError('loaded frame belongs to another panel')
            record = replace(record, verified_members=members)
            store._write(directory, record)
            result = preflight(loaded.frame, frozen)
            loaded.verify_unchanged()
            if result.coverage.published_pumas != judge.PUBLISHED_PUMAS:
                raise ValueError('published workplace frame does not match the frozen denominator')
            frame_sha256 = _fingerprint(tuple(sorted(loaded.frame.published_pumas)))
            if record.frame_sha256 is not None and frame_sha256 != record.frame_sha256:
                raise ValueError('published frame changed on replay')
        except (OSError, ValueError) as error:
            _finish(store, directory, record, 'input_failed', error)
            raise OpeningFailed('opening stopped on an input failure') from error
        except Exception as error:
            _finish(store, directory, record, 'software_failed', error)
            raise OpeningFailed('opening stopped on a software failure') from error

        record = replace(
            record, frame_sha256=frame_sha256, coverage=result.coverage,
            mapped_pumas=result.mapped_pumas, resolved_pumas=result.resolved_pumas,
        )
        store._write(directory, record)
        if (
            result.coverage.mapped_pumas < judge.MIN_COVERED_PUMAS
            or result.coverage.resolved_pumas < judge.MIN_COVERED_PUMAS
        ):
            return _finish(store, directory, record, 'below_floor')
        try:
            agreement = score(result, frozen)
        except Exception as error:
            _finish(store, directory, record, 'software_failed', error)
            raise OpeningFailed('opening stopped on a software failure') from error
        return _finish(store, directory, replace(record, score=agreement), 'scored')


def shared_coverage(industry: OpeningRecord, occupation: OpeningRecord) -> SharedCounts | None:
    '''Intersect restricted, verified preflight sets for both approved panels.'''
    first, second = industry.admission, occupation.admission
    if (
        first.panel is not Panel.INDUSTRY or second.panel is not Panel.OCCUPATION
        or not _approved_scope(first) or not _approved_scope(second)
        or industry.coverage is None or occupation.coverage is None
        or industry.frame_sha256 is None or industry.frame_sha256 != occupation.frame_sha256
        or not industry.verified_members
        or industry.verified_members != occupation.verified_members
    ):
        return None
    prior, later = (industry, occupation) if industry.opened_after is None else (
        occupation, industry
    )
    proof = prior.separation
    if (
        prior.approved_sibling != later.admission or later.opened_after != prior.admission
        or proof is None or not proof.isolated
        or not _separation_matches(proof, prior.admission)
        or proof.sibling_comparison_sha256 != later.admission.comparison_sha256
    ):
        return None
    return SharedCounts(
        len(industry.mapped_pumas & occupation.mapped_pumas),
        len(industry.resolved_pumas & occupation.resolved_pumas),
    )


_PUBLIC_LOSSES = frozenset({
    'place:missing_mapping', 'place:missing_native', 'place:mismatch',
    'category:missing_mapping', 'category:unsupported_mapping',
    'category:non_equivalent_collision', 'category:missing_candidate_feature',
    'category:missing_candidate_hierarchy', 'category:missing_reference_hierarchy',
    'prediction:missing_candidate', 'prediction:missing_reference',
    'prediction:nonfinite_candidate', 'prediction:nonfinite_reference',
})


def _public_coverage(coverage: Coverage) -> Coverage:
    states = {}
    for state, losses in coverage.losses_by_state.items():
        summary = {}
        for reason, count in losses.items():
            group = reason
            if reason not in _PUBLIC_LOSSES:
                prefix = reason.split(':', 1)[0]
                group = f'{prefix}:other_fallback' if prefix in {'category', 'place'} else 'other'
            summary[group] = summary.get(group, 0) + count
        states[state] = summary
    return replace(coverage, losses_by_state=states)


def _report(record: OpeningRecord) -> PanelReport:
    coverage = _public_coverage(record.coverage)
    agreement = None
    claim = (
        f'The comparison fell below the required coverage of {judge.MIN_COVERED_PUMAS} '
        f'of {judge.PUBLISHED_PUMAS} workplace PUMAs at one or both checks.'
    )
    if (result := record.score) is not None:
        agreement = AgreementSummary(
            result.candidate, result.reference, result.contrast,
            (result.replicate_min, result.replicate_max), result.replicate_positive,
            dict(result.pair_count_histogram), result.directional_advantage,
        )
        claim = (
            'The candidate has a directional advantage on the scored frame '
            'of this frozen comparison.'
            if result.directional_advantage else
            'The directional-advantage criterion was unmet on the scored frame '
            'of this frozen comparison.'
        )
        claim += (
            ' Pair precision uses a nominal criterion. The replicate range describes sensitivity '
            'on fixed comparison support. Pairs reuse categories. Workplace PUMAs can share '
            'geographic and input footprints, and the panels can include the same workers.'
        )
    return PanelReport(
        record.admission.panel, record.disposition, 'IPUMS USA', coverage, agreement, claim
    )


def publish_aggregates(store: OpeningStore, panel: Panel) -> PanelReport:
    '''Release only panel aggregates after documented separation and spend the opening.'''
    with store._claim() as directory:
        record = store._read(directory, panel)
        if (
            record is None or record.disclosed or record.disposition not in _COMPLETE
            or record.coverage is None
            or store.resolve_approval is None or store.resolve_approval(panel) != record.admission
        ):
            raise OpeningRefused('there is no completed undisclosed approved opening')
        sibling_panel = _sibling(panel)
        sibling = store._read(directory, sibling_panel)
        current_approval = store.resolve_approval(sibling_panel)
        if current_approval is not None:
            if (
                current_approval.panel is not sibling_panel
                or not _approved_scope(current_approval)
            ):
                raise OpeningRefused('sibling approval lies outside the approved judging scope')
            if sibling is not None and sibling.admission != current_approval:
                raise OpeningRefused('sibling approval differs from the journal')
        if record.opened_after is None:
            prior = record
            other = sibling.admission if sibling is not None else current_approval
        else:
            if sibling is None or sibling.admission != record.opened_after:
                raise OpeningRefused('earlier sibling opening does not match the journal')
            prior, other = sibling, record.admission
        proof = _separation(store, directory, prior, other)
        report = _report(record)
        if prior.admission.panel is panel:
            record = replace(record, separation=proof)
        elif prior.separation is None:
            store._write(directory, replace(prior, separation=proof))
        store._write(directory, replace(record, disclosed=True))
        return report
