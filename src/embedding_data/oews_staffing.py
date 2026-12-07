'''Offline CLI for national OEWS staffing diagnostics.'''

import argparse
import json
import sys
from pathlib import Path

import polars as pl

from embedding_data import manifest
from embedding_data.oews_staffing_bundle import ReplayMismatch, build, compare_runs, verify_bundle

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('build', 'verify', 'compare-runs'):
        cmd = commands.add_parser(name)
        cmd.add_argument('--data-dir', required=True, type=Path)
        if name == 'compare-runs':
            cmd.add_argument('left_id')
            cmd.add_argument('right_id')
            options = ['left-sha256', 'right-sha256']
        else:
            cmd.add_argument('run_id')
            options = (
                ['release-sha256', 'codes-run', 'codes-outputs-sha256']
                if name == 'build'
                else ['outputs-sha256']
            )
        for option in options:
            cmd.add_argument('--' + option, required=True)
    args = vars(parser.parse_args(argv))
    command = args.pop('command')
    try:
        if command == 'build':
            directory = build(**args)
            result = {
                'directory': str(directory),
                'outputs_sha256': manifest.sha256_file(directory / 'outputs.json'),
            }
        elif command == 'verify':
            result = verify_bundle(**args)
        else:
            result = compare_runs(**args)
        print(json.dumps(result, sort_keys=True))
        return int(result.get('equal') is False)
    except ReplayMismatch as error:
        print(str(error), file=sys.stderr)
        return 1
    except (ValueError, OSError, KeyError, TypeError, pl.exceptions.PolarsError) as error:
        print(str(error), file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
