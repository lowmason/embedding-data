import hashlib
import json
from dataclasses import fields, replace

import pytest

from embedding_data.staffing_evidence import (
    FixtureApproval,
    FixtureSource,
    FrozenIdentity,
    OpeningRequest,
    StaffingRefused,
    open_staffing_evidence,
)

MEMBERS = ('report.json', 'targets_observed.parquet', 'target_support.parquet',
           'target_units.parquet', 'replicate_estimates.parquet')
PRODUCT = '52407c90b0462ad4ea53b53139303d9c13837cfc2402fc763787ae8e7b7bdf79'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def record(data):
    return {'size': len(data), 'sha256': digest(data)}


class TrackedSource:
    def __init__(self, data, inventory_offset=0):
        self.inventory_offset = inventory_offset
        self.source = FixtureSource(data)
        self.opened = []
        self.streams = []

    def open_member(self, name):
        self.opened.append(name)
        stream = self.source.open_member(name)
        if name == 'outputs.json':
            stream.seek(self.inventory_offset)
        self.streams.append(stream)
        return stream


@pytest.fixture
def bundle():
    data = {name: name.encode() for name in (*MEMBERS, 'unused.json')}
    data['outputs.json'] = json.dumps({k: record(v) for k, v in data.items()}).encode()
    identities = FrozenIdentity(
        **{f.name: digest(f.name.encode()) for f in fields(FrozenIdentity)})
    request = OpeningRequest(
        kind='fixture', protocol_entry='synthetic-protocol', consumer_spec='specs/fixture.md',
        consumer_commit='a' * 40, role='judge_only', product_id=PRODUCT, measure='forward_share',
        run_id='staffing-fixture-v1', members=frozenset(MEMBERS),
        inventory_sha256=digest(data['outputs.json']), frozen=identities)
    return data, request


@pytest.mark.parametrize('change', [
    'absent', 'kind', 'protocol_entry', 'consumer_spec', 'consumer_commit', 'role', 'product_id',
    'measure', 'run_id', 'members', 'inventory_sha256',
    *(f'frozen.{f.name}' for f in fields(FrozenIdentity)), 'r5', 'real_run',
])
def test_opening_refuses_before_any_evidence_access(bundle, change):
    data, request = bundle
    source = TrackedSource(data)
    approval = FixtureApproval(request)
    reason = 'opening_not_approved'
    if change == 'absent':
        approval = None
    elif change in ('r5', 'real_run'):
        request = (replace(request, kind='r5') if change == 'r5'
                   else replace(request, run_id='stage9_acs_targets_20261126_r5'))
        approval = FixtureApproval(request)
        reason = 'real_opening_disabled'
    elif change.startswith('frozen.'):
        identity = replace(request.frozen, **{change.split('.')[1]: 'b' * 64})
        request = replace(request, frozen=identity)
    else:
        value = frozenset(MEMBERS[1:]) if change == 'members' else 'different'
        request = replace(request, **{change: value})
    with pytest.raises(StaffingRefused) as exc:
        with open_staffing_evidence(request, approval, source, lambda _: pytest.fail('logged')):
            pytest.fail('opened')
    assert exc.value.reason == reason
    assert source.opened == []


def test_log_failure_precedes_inventory_access(bundle):
    data, request = bundle
    source = TrackedSource(data)

    def fail_log(_):
        raise OSError('log unavailable')

    with pytest.raises(StaffingRefused) as exc:
        with open_staffing_evidence(request, FixtureApproval(request), source, fail_log):
            pytest.fail('opened')
    assert exc.value.reason == 'opening_log_failed'
    assert source.opened == []


def test_detached_pin_is_checked_before_inventory_is_trusted(bundle):
    data, request = bundle
    data['outputs.json'] = b'invalid json'
    source = TrackedSource(data)
    with pytest.raises(StaffingRefused) as exc:
        with open_staffing_evidence(request, FixtureApproval(request), source, lambda _: None):
            pytest.fail('opened')
    assert exc.value.reason == 'inventory_pin'
    assert source.opened == ['outputs.json']
    assert source.streams[0].closed


@pytest.mark.parametrize('change', ['absent', 'duplicate', 'size', 'hash', 'pin', 'payload'])
def test_used_members_are_verified_before_exposure(bundle, change):
    data, request = bundle
    inventory = json.loads(data['outputs.json'])
    member = 'replicate_estimates.parquet'
    pins = {}
    if change == 'absent':
        del inventory[member]
    elif change == 'size':
        inventory[member]['size'] += 1
    elif change == 'hash':
        inventory[member]['sha256'] = 'a' * 64
    elif change == 'pin':
        pins[member] = 'b' * 64
    elif change == 'payload':
        data[member] = b'x' * len(data[member])
    encoded = json.dumps(inventory)
    if change == 'duplicate':
        encoded = '{"replicate_estimates.parquet": {}, ' + encoded[1:]
    data['outputs.json'] = encoded.encode()
    request = replace(request, inventory_sha256=digest(data['outputs.json']))
    source = TrackedSource(data)
    with pytest.raises(StaffingRefused) as exc:
        with open_staffing_evidence(request, FixtureApproval(request, pins), source, lambda _: 0):
            pytest.fail('exposed unauthenticated bytes')
    assert exc.value.reason == 'member_integrity'
    assert all(stream.closed for stream in source.streams)


def test_authenticated_fixture_yields_verified_bytes(bundle):
    data, request = bundle
    source = TrackedSource(data)
    approval = FixtureApproval(request, {'report.json': digest(data['report.json'])})

    def log(actual):
        assert actual == request
        source.opened.append('log')

    with open_staffing_evidence(request, approval, source, log) as evidence:
        assert source.opened[:2] == ['log', 'outputs.json']
        assert sorted(source.opened[2:]) == sorted(MEMBERS)
        assert evidence.receipt.request == request
        assert set(evidence.members) == set(evidence.receipt.members) == set(MEMBERS)
        for name in MEMBERS:
            assert evidence.members[name].read() == data[name]
            assert evidence.receipt.members[name].size == len(data[name])
            assert evidence.receipt.members[name].sha256 == digest(data[name])
    assert all(stream.closed for stream in source.streams)


def test_prepositioned_inventory_verifies_from_start(bundle):
    data, request = bundle
    source = TrackedSource(data, inventory_offset=1)
    approval = FixtureApproval(request)
    with open_staffing_evidence(request, approval, source, lambda _: None) as opened:
        assert opened.receipt.request == request


def test_prepositioned_inventory_refuses_suffix_only_pin(bundle):
    data, request = bundle
    data['outputs.json'] = b'x' + data['outputs.json']
    source = TrackedSource(data, inventory_offset=1)
    with pytest.raises(StaffingRefused) as exc:
        with open_staffing_evidence(request, FixtureApproval(request), source, lambda _: None):
            pytest.fail('accepted a suffix-only pin')
    assert exc.value.reason == 'inventory_pin'
    assert source.opened == ['outputs.json']
