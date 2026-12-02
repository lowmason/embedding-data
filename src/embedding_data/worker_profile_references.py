'''Freeze and verify the five IPUMS CPS public pages used for Stage 12 earnings rules.'''

import argparse
import fcntl
import hashlib
import json
import re
from dataclasses import asdict, dataclass, replace
from datetime import UTC, datetime
from html.parser import HTMLParser
from importlib.metadata import version
from pathlib import Path

import httpx

from embedding_data import cps_flow_references, manifest, target_io
from embedding_data.acs_wage_inputs import read_json
from embedding_data.cps_flow_inputs import PIN, RUN_ID

SNAPSHOT_ROOT = 'raw/references/stage12-cps-earnings'
VERSION = 'stage12-cps-earnings-v1'
REGISTRATION = '.registration.json'


@dataclass(frozen=True)
class Page:
    url: str
    # Stable rule identifiers and normalized text locators in the visible original.
    rules: dict[str, str]


BASE = 'https://cps.ipums.org/'
REGISTRY = {
    'earner_study': Page(BASE + 'cps/outgoing_rotation_notes.shtml', {
        'outgoing_months': 'month-in-sample 4 or 8',
        'earner_weight': 'Researchers should use the earnings weight EARNWT',
        'positive_weight_universe': (
            'employed persons in outgoing rotation groups age 16 and older'),
    }),
    'hourly_topcodes': Page(BASE + 'cps/hourly_earnings_topcodes.shtml', {
        'common_ceiling': ('IPUMS recommends using the lowest topcode value from HOURWAGE2 '
                           'across all months being analyzed'),
        'monthly_cap': ('identified by taking the maximum of HOURWAGE2 values, '
                        'excluding NIU records'),
    }),
    'hourwage2': Page(BASE + 'cps-action/variables/hourwage2', {
        'hourly_rounded': 'Hourly wage (rounded)', 'hourly_niu': '999.99 = N.I.U.',
        'paid_hourly': 'for those workers paid an hourly wage (and coded as "2" in PAIDHOUR)',
    }),
    'earnweek2': Page(BASE + 'cps-action/variables/EARNWEEK2', {
        'weekly_rounded': 'Weekly earnings (rounded)', 'weekly_niu': '999999.99 = N.I.U.',
        'weekly_reference': 'usually earned per week at their current job, before deductions',
    }),
    'uhrswork1': Page(BASE + 'cps-action/variables/UHRSWORK1', {
        'usual_main_job_hours': 'Hours usually worked per week at main job',
        'maximum_hours_band': '99 = 99 hours per week or more',
        'hours_vary_or_niu': ('1994-onward basic monthly and ASEC: 999 = NIU '
                              '(Not in universe), 997 = Hours vary'),
    }),
}


class _VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = False

    def handle_starttag(self, tag, attrs):
        if tag in ('br', 'p', 'div', 'li', 'td', 'th', 'h1', 'h2', 'h3'):
            self.parts.append(' ')
        if tag in ('script', 'style', 'head'):
            self.hidden = True

    def handle_endtag(self, tag):
        if tag in ('script', 'style', 'head'):
            self.hidden = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def _affirmed(text, locator):
    # Bare code/label rows have no verb. A directly negated occurrence cannot serve as
    # documentary support, even if the same text occurs affirmatively elsewhere.
    negation = r'(?P<negated>\b(?:not|never|no longer) (?:use (?:the )?)?)?'
    pattern = negation + rf'(?<!\w){re.escape(locator)}(?!\w)'
    matches = list(re.finditer(pattern, text, flags=re.IGNORECASE))
    return bool(matches) and not any(match['negated'] for match in matches)


def _rules(file: Path, page: Page) -> list[dict]:
    parser = _VisibleText()
    parser.feed(file.read_text(encoding='utf-8'))
    parser.close()
    text = ' '.join(''.join(parser.parts).split())
    if not all(_affirmed(text, locator) for locator in page.rules.values()):
        raise ValueError('earnings reference interpretation differs')
    return [{'rule': rule, 'locator': locator} for rule, locator in page.rules.items()]


def _directory(data_dir, reference_id):
    if not isinstance(reference_id, str) or not RUN_ID.fullmatch(reference_id):
        raise ValueError('unsafe earnings reference ID')
    return target_io.relative_file(data_dir, f'{SNAPSHOT_ROOT}/{reference_id}')


def _citation(entry):
    return json.loads(json.dumps(asdict(entry)))


def _record(directory, kind, citation):
    page = REGISTRY[kind]
    return {'citation': citation, 'rules': _rules(directory / (kind + '.html'), page)}


def _validate_entries(directory, final, manifest_file, entries, *, registering):
    names = {kind + '.html' for kind in REGISTRY} | {'receipt.json'}
    expected_names = names | {REGISTRATION} if registering else names
    if {p.name for p in directory.iterdir()} != expected_names or set(entries) != names:
        raise ValueError('earnings snapshot inventory differs')
    for name, entry in entries.items():
        file = target_io.relative_file(directory, name)
        path = (final / name).relative_to(manifest_file.parent).as_posix()
        if (entry.path != path or file.stat().st_size != entry.size
                or manifest.sha256_file(file) != entry.sha256
                or datetime.fromisoformat(entry.retrieved_at).utcoffset() is None):
            raise ValueError('earnings reference provenance differs')
    receipt = entries['receipt.json']
    if receipt.client != 'embedding-data' or receipt.source_url is not None or receipt.proxies:
        raise ValueError('earnings receipt provenance differs')
    originals = {}
    for kind, page in REGISTRY.items():
        entry = entries[kind + '.html']
        if entry.source_url != page.url or entry.client != 'httpx' or entry.proxies:
            raise ValueError('earnings original provenance differs')
        originals[kind] = _record(directory, kind, _citation(entry))
    expected = {'version': VERSION, 'reference_id': final.name, 'originals': originals}
    if read_json(directory / 'receipt.json') != expected:
        raise ValueError('earnings receipt contents differ')
    return expected


def verify(data_dir: Path, reference_id: str, pin: str) -> dict:
    '''Check the detached pin, the generated receipt, its five originals and their meaning.'''
    directory = _directory(data_dir, reference_id)
    partial = target_io.relative_file(data_dir, f'{SNAPSHOT_ROOT}/{reference_id}.part')
    file = target_io.relative_file(directory, 'receipt.json')
    if (partial.exists() or (directory / REGISTRATION).exists() or not file.is_file()
            or not isinstance(pin, str) or not PIN.fullmatch(pin)
            or manifest.sha256_file(file) != pin):
        raise ValueError('incomplete or unpinned earnings snapshot')
    manifest_file = target_io.relative_file(data_dir, 'raw/manifest.jsonl')
    entries = {name: manifest.recorded_entry_for(manifest_file, directory / name)
               for name in ['receipt.json', *(kind + '.html' for kind in REGISTRY)]}
    return _validate_entries(directory, directory, manifest_file, entries, registering=False)


def _remaining_entries(log, baseline, entries, *, published):
    '''Check the sealed pre-append bytes and finish only a proven prefix of the next row.'''
    log.seek(0)
    prefix = log.read(baseline['size'])
    if (len(prefix) != baseline['size']
            or hashlib.sha256(prefix).hexdigest() != baseline['sha256']):
        raise ValueError('manifest prefix differs from registration')
    # manifest.append_entries serializes dataclass fields in definition order, one JSON
    # object and newline per entry. Never infer an interrupted record from parsed JSON.
    rows = [(json.dumps(asdict(entry)) + '\n').encode() for entry in entries]
    expected = b''.join(rows)
    tail = log.read(len(expected) + 1)
    if not expected.startswith(tail) or (tail and not published):
        raise ValueError('manifest tail differs from registration')
    complete = tail.count(b'\n')
    if tail and not tail.endswith(b'\n'):
        fragment = tail.rsplit(b'\n', 1)[-1]
        log.write(rows[complete][len(fragment):])
        log.flush()
        complete += 1
    return entries[complete:]


def _finish_registration(data_dir, directory, final, manifest_file):
    # The sealed journal moves with the bytes. Only a verified complete acquisition can
    # resume here, before or after rename, including after an interrupted manifest append.
    journal = target_io.relative_file(directory, REGISTRATION)
    with journal.open('rb') as stream:
        fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        state = read_json(journal)
        entries = {}
        for name, item in state['entries'].items():
            entries[name] = manifest.ManifestEntry(**{
                **item, 'samples': tuple(item['samples']), 'proxies': tuple(item['proxies'])})
        _validate_entries(directory, final, manifest_file, entries, registering=True)
        with manifest_file.open('a+b') as log:
            fcntl.flock(log.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            missing = _remaining_entries(log, state['baseline'], list(entries.values()),
                                         published=directory == final)
            if directory != final:
                if final.exists() or final.is_symlink():
                    raise ValueError('occupied reference destination')
                directory.rename(final)
            manifest.append_entries(manifest_file, missing)
        (final / REGISTRATION).unlink()
    pin = entries['receipt.json'].sha256
    verify(data_dir, final.name, pin)
    return pin


def acquire(data_dir: Path, reference_id: str, *, transport: httpx.BaseTransport | None = None
            ) -> str:
    '''Retrieve only registered URLs. An interrupted acquisition retains its exclusive .part.'''
    directory = _directory(data_dir, reference_id)
    manifest_file = target_io.relative_file(data_dir, 'raw/manifest.jsonl')
    partial = target_io.relative_file(data_dir, f'{SNAPSHOT_ROOT}/{reference_id}.part')
    for candidate in (partial, directory):
        if target_io.relative_file(candidate, REGISTRATION).is_file():
            return _finish_registration(data_dir, candidate, directory, manifest_file)
    if directory.exists():
        file = target_io.relative_file(directory, 'receipt.json')
        pin = manifest.sha256_file(file)
        verify(data_dir, reference_id, pin)
        return pin
    final, staging = target_io.stage(directory.parent, reference_id, data_dir)
    entries = []
    originals = {}

    def entry_for_publication(file, **provenance):
        entry = manifest.describe_file(file, staging, retrieved_at=datetime.now(UTC), **provenance)
        path = (final / file.name).relative_to(manifest_file.parent).as_posix()
        return replace(entry, path=path)

    with cps_flow_references.make_client(transport) as client:
        for kind, page in REGISTRY.items():
            file = staging / (kind + '.html')
            cps_flow_references._download(client, page, file)
            entry = entry_for_publication(file, source_url=page.url, client='httpx',
                                          client_version=version('httpx'))
            originals[kind] = _record(staging, kind, _citation(entry))
            entries.append(entry)
    receipt = staging / 'receipt.json'
    target_io.write_json(receipt, {'version': VERSION, 'reference_id': reference_id,
                                  'originals': originals})
    entries.append(entry_for_publication(receipt, client='embedding-data',
                                         client_version=version('embedding-data')))
    # Prepare the transaction only after every download and documentary check passes.
    manifest.check_appendable(manifest_file, entries)
    preparing = staging / (REGISTRATION + '.part')
    prior = manifest_file.read_bytes() if manifest_file.exists() else b''
    if prior and not prior.endswith(b'\n'):
        raise ValueError('manifest has an incomplete preexisting row')
    baseline = {'size': len(prior), 'sha256': hashlib.sha256(prior).hexdigest()}
    records = {Path(entry.path).name: _citation(entry) for entry in entries}
    target_io.write_json(preparing, {'baseline': baseline, 'entries': records})
    preparing.rename(staging / REGISTRATION)
    return _finish_registration(data_dir, staging, final, manifest_file)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['acquire'])
    parser.add_argument('reference_id')
    parser.add_argument('--data-dir', required=True, type=Path)
    args = parser.parse_args()
    print(acquire(args.data_dir, args.reference_id))


if __name__ == '__main__':
    main()
