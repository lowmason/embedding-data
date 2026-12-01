'''Authenticate selected aggregate fixtures and independently pinned prediction packages.'''

import re
import stat
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path

from embedding_data.acs_mapping_inputs import _read_json
from embedding_data.acs_mapping_io import safe_path
from embedding_data.manifest import sha256_file

REQUIRED_MEMBERS = (
    'report.json',
    'targets_observed.parquet',
    'target_support.parquet',
    'target_units.parquet',
    'replicate_estimates.parquet',
)


class FlowRefused(ValueError):
    '''A fixed, publishable reason for withholding a result.'''

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class EvidenceSelection:
    data_root: Path
    run_id: str
    outputs_sha256: str
    member_pins: Mapping[str, str]


type FileIdentity = tuple[int, int, int, int, int]


def _identity(path: Path, reason: str) -> FileIdentity:
    try:
        safe_path(path)
        info = path.lstat()
    except (OSError, ValueError):
        raise FlowRefused(reason) from None
    if not stat.S_ISREG(info.st_mode):
        raise FlowRefused(reason)
    return info.st_dev, info.st_ino, info.st_size, info.st_ctime_ns, info.st_mtime_ns


@dataclass(frozen=True)
class AuthenticatedFiles:
    manifest: dict
    records: dict[str, dict]
    paths: dict[str, Path]
    _identities: dict[Path, FileIdentity] = field(repr=False)

    def recheck(self) -> None:
        '''Recheck all selected members and their manifest after parsing or before publication.'''
        for path, initial in self._identities.items():
            if _identity(path, 'member_identity') != initial:
                raise FlowRefused('member_identity')


@dataclass(frozen=True)
class AuthenticatedEvidence:
    run_id: str
    files: AuthenticatedFiles


def require_fixture_run(run_id: str) -> None:
    if not isinstance(run_id, str) or not re.fullmatch(r'fixture-[A-Za-z0-9_-]+', run_id):
        raise FlowRefused('admission_pending')


def _digest(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r'[a-f0-9]{64}', value) is not None


def _nonnegative_integer(value: object) -> bool:
    return type(value) is int and value >= 0


def _verify_file(path: Path, digest: str, reason: str, size: int | None = None) -> FileIdentity:
    before = _identity(path, reason)
    if size is not None and before[2] != size:
        raise FlowRefused(reason)
    try:
        actual = sha256_file(path)
    except OSError:
        raise FlowRefused(reason) from None
    if actual != digest or _identity(path, reason) != before:
        raise FlowRefused(reason)
    return before


def _selected_records(manifest: dict, members: tuple[str, ...],
                      inventory_key: str | None) -> dict[str, dict]:
    inventory = manifest if inventory_key is None else manifest.get(inventory_key)
    if not isinstance(inventory, dict):
        raise FlowRefused('inventory')
    # The Stage 9 producer inventories other outputs. Packages declare exactly their inputs.
    if inventory_key is not None and set(inventory) != set(members):
        raise FlowRefused('inventory')
    records = {}
    for name in members:
        entry = inventory.get(name)
        needs_rows = inventory_key is None and name.endswith('.parquet')
        if (not isinstance(entry, dict) or not _nonnegative_integer(entry.get('size'))
                or not _digest(entry.get('sha256'))
                or (needs_rows and not _nonnegative_integer(entry.get('rows')))):
            raise FlowRefused('inventory')
        records[name] = entry
    return records


def authenticate_files(directory: Path, manifest_name: str, detached_sha256: str,
                       members: tuple[str, ...], *, inventory_key: str | None = None,
                       member_pins: Mapping[str, str] | None = None) -> AuthenticatedFiles:
    '''Hash the detached manifest before parsing it, then hash only the named members.'''
    names = (manifest_name, *members)
    if (any(not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]*', name)
            for name in names) or len(set(names)) != len(names)):
        raise FlowRefused('inventory')
    if not _digest(detached_sha256):
        raise FlowRefused('detached_pin')
    manifest_path = directory / manifest_name
    initial = _verify_file(manifest_path, detached_sha256, 'detached_pin')
    try:
        manifest = _read_json(manifest_path)
    except (OSError, ValueError, RecursionError):
        raise FlowRefused('inventory') from None
    if _identity(manifest_path, 'member_identity') != initial:
        raise FlowRefused('member_identity')

    records = _selected_records(manifest, members, inventory_key)
    if member_pins is not None and (not isinstance(member_pins, Mapping) or any(
        name not in records or records[name]['sha256'] != pin for name, pin in member_pins.items()
    )):
        raise FlowRefused('member_identity')
    paths = {name: directory / name for name in members}
    identities = {manifest_path: initial}
    for name, entry in records.items():
        path = paths[name]
        identities[path] = _verify_file(path, entry['sha256'], 'member_identity', entry['size'])

    files = AuthenticatedFiles(manifest, records, paths, identities)
    files.recheck()
    return files


def authenticate_evidence(selection: EvidenceSelection) -> AuthenticatedEvidence:
    require_fixture_run(selection.run_id)
    directory = selection.data_root / 'derived/acs/targets' / selection.run_id
    files = authenticate_files(directory, 'outputs.json', selection.outputs_sha256,
                               REQUIRED_MEMBERS, member_pins=selection.member_pins)
    return AuthenticatedEvidence(selection.run_id, files)
