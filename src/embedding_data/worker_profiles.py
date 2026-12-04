'''Offline CLI for building and verifying the two Stage 12 aggregate bundles.'''

import argparse
import json
import sys
from pathlib import Path

from embedding_data import worker_profile_bundle as bundles
from embedding_data.acs_mapping_io import safe_path
from embedding_data.acs_wage_inputs import read_json

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    by_bundle = parser.add_subparsers(dest='bundle', required=True)
    for name in bundles.ROOTS:
        actions = by_bundle.add_parser(name).add_subparsers(dest='action', required=True)
        for action in ('build', 'verify'):
            command = actions.add_parser(action)
            command.add_argument('run_id')
            command.add_argument('--data-dir', required=True, type=Path)
            command.add_argument('--selection', required=True, type=Path)
            if action == 'verify':
                command.add_argument('--outputs-sha256', required=True)
    args = parser.parse_args(argv)
    try:
        if args.action == 'verify':
            bundles.check_pin(bundles.run_directory(args.data_dir, args.bundle, args.run_id),
                              args.outputs_sha256)
        safe_path(args.selection)
        selection = read_json(args.selection)
        arguments = (args.data_dir, args.bundle, args.run_id, selection)
        result = (bundles.build(*arguments) if args.action == 'build' else
                  bundles.verify(*arguments, outputs_sha256=args.outputs_sha256))
    except Exception as exc:
        reason = str(exc) if isinstance(exc, bundles.BundleError) else 'bundle_invalid'
        print(json.dumps({'status': 'failed', 'reason': reason}), file=sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
