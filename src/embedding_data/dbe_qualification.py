'''Offline entry point for the synthetic Arizona DBE pilot.'''

import argparse
import sys
from dataclasses import asdict
from pathlib import Path

from embedding_data import dbe_pilot_review as review
from embedding_data import dbe_qualification_measure as measure
from embedding_data import dbe_qualification_review as qualification_review
from embedding_data.dbe_pilot_source import PilotError, write_jsonl
from embedding_data.dbe_qualification_source import import_snapshot, load_snapshot

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    import_command = commands.add_parser('import-snapshot')
    import_command.add_argument('snapshot_id')
    import_command.add_argument('--data-dir', type=Path, required=True)
    import_command.add_argument('--intake', type=Path, required=True)
    prepare = commands.add_parser('prepare')
    second = commands.add_parser('assign-second')
    freeze = commands.add_parser('freeze')
    copy = commands.add_parser('copy-review')
    for command in (prepare, second, freeze, copy):
        command.add_argument('review_id')
        command.add_argument('--data-dir', type=Path, required=True)
    prepare.add_argument('--snapshot-id', required=True)
    prepare.add_argument('--snapshot-sha256', required=True)
    prepare.add_argument('--link-evidence', type=Path)
    for command in (second, freeze):
        command.add_argument('--prepare-sha256', required=True)
    second.add_argument('--primary', type=Path, required=True)
    second.add_argument('--adjudication', type=Path)
    second.add_argument('--out', type=Path, required=True)
    freeze.add_argument('--review-inputs', type=Path, required=True)
    copy.add_argument('--review-sha256', required=True)
    copy.add_argument('--references', type=Path, required=True)
    copy.add_argument('--references-sha256', required=True)
    copy.add_argument('--out', type=Path, required=True)
    measurement = commands.add_parser('measure')
    verify = commands.add_parser('verify')
    for command in (measurement, verify):
        command.add_argument('run_id')
        command.add_argument('--data-dir', type=Path, required=True)
    measurement.add_argument('--run-inputs', type=Path, required=True)
    verify.add_argument('--outputs-sha256', required=True)
    return parser


def _run(args: argparse.Namespace) -> str:
    if args.command == 'import-snapshot':
        pin = import_snapshot(args.data_dir, args.snapshot_id, args.intake)
        return f'snapshot_sha256={pin}'
    if args.command == 'measure':
        pin = measure.measure(args.data_dir, args.run_id, args.run_inputs)
        return f'outputs_sha256={pin}'
    if args.command == 'verify':
        measure.verify(args.data_dir, args.run_id, args.outputs_sha256)
        return 'equal'
    work = qualification_review.work_directory(args.data_dir, args.review_id)
    if args.command == 'prepare':
        snapshot = load_snapshot(args.data_dir, args.snapshot_id, args.snapshot_sha256)
        pin = qualification_review.prepare_review(
            snapshot, args.snapshot_sha256, work, args.link_evidence,
        )
        return f'prepare_sha256={pin}'
    if args.command == 'copy-review':
        hits = measure.copy_queue(
            args.data_dir, args.review_id, args.review_sha256,
            args.references, args.references_sha256,
        )
        frozen = review.load_frozen(work, args.review_sha256)
        items = review.load_prepared(work, frozen.receipt['prepare_sha256']).items
        write_jsonl(args.out, ({**asdict(hit), 'description': items[hit.item_id]} for hit in hits))
        args.out.chmod(0o600)
        return f'hits={len(hits)}'
    _, prepared = qualification_review.load_bound_preparation(
        args.data_dir, work, args.prepare_sha256,
    )
    if args.command == 'assign-second':
        queue = review.second_queue(work, args.prepare_sha256, args.primary, args.adjudication)
        review.write_packet(args.out, prepared.items, queue)
        args.out.chmod(0o600)
        return f'items={len(queue)}'
    pin = qualification_review.freeze_review(work, args.prepare_sha256, args.review_inputs)
    return f'review_sha256={pin}'


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        print(_run(args))
    except PilotError as error:
        print(f'DBE qualification {args.command} refused: {error}', file=sys.stderr)
        return 2
    except (OSError, ValueError, KeyError, TypeError):
        print(f'DBE qualification {args.command} refused: invalid artifact', file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
