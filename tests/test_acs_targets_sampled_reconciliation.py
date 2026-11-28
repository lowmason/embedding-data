'''Stage 26 sampled reconciliation: identity checks, refusals and the CLI shell.'''

import ast
import hashlib
import importlib.util
import json
import shutil
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'reconcile_stage9_sample.py'


def load_script(name):
    file = ROOT / 'scripts' / (name + '.py')
    assert file.is_file(), 'script is missing: ' + name
    spec = importlib.util.spec_from_file_location(name, file)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def guarded_external_access(monkeypatch):
    from acs_mapping_fixtures import forbid_external_access
    from acs_target_fixtures import install_counted_guards

    counts = {'network': 0, 'environment_file': 0, 'live_client': 0}
    forbid_external_access(monkeypatch)
    install_counted_guards(monkeypatch, counts)
    yield counts
    assert counts == {'network': 0, 'environment_file': 0, 'live_client': 0}


@pytest.fixture(scope='module')
def sample():
    return load_script('reconcile_stage9_sample')


@pytest.fixture(scope='module')
def chain(tmp_path_factory):
    '''The synthetic V12 chain through the first Stage 9 target build, seeded once.'''
    from acs_target_fixtures import run_acs_target_v12

    root = tmp_path_factory.mktemp('sampled-reconciliation')
    with pytest.MonkeyPatch.context() as patch:
        fixture = run_acs_target_v12(root / 'data', patch)
    first = Path(fixture['first'])
    return {
        'data_dir': Path(fixture['data_dir']),
        'mapping_run': fixture['mapping_run'],
        'mapping_pin': fixture['mapping_pin'],
        'request': asdict(fixture['request']),
        'run_id': 'first',
        'pin': hashlib.sha256((first / 'outputs.json').read_bytes()).hexdigest(),
        'bundle': first,
    }


@contextmanager
def repinned(bundle, member, transform):
    '''Change one bundle member, record it in `outputs.json`, yield the new pin, then restore.'''
    member_file, outputs_file = bundle / member, bundle / 'outputs.json'
    old_member, old_outputs = member_file.read_bytes(), outputs_file.read_bytes()
    new_member = transform(old_member)
    outputs = json.loads(old_outputs)
    outputs[member] = {
        **outputs[member],
        'sha256': hashlib.sha256(new_member).hexdigest(),
        'size': len(new_member),
    }
    try:
        member_file.write_bytes(new_member)
        outputs_file.write_bytes((json.dumps(outputs, sort_keys=True, indent=2) + '\n').encode())
        yield hashlib.sha256(outputs_file.read_bytes()).hexdigest()
    finally:
        member_file.write_bytes(old_member)
        outputs_file.write_bytes(old_outputs)


def test_script_imports_no_production_package_in_a_fresh_interpreter():
    code = (
        'import importlib.util, json, sys\n'
        'spec = importlib.util.spec_from_file_location('
        f'"reconcile_stage9_sample", {str(SCRIPT)!r})\n'
        'module = importlib.util.module_from_spec(spec)\n'
        'spec.loader.exec_module(module)\n'
        'print(json.dumps(sorted(sys.modules)))\n'
    )
    done = subprocess.run(
        [sys.executable, '-I', '-c', code], capture_output=True, text=True, check=True
    )
    modules = json.loads(done.stdout.splitlines()[-1])
    assert not [m for m in modules if m == 'embedding_data' or m.startswith('embedding_data.')]
    tree = ast.parse(SCRIPT.read_text())
    imported = [n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    imported += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not any(m.startswith('embedding_data') for m in imported)


def test_identity_checks_pass_on_the_fixture(chain, sample):
    directory, inputs, record = sample.identity_checks(
        chain['data_dir'],
        'first',
        chain['pin'],
        mapping_run=chain['mapping_run'],
        mapping_outputs_sha256=chain['mapping_pin'],
        request=chain['request'],
    )
    assert directory == chain['bundle']
    assert record['software_files_checked'] == len(inputs['software']['files'])
    assert all(
        record[n] == 'pass'
        for n in ('pin', 'membership', 'run_identity', 'mapping_identity', 'request_identity')
    )
    assert set(record['environment']) == {'python_matches', 'distributions_differing'}


def run_cli(sample, cli_runner, chain, tmp_path, *, pin=None, mapping_pin=None, request=None):
    request_file = tmp_path / 'request.json'
    request_file.write_text(json.dumps(request or chain['request']))
    control = tmp_path / 'controls' / 'stage26_test_r1'
    result = cli_runner.invoke(
        sample.app,
        [
            'first',
            '--data-dir', str(chain['data_dir']),
            '--control-dir', str(control),
            '--outputs-sha256', pin or chain['pin'],
            '--mapping-run', chain['mapping_run'],
            '--mapping-outputs-sha256', mapping_pin or chain['mapping_pin'],
            '--request', str(request_file),
        ],
    )  # fmt: skip
    return result, control


@pytest.mark.parametrize(
    'case, reason',
    [
        ('wrong_pin', 'pin'),
        ('wrong_mapping_pin', 'mapping_identity'),
        ('changed_request', 'request_identity'),
        ('changed_run_id', 'run_identity'),
    ],
)
def test_identity_refusals_exit_2_before_calculation(
    chain, sample, tmp_path, case, reason, cli_runner
):
    data = chain['data_dir']
    mapping_directory = data / 'derived/acs/mapping' / chain['mapping_run']
    path = {'pin': chain['bundle'], 'run_identity': chain['bundle']}.get(reason, mapping_directory)
    kwargs, context = {}, None
    if case == 'wrong_pin':
        kwargs['pin'] = '0' * 64
    elif case == 'wrong_mapping_pin':
        kwargs['mapping_pin'] = '1' * 64
    elif case == 'changed_request':
        request = dict(chain['request'])
        request['codes_outputs_sha256'] = 'a' * 64
        kwargs['request'] = request
    else:
        context = repinned(
            chain['bundle'],
            'inputs.json',
            lambda raw: raw.replace(b'"run_id": "first"', b'"run_id": "other"', 1),
        )
    if context is None:
        result, control = run_cli(sample, cli_runner, chain, tmp_path, **kwargs)
    else:
        with context as new_pin:
            result, control = run_cli(sample, cli_runner, chain, tmp_path, pin=new_pin)
    assert result.exit_code == 2
    assert result.stderr == (
        f'Stage 26 sampled reconciliation failed: {reason}; run first; path {path}\n'
    )
    assert [f.name for f in control.iterdir()] == ['result.json']
    refused = json.loads((control / 'result.json').read_text())
    assert refused['status'] == 'refused' and refused['reason'] == reason
    assert set(refused) == {'status', 'reason', 'run_id', 'wall_seconds', 'max_footprint_bytes'}
    assert not control.with_name(control.name + '.scratch').exists()


def test_changed_software_is_refused(chain, sample, tmp_path):
    _, inputs, _ = sample.identity_checks(
        chain['data_dir'],
        'first',
        chain['pin'],
        mapping_run=chain['mapping_run'],
        mapping_outputs_sha256=chain['mapping_pin'],
        request=chain['request'],
    )
    names = sorted(inputs['software']['files'])
    assert sample.software_check(inputs['software']['files'], ROOT) == []
    checkout = tmp_path / 'checkout'
    for name in names:
        (checkout / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, checkout / name)
    changed = checkout / names[0]
    changed.write_bytes(changed.read_bytes() + b'#')
    (checkout / names[-1]).unlink()
    assert sample.software_check(inputs['software']['files'], checkout) == sorted(
        {names[0], names[-1]}
    )
    with pytest.raises(sample.Refusal) as refusal:
        sample.identity_checks(
            chain['data_dir'],
            'first',
            chain['pin'],
            mapping_run=chain['mapping_run'],
            mapping_outputs_sha256=chain['mapping_pin'],
            request=chain['request'],
            checkout_root=checkout,
        )
    assert refusal.value.reason == 'software'


def test_existing_or_symlinked_control_dir_is_refused(sample, tmp_path, cli_runner):
    def tree(root):
        return sorted(str(p.relative_to(root)) for p in root.rglob('*'))

    base = tmp_path / 'controls'
    base.mkdir()
    existing = base / 'existing'
    existing.mkdir()
    target = tmp_path / 'elsewhere'
    target.mkdir()
    linked = base / 'linked'
    linked.symlink_to(target, target_is_directory=True)
    occupied = base / 'occupied'
    scratch = base / 'occupied.scratch'
    scratch.mkdir()
    before = tree(tmp_path)
    for control in (existing, linked, occupied):
        with pytest.raises(sample.Refusal) as refusal:
            sample.new_control_dir(control, tmp_path)
        assert refusal.value.reason == 'control_dir'
    # A symlink above the control directory, below the data directory, is refused too.
    with pytest.raises(sample.Refusal):
        sample.new_control_dir(linked / 'child', tmp_path)
    assert tree(tmp_path) == before
    # The command writes nothing, not even result.json, and does not remove foreign scratch.
    request_file = tmp_path / 'request.json'
    request_file.write_text('{}')
    before = tree(tmp_path)
    result = cli_runner.invoke(
        sample.app,
        ['first', '--data-dir', str(tmp_path), '--control-dir', str(occupied),
         '--outputs-sha256', '0' * 64, '--mapping-run', 'mapping',
         '--mapping-outputs-sha256', '1' * 64, '--request', str(request_file)],
    )  # fmt: skip
    assert result.exit_code == 2
    assert result.stderr == (
        f'Stage 26 sampled reconciliation failed: control_dir; run first; path {occupied}\n'
    )
    assert tree(tmp_path) == before


def test_new_control_dir_creates_both_directories(sample, tmp_path):
    control = sample.new_control_dir(tmp_path / 'a' / 'b', tmp_path)
    assert control.is_dir() and (tmp_path / 'a' / 'b.scratch').is_dir()
