'''Exercise the integration gate on disposable git repositories and a cheap suite stand-in.'''

import configparser
import importlib.util
import os
import shlex
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import yaml
from pre_commit.clientlib import load_config

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = Path('scripts/integration_test_gate.py')


def git(*args, cwd=None):
    return subprocess.check_output(
        ['git', '-c', 'user.name=Gate fixture', '-c', 'user.email=gate@example.invalid',
         '-c', 'commit.gpgsign=false', '-c', 'core.hooksPath=/dev/null', *args],
        text=True, cwd=cwd).strip()


@pytest.fixture
def gate(tmp_path, monkeypatch):
    for variable in git('rev-parse', '--local-env-vars').split():
        monkeypatch.delenv(variable, raising=False)
    for variable in (*os.environ,):
        if variable.startswith(('PYTEST_', 'PRE_COMMIT_', 'COVERAGE_')):
            monkeypatch.delenv(variable, raising=False)
    monkeypatch.chdir(tmp_path)
    git('init', '-q')
    Path('input.txt').write_text('original\n')
    git('add', 'input.txt')
    git('commit', '-qm', 'initial')
    spec = importlib.util.spec_from_file_location('integration_test_gate', ROOT / SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def runs(gate, monkeypatch):
    calls = []
    monkeypatch.setattr(gate, 'runtime_identity', lambda: {'runtime': 'fixture'})
    monkeypatch.setattr(gate, 'run_suite', lambda *args: calls.append(args))
    return calls


def test_hook_stages_and_locked_runner():
    config = load_config(str(ROOT / '.pre-commit-config.yaml'))
    quick = {hook['id'] for repo in config['repos'] for hook in repo['hooks']
             if 'pre-commit' in (hook.get('stages') or config['default_stages'])}
    assert quick == {'trailing-whitespace', 'end-of-file-fixer', 'check-yaml',
                     'check-added-large-files', 'check-json', 'check-toml',
                     'check-merge-conflict', 'debug-statements', 'ruff-check'}
    local = next(repo for repo in config['repos'] if repo['repo'] == 'local')
    for hook in local['hooks']:
        entry = shlex.split(hook['entry'])
        assert entry[:2] == ['uv', 'run']
        assert {'--locked', '--with-requirements', 'tests/xdist-requirements.txt',
                'python', '-I', str(SCRIPT)} <= set(entry)
        assert hook['always_run'] and not hook['pass_filenames']


def test_same_tree_reuses_success_across_commit_and_linked_worktree(gate, runs, monkeypatch):
    gate.check()
    git('commit', '--allow-empty', '-qm', 'same tree')
    gate.check()
    linked = Path.cwd().parent / (Path.cwd().name + '-linked')
    git('worktree', 'add', '--detach', '-q', str(linked))
    monkeypatch.chdir(linked)
    gate.check()
    assert len(runs) == 1


@pytest.mark.parametrize('input_name', ['input.txt', 'uv.lock', 'tests/xdist-requirements.txt'])
def test_new_committed_content_requires_run(gate, runs, input_name):
    gate.check()
    path = Path(input_name)
    path.parent.mkdir(exist_ok=True)
    path.write_text('changed')
    git('add', '.')
    git('commit', '-qm', 'changed')
    gate.check()
    assert len(runs) == 2


@pytest.mark.parametrize(('name', 'value'), [
    ('COVERAGE_THRESHOLD', '89'), ('POLARS_MAX_THREADS', '3'), ('PYTEST_WORKERS', '4')])
def test_execution_settings_are_part_of_receipt(gate, runs, monkeypatch, name, value):
    gate.check()
    monkeypatch.setenv(name, value)
    gate.check()
    assert len(runs) == 2


def test_same_tree_requires_matching_runtime(gate, runs, monkeypatch):
    gate.check()
    monkeypatch.setattr(gate, 'runtime_identity', lambda: {'runtime': 'different'})
    gate.check()
    assert len(runs) == 2


@pytest.mark.parametrize('change', ['unstaged', 'untracked', 'hidden', 'assume-unchanged'])
def test_local_inputs_cannot_masquerade_as_candidate(gate, runs, change):
    if change == 'hidden':
        Path('.gitignore').write_text('shadow.py\n')
        git('add', '.gitignore')
        git('commit', '-qm', 'ignore pattern')
    gate.check()
    if change == 'assume-unchanged':
        git('update-index', '--assume-unchanged', 'input.txt')
    path = 'input.txt' if change in {'assume-unchanged', 'unstaged'} else 'shadow.py'
    Path(path).write_text('unexpected')
    with pytest.raises(RuntimeError):
        gate.check()
    assert len(runs) == 1


def test_push_ref_and_staged_merge_match_the_actual_candidate(gate, runs, monkeypatch):
    old = git('rev-parse', 'HEAD')
    Path('input.txt').write_text('merged')
    git('add', '.')
    with pytest.raises(RuntimeError):
        gate.check()
    gate.check(merge=True)
    Path('input.txt').write_text('unstaged change')
    with pytest.raises(RuntimeError):
        gate.check(merge=True)
    git('restore', '--worktree', 'input.txt')
    git('commit', '-qm', 'merge tree')
    for ref_name in ('PRE_COMMIT_TO_REF', 'PRE_COMMIT_LOCAL_BRANCH'):
        monkeypatch.setenv(ref_name, old)
        with pytest.raises(RuntimeError):
            gate.check()
        monkeypatch.delenv(ref_name)
    monkeypatch.setenv('PRE_COMMIT_LOCAL_BRANCH', git('symbolic-ref', 'HEAD'))
    gate.check()
    assert len(runs) == 1


@pytest.mark.parametrize('failure', [RuntimeError('pytest failed'), KeyboardInterrupt()])
def test_failed_or_interrupted_suite_publishes_no_pass(gate, runs, monkeypatch, failure):
    def fail(*args):
        raise failure
    with monkeypatch.context() as patch:
        patch.setattr(gate, 'run_suite', fail)
        with pytest.raises(type(failure)):
            gate.check()
    gate.check()
    assert len(runs) == 1


def test_tree_changed_during_suite_cannot_publish_a_pass(gate, runs, monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(gate, 'run_suite', lambda *args: Path('input.txt').write_text('modified'))
        with pytest.raises(RuntimeError):
            gate.check()
    git('restore', 'input.txt')
    gate.check()
    assert len(runs) == 1


def test_concurrent_gate_runs_suite_once(gate, runs, monkeypatch):
    def slow(*args):
        runs.append(args)
        time.sleep(.15)
    monkeypatch.setattr(gate, 'run_suite', slow)
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda _: gate.check(), range(2)))
    assert len(runs) == 1


def test_pre_commit_delivers_ref_and_merge_stage_from_real_configuration(gate, tmp_path):
    config = yaml.safe_load((ROOT / '.pre-commit-config.yaml').read_text())
    config['repos'] = [repo for repo in config['repos'] if repo['repo'] == 'local']
    Path('.pre-commit-config.yaml').write_text(yaml.safe_dump(config))
    bin_dir = tmp_path / '.git' / 'bin'
    bin_dir.mkdir()
    log = bin_dir / 'calls'
    uv = bin_dir / 'uv'
    uv.write_text('#!/bin/sh\nprintf "%s|%s\\n" "$PRE_COMMIT_LOCAL_BRANCH" "$*" >> "$LOG"\n')
    uv.chmod(0o755)
    env = {**os.environ, 'PATH': str(bin_dir) + os.pathsep + os.environ['PATH'],
           'LOG': str(log), 'PRE_COMMIT_HOME': str(bin_dir / 'cache')}
    git('add', '.')
    git('commit', '-qm', 'configuration')
    command = [sys.executable, '-m', 'pre_commit']
    for stage in ('pre-commit', 'pre-merge-commit'):
        subprocess.run([*command, 'run', '--hook-stage', stage, '--all-files'],
                       env=env, check=True, capture_output=True)
        if stage == 'pre-commit':
            assert not log.exists()
    sha = git('rev-parse', 'HEAD')
    ref = git('symbolic-ref', 'HEAD')
    subprocess.run([*command, 'hook-impl', '--hook-type', 'pre-push', '--hook-dir', '.git/hooks',
                    '--', 'fixture', 'fixture'], check=True, capture_output=True, env=env,
                   input=f'{ref} {sha} {ref} {"0" * 40}\n', text=True)
    merge, push = log.read_text().splitlines()
    assert '--merge-index' in merge
    assert push.startswith(ref + '|') and '--merge-index' not in push


def test_actual_file_bytes_must_match_even_when_git_stat_check_passes(gate, runs):
    path = Path('input.txt')
    git('config', 'core.trustctime', 'false')
    git('config', 'core.checkStat', 'minimal')
    os.utime(path, (1000000000, 1000000000))
    git('update-index', '--refresh')
    gate.check()
    stat = path.stat()
    path.write_text('different')
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns))
    git('diff-files', '--quiet')
    with pytest.raises(RuntimeError):
        gate.check()
    assert len(runs) == 1


def test_pytest_uses_complete_offline_selection_and_controlled_environment(gate, monkeypatch):
    monkeypatch.setenv('PYTEST_ADDOPTS', '--collect-only')
    monkeypatch.setenv('COVERAGE_RCFILE', '/foreign/coverage')
    monkeypatch.setenv('PYTHONPATH', '/foreign/project')
    monkeypatch.delenv('POLARS_MAX_THREADS', raising=False)
    monkeypatch.delenv('PYTEST_WORKERS', raising=False)
    calls = []
    def capture(command, **kwargs):
        home = Path(kwargs['env']['HOME'])
        config = configparser.ConfigParser()
        config.read(home / '.gitconfig')
        assert config.getboolean('maintenance', 'autoDetach') is False
        calls.append((command, kwargs))
    monkeypatch.setattr(subprocess, 'run', capture)
    with Path('input.txt').open() as lock:
        gate.run_suite(gate.suite_settings(), lock.fileno())
    (cmd, options), = calls
    assert cmd[cmd.index('-m', cmd.index('pytest')) + 1] == 'not network'
    assert cmd[cmd.index('-n') + 1] == '7' and '--hypothesis-profile=parallel' in cmd
    assert '--dist' in cmd and 'worksteal' in cmd
    assert {'--cov=embedding_data', '--cov-fail-under=0', '--cov-report=term-missing'} <= set(cmd)
    assert 'tests' in cmd and options['env']['POLARS_MAX_THREADS'] == '2'
    assert options['check']
    assert {'PYTEST_ADDOPTS', 'COVERAGE_RCFILE', 'PYTHONPATH'}.isdisjoint(options['env'])


def test_edit_read_and_restore_while_testing_cannot_publish_a_pass(gate, runs, monkeypatch):
    observed = []
    path = Path('input.txt')
    original = path.read_bytes()

    def read_changed_input(*args):
        path.write_bytes(b'temporary candidate')
        observed.append(path.read_bytes())
        path.write_bytes(original)

    with monkeypatch.context() as patch:
        patch.setattr(gate, 'run_suite', read_changed_input)
        with pytest.raises(RuntimeError, match='changed during pytest'):
            gate.check()
    assert observed == [b'temporary candidate']
    assert list(Path('.git/integration-test-gate').glob('*.json')) == []
    gate.check()
    assert len(runs) == 1


def test_push_requires_head_even_if_index_matches_the_proposed_tip(gate, runs, monkeypatch):
    Path('input.txt').write_text('proposed')
    git('add', 'input.txt')
    tip = git('commit-tree', git('write-tree'), '-p', 'HEAD', '-m', 'proposed')
    monkeypatch.setenv('PRE_COMMIT_TO_REF', tip)
    with pytest.raises(RuntimeError):
        gate.check()
    assert not runs
