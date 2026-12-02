"""Authorize and authenticate the synthetic staffing judge's five payloads."""

import hashlib
import json
import re
from collections.abc import Callable, Iterator, Mapping
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field, fields
from io import BytesIO
from types import MappingProxyType
from typing import BinaryIO, Protocol

PRODUCT_ID = '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79'
PAYLOAD_MEMBERS = ('report.json', 'targets_observed.parquet', 'target_support.parquet',
                   'target_units.parquet', 'replicate_estimates.parquet')


class StaffingRefused(ValueError):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class FrozenIdentity:
    feature_table: str
    candidate: str
    reference: str
    mapping: str
    common_support: str
    rules: str
    fit_approval: str


@dataclass(frozen=True)
class OpeningRequest:
    kind: str
    protocol_entry: str
    consumer_spec: str
    consumer_commit: str
    role: str
    product_id: str
    measure: str
    run_id: str
    members: frozenset[str]
    inventory_sha256: str
    frozen: FrozenIdentity


@dataclass(frozen=True)
class FixtureApproval:
    request: OpeningRequest
    member_pins: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self):
        object.__setattr__(self, 'member_pins', MappingProxyType(dict(self.member_pins)))


class EvidenceSource(Protocol):
    def open_member(self, name: str) -> BinaryIO: ...


class FixtureSource:
    def __init__(self, members: Mapping[str, bytes]):
        self._members = dict(members)

    def open_member(self, name: str) -> BinaryIO:
        return BytesIO(self._members[name])


@dataclass(frozen=True)
class VerifiedMember:
    size: int
    sha256: str


@dataclass(frozen=True)
class OpeningReceipt:
    request: OpeningRequest
    members: Mapping[str, VerifiedMember]


@dataclass(frozen=True)
class OpenedEvidence:
    members: Mapping[str, BinaryIO]
    receipt: OpeningReceipt


def _authorize(request: OpeningRequest, approval: FixtureApproval | None) -> FixtureApproval:
    if request.kind == 'r5' or request.run_id == 'stage9_acs_targets_20261126_r5':
        raise StaffingRefused('real_opening_disabled')
    if (approval is None or request != approval.request or request.kind != 'fixture'
            or request.run_id != 'staffing-fixture-v1' or request.role != 'judge_only'
            or request.product_id != PRODUCT_ID or request.measure != 'forward_share'
            or request.members != frozenset(PAYLOAD_MEMBERS)
            or not all((request.protocol_entry, request.consumer_spec, request.consumer_commit,
                        request.frozen.fit_approval))
            or not approval.member_pins.keys() <= request.members):
        raise StaffingRefused('opening_not_approved')
    for identity in fields(request.frozen):
        if identity.name != 'fit_approval':
            value = getattr(request.frozen, identity.name)
            if not isinstance(value, str) or not re.fullmatch('[0-9a-f]{64}', value):
                raise StaffingRefused('opening_not_approved')
    return approval


def _unique_keys(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise StaffingRefused('member_integrity')
        result[key] = value
    return result


def _read_inventory(source: EvidenceSource, pin: str) -> dict:
    try:
        with source.open_member('outputs.json') as stream:
            stream.seek(0)
            encoded = stream.read()
    except (OSError, KeyError) as exc:
        raise StaffingRefused('inventory_pin') from exc
    if hashlib.sha256(encoded).hexdigest() != pin:
        raise StaffingRefused('inventory_pin')
    try:
        inventory = json.loads(encoded, object_pairs_hook=_unique_keys)
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise StaffingRefused('member_integrity') from exc
    if not isinstance(inventory, dict):
        raise StaffingRefused('member_integrity')
    return inventory


@contextmanager
def open_staffing_evidence(
    request: OpeningRequest, approval: FixtureApproval | None, source: EvidenceSource,
    record_opening: Callable[[OpeningRequest], None],
) -> Iterator[OpenedEvidence]:
    approved = _authorize(request, approval)
    try:
        record_opening(request)
    except Exception as exc:
        raise StaffingRefused('opening_log_failed') from exc

    inventory = _read_inventory(source, request.inventory_sha256)
    streams = {}
    verified = {}
    with ExitStack() as stack:
        for name in PAYLOAD_MEMBERS:
            record = inventory.get(name)
            if not isinstance(record, dict) or type(record.get('size')) is not int:
                raise StaffingRefused('member_integrity')
            try:
                stream = stack.enter_context(source.open_member(name))
                stream.seek(0)
                digest = hashlib.sha256()
                size = 0
                while chunk := stream.read(1024 * 1024):
                    size += len(chunk)
                    digest.update(chunk)
                sha256 = digest.hexdigest()
                stream.seek(0)
            except (KeyError, ValueError, OSError) as exc:
                raise StaffingRefused('member_integrity') from exc
            if (size != record['size'] or sha256 != record.get('sha256')
                    or sha256 != approved.member_pins.get(name, sha256)):
                raise StaffingRefused('member_integrity')
            streams[name] = stream
            verified[name] = VerifiedMember(size, sha256)
        receipt = OpeningReceipt(request, MappingProxyType(verified))
        yield OpenedEvidence(MappingProxyType(streams), receipt)
