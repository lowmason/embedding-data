'''Freeze and verify the five IPUMS CPS public pages used for Stage 12 earnings rules.'''

import argparse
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


@dataclass(frozen=True)
class Page:
    url: str
    # Stable rule identifiers and normalized text locators in the visible original.
    rules: dict[str, str]


BASE = 'https://cps.ipums.org/'
REGISTRY = {
    'earner_study': Page(BASE + 'cps/outgoing_rotation_notes.shtml', {
        'outgoing_months': 'month-in-sample 4 or 8',
        'earner_weight': 'use the earnings weight EARNWT',
        'positive_weight_universe': (
            'employed persons in outgoing rotation groups age 16 and older'),
    }),
    'hourly_topcodes': Page(BASE + 'cps/hourly_earnings_topcodes.shtml', {
        'common_ceiling': 'lowest topcode value from HOURWAGE2 across all months being analyzed',
        'monthly_cap': 'taking the maximum of HOURWAGE2 values, excluding NIU records',
    }),
    'hourwage2': Page(BASE + 'cps-action/variables/hourwage2', {
        'hourly_rounded': 'Hourly wage (rounded)', 'hourly_niu': '999.99 = N.I.U.',
        'paid_hourly': 'paid an hourly wage (and coded as "2" in PAIDHOUR)',
    }),
    'earnweek2': Page(BASE + 'cps-action/variables/EARNWEEK2', {
        'weekly_rounded': 'Weekly earnings (rounded)', 'weekly_niu': '999999.99 = N.I.U.',
        'weekly_reference': 'per week at their current job, before deductions',
    }),
    'uhrswork1': Page(BASE + 'cps-action/variables/UHRSWORK1', {
        'usual_main_job_hours': 'Hours usually worked per week at main job',
        'maximum_hours_band': '99 = 99 hours per week or more',
        'hours_vary_or_niu': '999 = NIU (Not in universe), 997 = Hours vary',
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


def _rules(file: Path, page: Page) -> list[dict]:
    parser = _VisibleText()
    parser.feed(file.read_text(encoding='utf-8'))
    parser.close()
    text = ' '.join(''.join(parser.parts).split())
    if any(not re.search(rf'(?<!\w){re.escape(locator)}(?!\w)', text, flags=re.IGNORECASE)
           for locator in page.rules.values()):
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


def verify(data_dir: Path, reference_id: str, pin: str) -> dict:
    '''Check the detached pin, the generated receipt, its five originals and their meaning.'''
    directory = _directory(data_dir, reference_id)
    partial = target_io.relative_file(data_dir, f'{SNAPSHOT_ROOT}/{reference_id}.part')
    file = target_io.relative_file(directory, 'receipt.json')
    if (partial.exists() or not file.is_file() or not isinstance(pin, str)
            or not PIN.fullmatch(pin) or manifest.sha256_file(file) != pin):
        raise ValueError('incomplete or unpinned earnings snapshot')
    manifest_file = target_io.relative_file(data_dir, 'raw/manifest.jsonl')
    entry = manifest.entry_for(manifest_file, file)
    if entry.client != 'embedding-data' or entry.source_url is not None or entry.proxies:
        raise ValueError('earnings receipt provenance differs')
    names = {kind + '.html' for kind in REGISTRY} | {'receipt.json'}
    if {p.name for p in directory.iterdir()} != names:
        raise ValueError('earnings snapshot inventory differs')
    originals = {}
    for kind, page in REGISTRY.items():
        original = target_io.relative_file(directory, kind + '.html')
        entry = manifest.entry_for(manifest_file, original)
        if (entry.source_url != page.url or entry.client != 'httpx' or entry.proxies
                or datetime.fromisoformat(entry.retrieved_at).utcoffset() is None):
            raise ValueError('earnings original provenance differs')
        originals[kind] = _record(directory, kind, _citation(entry))
    expected = {'version': VERSION, 'reference_id': reference_id, 'originals': originals}
    if read_json(file) != expected:
        raise ValueError('earnings receipt contents differ')
    return expected


def acquire(data_dir: Path, reference_id: str, *, transport: httpx.BaseTransport | None = None
            ) -> str:
    '''Retrieve only registered URLs. An interrupted acquisition retains its exclusive .part.'''
    directory = _directory(data_dir, reference_id)
    manifest_file = target_io.relative_file(data_dir, 'raw/manifest.jsonl')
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
    manifest.append_entries(manifest_file, entries)
    staging.rename(final)
    pin = entries[-1].sha256
    verify(data_dir, reference_id, pin)
    return pin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['acquire'])
    parser.add_argument('reference_id')
    parser.add_argument('--data-dir', required=True, type=Path)
    args = parser.parse_args()
    print(acquire(args.data_dir, args.reference_id))


if __name__ == '__main__':
    main()
