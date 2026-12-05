'''Offline control and immutable publication commands for Stage 13.'''

import argparse
import json
from pathlib import Path

from embedding_data import stage13_bundle as bundle

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    for name in ('calibrate', 'select', 'build', 'verify'):
        command = commands.add_parser(name)
        command.add_argument('--data-dir', required=True, type=Path)
        if name in ('build', 'verify'):
            command.add_argument('run_id')
        if name != 'verify':
            command.add_argument('--selection', dest='selection_file', required=True, type=Path)
            command.add_argument('--control-dir', dest='controls', required=True, type=Path)
        if name == 'select':
            for source in ('calibration', 'decisions'):
                command.add_argument(f'--{source}', type=Path, required=True)
                command.add_argument(f'--{source}-sha256', required=True)
        if name == 'build':
            command.add_argument('--controls-sha256', required=True)
        if name == 'verify':
            command.add_argument('--outputs-sha256', required=True)
    options = vars(parser.parse_args(argv))
    action = getattr(bundle, options.pop('command'))
    print(json.dumps(action(**options), sort_keys=True))


if __name__ == '__main__':
    main()
