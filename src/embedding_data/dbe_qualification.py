'''Offline entry point for the synthetic Arizona DBE pilot.'''

import argparse
import sys
from pathlib import Path

from embedding_data.dbe_pilot_source import PilotError
from embedding_data.dbe_qualification_source import import_snapshot

def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    import_command = commands.add_parser('import-snapshot')
    import_command.add_argument('snapshot_id')
    import_command.add_argument('--data-dir', type=Path, required=True)
    import_command.add_argument('--intake', type=Path, required=True)
    return parser


def _run(args: argparse.Namespace) -> str:
    pin = import_snapshot(args.data_dir, args.snapshot_id, args.intake)
    return f'snapshot_sha256={pin}'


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
