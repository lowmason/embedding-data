'''Offline commands for the New York DBE source pilot.'''

import argparse
import csv
import sys
from pathlib import Path

from embedding_data import dbe_pilot_source as source

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    intake = commands.add_parser('import-snapshot')
    intake.add_argument('snapshot_id')
    intake.add_argument('--data-dir', type=Path, required=True)
    intake.add_argument('--intake', type=Path, required=True)
    return parser


def _run(args: argparse.Namespace) -> str:
    pin = source.import_snapshot(args.data_dir, args.snapshot_id, args.intake)
    return f'snapshot_sha256={pin}'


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
