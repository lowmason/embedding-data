'''Offline commands for the New York DBE source pilot.'''

import argparse
import csv
import re
import sys
from dataclasses import asdict
from pathlib import Path

from embedding_data import dbe_pilot_measure as measurement
from embedding_data import dbe_pilot_review as review
from embedding_data import dbe_pilot_source as source
from embedding_data import target_io

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    intake = commands.add_parser('import-snapshot')
    intake.add_argument('snapshot_id')
    intake.add_argument('--data-dir', type=Path, required=True)
    intake.add_argument('--intake', type=Path, required=True)
    prepare = commands.add_parser('prepare')
    prepare.add_argument('review_id')
    prepare.add_argument('--data-dir', type=Path, required=True)
    prepare.add_argument('--snapshot-id', required=True)
    prepare.add_argument('--snapshot-sha256', required=True)
    prepare.add_argument('--link-evidence', type=Path)
    second = commands.add_parser('assign-second')
    second.add_argument('review_id')
    second.add_argument('--data-dir', type=Path, required=True)
    second.add_argument('--prepare-sha256', required=True)
    second.add_argument('--primary', type=Path, required=True)
    second.add_argument('--adjudication', type=Path)
    second.add_argument('--out', type=Path, required=True)
    freeze = commands.add_parser('freeze')
    freeze.add_argument('review_id')
    freeze.add_argument('--data-dir', type=Path, required=True)
    freeze.add_argument('--prepare-sha256', required=True)
    freeze.add_argument('--review-inputs', type=Path, required=True)
    copies = commands.add_parser('copy-review')
    copies.add_argument('review_id')
    copies.add_argument('--data-dir', type=Path, required=True)
    copies.add_argument('--review-sha256', required=True)
    copies.add_argument('--references', type=Path, required=True)
    copies.add_argument('--references-sha256', required=True)
    copies.add_argument('--out', type=Path, required=True)
    measure = commands.add_parser('measure')
    measure.add_argument('run_id')
    measure.add_argument('--data-dir', type=Path, required=True)
    measure.add_argument('--run-inputs', type=Path, required=True)
    verify = commands.add_parser('verify')
    verify.add_argument('run_id')
    verify.add_argument('--data-dir', type=Path, required=True)
    verify.add_argument('--outputs-sha256', required=True)
    return parser


def _work_dir(data_dir: Path, review_id: str) -> Path:
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*', review_id):
        raise source.PilotError('invalid review ID')
    return target_io.relative_file(data_dir, f'derived/ny_dbe/pilot-work/{review_id}')


def _run(args: argparse.Namespace) -> str:
    if args.command == 'import-snapshot':
        pin = source.import_snapshot(args.data_dir, args.snapshot_id, args.intake)
        return f'snapshot_sha256={pin}'
    if args.command == 'measure':
        pin = measurement.measure(args.data_dir, args.run_id, args.run_inputs)
        return f'outputs_sha256={pin}'
    if args.command == 'verify':
        measurement.verify(args.data_dir, args.run_id, args.outputs_sha256)
        return 'equal'
    work = _work_dir(args.data_dir, args.review_id)
    if args.command == 'prepare':
        snapshot = source.load_snapshot(args.data_dir, args.snapshot_id, args.snapshot_sha256)
        pin = review.prepare_review(snapshot, work, args.link_evidence)
        return f'prepare_sha256={pin}'
    if args.command == 'assign-second':
        queue = review.second_queue(work, args.prepare_sha256, args.primary, args.adjudication)
        prepared = review.load_prepared(work, args.prepare_sha256)
        review.write_packet(args.out, prepared.items, queue)
        return f'items={len(queue)}'
    if args.command == 'freeze':
        pin = review.freeze_review(work, args.prepare_sha256, args.review_inputs)
        return f'review_sha256={pin}'
    frozen = review.load_frozen(work, args.review_sha256)
    prepared = review.load_prepared(work, frozen.receipt['prepare_sha256'])
    references = measurement.select_references(
        args.data_dir,
        args.references,
        args.references_sha256,
    )
    hits = measurement.copy_review_queue(prepared, frozen, references)
    source.write_jsonl(
        args.out, ({**asdict(hit), 'description': prepared.items[hit.item_id]} for hit in hits)
    )
    return f'hits={len(hits)}'


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        print(_run(args))
    except source.PilotError as error:
        print(f'DBE pilot {args.command} refused: {error}', file=sys.stderr)
        return 2
    except OSError, ValueError, TypeError, KeyError, csv.Error:
        print(
            f'DBE pilot {args.command} refused: invalid or unavailable artifact',
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
