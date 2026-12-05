'''Run the offline coverage suite once for a matching Git tree and test environment.'''

import argparse
import fcntl
import hashlib
import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import tempfile
from importlib import metadata, util
from pathlib import Path

# These repository-local stores are outside test discovery and the import path.
# Do not enumerate production data, installed environments or private operator notes.
LOCAL_STORES = (
    '/.venv/', '/data/', '/.worktrees/', '/.sdd/', '/.handoff/', '/.claude/', '/.env',
    '/dist/', '/build/', '/wheels/', '/.ruff_cache/', '/.pytest_cache/', '/.hypothesis/',
    '/htmlcov/', '/.coverage', '/.coverage.*', '.DS_Store', '__pycache__/',
)


def git(*args):
    return subprocess.check_output(['git', *args])


def candidate_state(merge):
    tree = git('write-tree').decode().strip()
    if not merge:
        target = (os.environ.get('PRE_COMMIT_TO_REF') or os.environ.get('PRE_COMMIT_LOCAL_BRANCH')
                  or 'HEAD')
        ref_tree = git('rev-parse', '--verify', '--end-of-options', target + '^{tree}')
        head_tree = git('rev-parse', 'HEAD^{tree}').decode().strip()
        if tree != ref_tree.decode().strip() or tree != head_tree:
            raise RuntimeError('Check out the proposed push/integration tree with a clean index.')
    signatures = verify_checkout_bytes(tree)
    extra = git('ls-files', '--others', '--directory', '--no-empty-directory', '-z',
                *('--exclude=' + pattern for pattern in LOCAL_STORES))
    if extra:
        first = os.fsdecode(extra.partition(b'\0')[0])
        raise RuntimeError(f'Untracked input {first!r}. Commit it or use a clean linked worktree.')
    return tree, signatures


def verify_checkout_bytes(tree):
    # Git's cached stat data, filters, and assume-unchanged bits need not describe the bytes
    # Python will read. This tree is small enough to compare each tracked file to its blob.
    algorithm = git('rev-parse', '--show-object-format').decode().strip()
    signatures = []
    for entry in git('ls-tree', '-rz', tree).split(b'\0')[:-1]:
        attributes, raw_path = entry.split(b'\t', 1)
        mode, _, oid = attributes.split()
        path = Path(os.fsdecode(raw_path))
        if mode not in (b'100644', b'100755') or path.resolve() != path.absolute():
            raise RuntimeError(f'Use regular tracked files for the integration gate: {path}')
        info = path.lstat()
        file_mode = info.st_mode
        if not stat.S_ISREG(file_mode) or bool(file_mode & stat.S_IXUSR) != (mode == b'100755'):
            raise RuntimeError(f'Restore the candidate file mode for {path}.')
        data = path.read_bytes()
        digest = hashlib.new(algorithm, f'blob {len(data)}\0'.encode())
        digest.update(data)
        if digest.hexdigest().encode() != oid:
            raise RuntimeError(f'Stage or stash working changes to {path}.')
        # An edit restored during pytest still changes ctime. These stamps are local to one run.
        signatures.append((info.st_dev, info.st_ino, info.st_ctime_ns))
    return signatures


def runtime_identity():
    root = Path.cwd()
    package = util.find_spec('embedding_data')
    if not package or Path(package.origin).resolve() != root / 'src/embedding_data/__init__.py':
        raise RuntimeError('Use the locked uv overlay with this checkout installed as editable.')
    executable = Path(sys.executable).resolve()
    return {
        'python': sys.version,
        'executable_sha256': hashlib.sha256(executable.read_bytes()).hexdigest(),
        'platform': platform.platform(), 'machine': platform.machine(),
        'distributions': sorted((dist.metadata['Name'], dist.version)
                                for dist in metadata.distributions()),
        'git': git('--version').decode().strip(),
        'uv': subprocess.check_output(['uv', '--version'], text=True).strip(),
    }


def suite_settings():
    workers = int(os.environ.get('PYTEST_WORKERS') or 7)
    threads = int(os.environ.get('POLARS_MAX_THREADS') or 2)
    if workers < 1 or threads < 1:
        raise RuntimeError('PYTEST_WORKERS and POLARS_MAX_THREADS must be positive integers.')
    return {
        'args': ['-m', 'not network', '-n', str(workers), '--dist', 'worksteal',
                 '--hypothesis-profile=parallel', '--cov=embedding_data',
                 '--cov-report=term-missing',
                 '--cov-config=pyproject.toml',
                 '--cov-fail-under=' + (os.environ.get('COVERAGE_THRESHOLD') or '0'), 'tests'],
        'polars_threads': str(threads),
    }


def run_suite(settings, lock_fd):
    # Give pytest only the intended settings. In particular PYTEST_ADDOPTS, PYTHONPATH,
    # external coverage config and Git's per-hook index must not change the suite.
    paths = [Path(sys.executable).parent, Path('.venv/bin').resolve(),
             Path(shutil.which('git')).parent, Path(shutil.which('uv')).parent,
             '/usr/bin', '/bin', '/usr/sbin', '/sbin']
    with tempfile.TemporaryDirectory(prefix='integration-test-environment-') as scratch:
        # Detached maintenance can mutate disposable Git fixtures after a test snapshots them.
        (Path(scratch) / '.gitconfig').write_text('[maintenance]\n\tautoDetach = false\n')
        env = {
            'GIT_CONFIG_NOSYSTEM': '1',
            'PATH': os.pathsep.join(dict.fromkeys(map(str, paths))),
            'HOME': scratch, 'LC_ALL': 'C', 'TZ': 'UTC',
            'POLARS_MAX_THREADS': settings['polars_threads'], 'PYTHON_DOTENV_DISABLED': '1',
            'PYTHONNOUSERSITE': '1', 'PYTHONPYCACHEPREFIX': str(Path(scratch) / 'pycache'),
            'HYPOTHESIS_STORAGE_DIRECTORY': str(Path(scratch) / 'hypothesis'),
        }
        subprocess.run([sys.executable, '-P', '-m', 'pytest', *settings['args']],
                       env=env, check=True, pass_fds=(lock_fd,))


def check(merge=False):
    if Path(git('rev-parse', '--show-toplevel').decode().strip()) != Path.cwd():
        raise RuntimeError('Run the integration gate from the repository root.')
    common = Path(git('rev-parse', '--path-format=absolute', '--git-common-dir').decode().strip())
    directory = common / 'integration-test-gate'
    directory.mkdir(exist_ok=True)
    with (directory / 'lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tree, signatures = candidate_state(merge)
        runtime = runtime_identity()
        settings = suite_settings()
        record = json.dumps({'tree': tree, 'runtime': runtime, 'suite': settings, 'passed': True},
                            sort_keys=True, indent=2) + '\n'
        name = hashlib.sha256(record.encode()).hexdigest() + '.json'
        receipt = directory / name
        if receipt.is_file() and receipt.read_text() == record:
            print(f'Reusing successful integration suite for tree {tree}: {receipt}', flush=True)
            return
        print(f'Running offline integration suite for tree {tree}', flush=True)
        run_suite(settings, lock.fileno())
        if ((tree, signatures) != candidate_state(merge) or runtime != runtime_identity()
                or settings != suite_settings()):
            raise RuntimeError('Candidate or runtime changed during pytest. Run the gate again.')
        with tempfile.NamedTemporaryFile('w', dir=directory, delete=False) as temporary:
            temporary.write(record)
        os.replace(temporary.name, receipt)
        print(f'Passed integration suite for tree {tree}: {receipt}', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--merge-index', action='store_true', help='Test the staged merge tree.')
    args = parser.parse_args()
    try:
        check(merge=args.merge_index)
    except (OSError, RuntimeError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'Integration test gate failed: {error}')
