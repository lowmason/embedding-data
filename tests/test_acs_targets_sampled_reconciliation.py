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

import polars as pl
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


def summary_frame(rows):
    return pl.DataFrame(
        rows,
        schema={
            'product_id': pl.String,
            'unit_a_type': pl.String,
            'unit_a': pl.String,
            'pooled_denominator_n': pl.Int64,
            'undefined': pl.Boolean,
        },
        orient='row',
    )


def forty_groups(product='p'):
    return [(product, 'county', f'u{i:02d}', 100 + i, False) for i in range(40)]


def test_rank_is_the_documented_sha256(sample):
    assert (
        sample.group_rank(20261128, 'p', sample.Group('t', 'u'))
        == hashlib.sha256(b'20261128:p:t:u').hexdigest()
    )


def test_same_seed_same_sample_and_other_seed_differs(sample):
    summary = summary_frame(forty_groups())
    first = sample.draw_sample(summary, seed=20261128, k=5)
    assert first == sample.draw_sample(summary, seed=20261128, k=5)
    other = sample.draw_sample(summary, seed=1, k=5)

    def random_groups(drawn):
        return {s.group for s in drawn['p'] if 'random' in s.roles}

    assert len(random_groups(first)) == 5
    assert random_groups(first) != random_groups(other)


def test_edge_groups_are_added_once_and_ties_break_by_rank(sample):
    rows = [('p', 'county', f'u{i:02d}', 500, False) for i in range(40)]
    rows[3] = ('p', 'county', 'u03', 9000, False)
    rows[4] = ('p', 'county', 'u04', 9000, False)
    rows[7] = ('p', 'county', 'u07', 1, False)
    rows[8] = ('p', 'county', 'u08', 1, False)
    rows[11] = ('p', 'county', 'u11', 500, True)
    rows[12] = ('p', 'county', 'u12', 500, True)
    drawn = sample.draw_sample(summary_frame(rows), seed=20261128, k=5)['p']
    groups = [s.group for s in drawn]
    assert len(groups) == len(set(groups))

    def rank(unit):
        return sample.group_rank(20261128, 'p', sample.Group('county', unit))

    def holders(role):
        return [s.group.unit_a for s in drawn if role in s.roles]

    assert holders('largest') == [min(('u03', 'u04'), key=rank)]
    assert holders('smallest') == [min(('u07', 'u08'), key=rank)]
    assert holders('undefined') == [min(('u11', 'u12'), key=rank)]
    assert len([s for s in drawn if 'random' in s.roles]) == 5
    assert all(s.roles == tuple(sorted(s.roles)) for s in drawn)
    assert [rank(s.group.unit_a) for s in drawn] == sorted(rank(s.group.unit_a) for s in drawn)


def test_group_both_random_and_largest_merges_roles(sample):
    rows = forty_groups()
    ranked = sorted(rows, key=lambda r: sample.group_rank(20261128, 'p', sample.Group(r[1], r[2])))
    lowest = ranked[0]
    rows = [(*r[:3], 99999, r[4]) if r == lowest else r for r in rows]
    drawn = sample.draw_sample(summary_frame(rows), seed=20261128, k=5)['p']
    merged = [s for s in drawn if s.group.unit_a == lowest[2]]
    assert len(merged) == 1
    assert merged[0].roles == ('largest', 'random')


def test_small_product_is_checked_in_full(sample):
    rows = [('p', 'county', f'u{i}', 10 * i, False) for i in range(6)]
    drawn = sample.draw_sample(summary_frame(rows), seed=20261128, k=5)['p']
    assert {s.group.unit_a for s in drawn} == {f'u{i}' for i in range(6)}
    rows = [('p', 'county', f'u{i}', 10 * i, False) for i in range(8)]
    drawn = sample.draw_sample(summary_frame(rows), seed=20261128, k=5)['p']
    assert len(drawn) == 8
    assert {s.group.unit_a for s in drawn if 'largest' in s.roles} == {'u7'}
    assert {s.group.unit_a for s in drawn if 'smallest' in s.roles} == {'u0'}


def test_groups_key_on_type_and_unit(sample):
    rows = [('p', 'county', 'X', 5, False), ('p', 'cbsa', 'X', 6, False)]
    drawn = sample.draw_sample(summary_frame(rows), seed=20261128, k=5)['p']
    assert {s.group for s in drawn} == {sample.Group('county', 'X'), sample.Group('cbsa', 'X')}
    assert sample.group_rank(1, 'p', sample.Group('county', 'X')) != sample.group_rank(
        1, 'p', sample.Group('cbsa', 'X')
    )


def test_draw_is_independent_of_other_products(sample):
    both = summary_frame(forty_groups('p') + forty_groups('q'))
    alone = summary_frame(forty_groups('p'))
    drawn = sample.draw_sample(both, seed=20261128, k=5)
    assert set(drawn) == {'p', 'q'}
    assert drawn['p'] == sample.draw_sample(alone, seed=20261128, k=5)['p']


def test_k_below_minimum_is_refused(sample):
    with pytest.raises(sample.Refusal) as caught:
        sample.draw_sample(summary_frame(forty_groups()), seed=20261128, k=4)
    assert caught.value.reason == 'input'


def test_group_summary_takes_pooled_max_and_any_undefined_se(sample):
    support = pl.LazyFrame(
        {
            'product_id': ['p', 'p', 'p', 'p', 'p', 'q'],
            'unit_a_type': ['county'] * 6,
            'unit_a': ['a', 'a', 'a', 'b', 'b', 'a'],
            'component_year': [0, 0, 2023, 0, 2023, 0],
            'denominator_n_unweighted': [7, 9, 100, 3, 50, 4],
            'se_status': ['defined'] * 4 + ['undefined_replicates', 'defined'],
            'point_status': ['defined'] * 6,
        }
    )
    got = sample.group_summary(support, ['p']).sort('unit_a').to_dicts()
    assert got == [
        {'product_id': 'p', 'unit_a_type': 'county', 'unit_a': 'a',
         'pooled_denominator_n': 9, 'undefined': False},
        {'product_id': 'p', 'unit_a_type': 'county', 'unit_a': 'b',
         'pooled_denominator_n': 3, 'undefined': True},
    ]
