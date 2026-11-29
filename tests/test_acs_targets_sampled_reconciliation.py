'''Stage 26 sampled reconciliation: identity checks, refusals and the CLI shell.'''

import ast
import functools
import hashlib
import importlib.util
import itertools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
from contextlib import contextmanager
from dataclasses import asdict
from decimal import Decimal
from io import BytesIO
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts' / 'reconcile_stage9_sample.py'
SUPERVISOR = ROOT / 'scripts' / 'reconcile_stage9_sample_supervisor.py'
# The host check of CLAUDE.md.
HOST_PATTERN = r'embedding_data\.acs_targets|stage9_independent|reconcile_stage9'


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
    for file in (SCRIPT, SUPERVISOR):
        tree = ast.parse(file.read_text())
        imported = [n.module or '' for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        imported += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        assert not any(m.startswith('embedding_data') for m in imported), file.name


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


CONTROL_NUMBERS = itertools.count(1)


def chain_control(chain):
    # A control directory must lie under the data directory, outside `raw` and the targets.
    # The chain is shared by the module, and a control directory is never reused, so each call
    # takes a new name.
    name = f'stage26_test_r{next(CONTROL_NUMBERS)}'
    return chain['data_dir'] / 'derived' / 'acs' / 'target-controls' / name


def run_cli(sample, cli_runner, chain, tmp_path, *, pin=None, mapping_pin=None, request=None):
    request_file = tmp_path / 'request.json'
    request_file.write_text(json.dumps(request or chain['request']))
    control = chain_control(chain)
    result = cli_runner.invoke(
        sample.app,
        [
            'reconcile',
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

    base = tmp_path / 'derived' / 'acs' / 'target-controls'
    base.mkdir(parents=True)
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
        ['reconcile', 'first', '--data-dir', str(tmp_path), '--control-dir', str(occupied),
         '--outputs-sha256', '0' * 64, '--mapping-run', 'mapping',
         '--mapping-outputs-sha256', '1' * 64, '--request', str(request_file)],
    )  # fmt: skip
    assert result.exit_code == 2
    assert result.stderr == (
        f'Stage 26 sampled reconciliation failed: control_dir; run first; path {occupied}\n'
    )
    assert tree(tmp_path) == before


def test_new_control_dir_creates_both_directories(sample, tmp_path):
    control = sample.new_control_dir(tmp_path / CONTROLS / 'a' / 'b', tmp_path)
    assert control.is_dir() and (tmp_path / CONTROLS / 'a' / 'b.scratch').is_dir()


CONTROLS = Path('derived/acs/target-controls')


@pytest.mark.parametrize(
    'relative',
    [
        'derived/acs/targets/run_r5/controls/c1',
        'derived/acs/targets/c1',
        'derived/acs/mapping/run_m/c1',
        'derived/codes/run_c/c1',
        'derived/acs/c1',
        'derived/acs/target-controls',
        'raw/acs/c1',
        'c1',
    ],
)
def test_control_dir_outside_target_controls_is_refused(sample, tmp_path, relative):
    for tree in ('derived/acs/targets/run_r5', 'derived/acs/mapping/run_m', 'raw/acs'):
        (tmp_path / tree).mkdir(parents=True)
    (tmp_path / CONTROLS).mkdir(parents=True)
    before = sorted(tmp_path.rglob('*'))
    with pytest.raises(sample.Refusal) as refusal:
        sample.new_control_dir(tmp_path / relative, tmp_path)
    assert refusal.value.reason == 'control_dir'
    assert sorted(tmp_path.rglob('*')) == before


def test_control_dir_outside_data_dir_is_refused(sample, tmp_path):
    data_dir = tmp_path / 'data'
    data_dir.mkdir()
    outside = tmp_path / 'public' / 'c1'
    with pytest.raises(sample.Refusal) as refusal:
        sample.new_control_dir(outside, data_dir)
    assert refusal.value.reason == 'control_dir'
    assert not (tmp_path / 'public').exists()
    assert sorted(data_dir.rglob('*')) == []


def test_control_dir_mkdir_permission_error_is_refused_and_removes_own_parents(
    sample, tmp_path, monkeypatch
):
    control = tmp_path / CONTROLS / 'a' / 'b' / 'c1'
    real_mkdir = sample.Path.mkdir

    def failing(self, *args, **kwargs):
        if self == control:
            if kwargs.get('parents'):
                real_mkdir(self.parent, parents=True)
            raise PermissionError('read-only')
        return real_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(sample.Path, 'mkdir', failing)
    with pytest.raises(sample.Refusal) as refusal:
        sample.new_control_dir(control, tmp_path)
    assert refusal.value.reason == 'control_dir'
    assert sorted(tmp_path.rglob('*')) == []


def test_parent_made_by_another_process_is_not_removed(sample, tmp_path, monkeypatch):
    other = tmp_path / CONTROLS / 'a'
    control = other / 'b' / 'c1'
    real_mkdir = sample.Path.mkdir

    def racing(self, *args, **kwargs):
        if self == other:
            os.makedirs(self)
        if self == control:
            if kwargs.get('parents'):
                real_mkdir(self.parent, parents=True)
            raise PermissionError('read-only')
        return real_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(sample.Path, 'mkdir', racing)
    with pytest.raises(sample.Refusal) as refusal:
        sample.new_control_dir(control, tmp_path)
    assert refusal.value.reason == 'control_dir'
    # Only the directories this call made are removed.
    assert sorted(tmp_path.rglob('*')) == sorted(
        [tmp_path / 'derived', tmp_path / 'derived/acs', tmp_path / CONTROLS, other]
    )


def test_control_dir_created_by_a_racing_process_is_refused_and_kept(
    sample, tmp_path, monkeypatch
):
    control = tmp_path / CONTROLS / 'c1'
    real_mkdir = sample.Path.mkdir

    def racing(self, *args, **kwargs):
        if self == control:
            os.makedirs(self)
        return real_mkdir(self, *args, **kwargs)

    monkeypatch.setattr(sample.Path, 'mkdir', racing)
    with pytest.raises(sample.Refusal) as refusal:
        sample.new_control_dir(control, tmp_path)
    assert refusal.value.reason == 'control_dir'
    # The other process owns the directory, so it stays.
    assert control.is_dir()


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


def selected(sample, chain):
    '''The authenticated Stage 8 directory and inputs of the fixture.'''
    mapping, inputs, _, _, _ = sample.io.selected_mapping(
        chain['data_dir'], chain['mapping_run'], chain['mapping_pin'], chain['request']
    )
    return mapping, inputs


@pytest.fixture(scope='module')
def independent(chain, sample, tmp_path_factory):
    '''The full independent calculation of the fixture, its references and its k=5 draw.

    Module-scoped fixtures start before the autouse guard, so this one installs its own.
    '''
    from acs_mapping_fixtures import forbid_external_access
    from acs_target_fixtures import install_counted_guards

    counts = {'network': 0, 'environment_file': 0, 'live_client': 0}
    scratch = tmp_path_factory.mktemp('independent-full')
    frozen = {'request': chain['request']}
    with pytest.MonkeyPatch.context() as patch:
        forbid_external_access(patch)
        install_counted_guards(patch, counts)
        mapping, inputs = selected(sample, chain)
        full = sample.reconcile_stage9.calculate(
            chain['data_dir'], mapping, inputs, frozen, scratch
        )[0]
        nodes, counties, factors, _, _ = sample.reconcile_stage9.reference_facts(
            chain['data_dir'], frozen, mapping
        )
    assert counts == {'network': 0, 'environment_file': 0, 'live_client': 0}
    registry = sample.estimates.products()
    support = pl.scan_parquet(chain['bundle'] / 'target_support.parquet')
    summary = sample.group_summary(support, [p['product_id'] for p in registry])
    return {
        'mapping': mapping,
        'inputs': inputs,
        'full': full,
        'nodes': nodes,
        'counties': counties,
        'factors': factors,
        'registry': registry,
        'summary': summary,
        'drawn': sample.draw_sample(summary, seed=sample.DEFAULT_SEED, k=5),
    }


def prepared(sample, chain, independent, scratch):
    '''The materialized core and its semantic frame, as the script prepares them.'''
    scratch.mkdir()
    core, _ = sample.prepare_core(
        chain['data_dir'], independent['mapping'], independent['inputs'], scratch
    )
    base, codes, usable = sample.estimates.semantic_frame(core)
    return base, core, codes, usable


def subset_rows(sample, independent, frames, product, groups):
    '''Recompute one product on its sampled groups.

    Returns the rows by table, the residual rows, the origins and the observed groups that hold
    native cells (the last two only for an allocated product).
    '''
    base, core, codes, usable = frames
    nodes, counties, factors = (independent[n] for n in ('nodes', 'counties', 'factors'))
    subset = sample.product_subset(
        product,
        groups,
        independent['registry'],
        base=base,
        core=core,
        codes=codes,
        usable=usable,
        nodes=nodes,
        counties=counties,
        factors=factors,
    )
    rows = sample.expected_rows(subset.cells, subset.coverage, product)
    if not product['view'].startswith('allocated'):
        return rows, subset.residuals, subset.origins, set()
    # Only for the non-vacuity check below: the observed groups that hold native cells.
    observed = sample.observed_for(product, independent['registry'])
    native = sample.native_subset(
        base,
        core,
        observed,
        nodes,
        codes,
        usable,
        {sample.Group(sample.ORIGIN_TYPE, origin) for origin in subset.origins},
    )[0]
    sources = {sample.Group(*key[:2]) for key in native}
    return rows, subset.residuals, subset.origins, sources


def full_rows(sample, full, product, groups):
    '''The full calculation's rows of one product, limited to the given groups.'''
    def held(row):
        return sample.Group(row['unit_a_type'], row['unit_a']) in groups

    view, product_id = product['view'], product['product_id']
    table = 'targets_allocated_area_mix' if view.startswith('allocated') else 'targets_' + view
    selector = {
        'family': product['family'],
        'vintage': product['vintage'],
        'sample_set': product['sample_set'],
        'universe': product['base_universe'] + ':' + product['evidence_policy'],
    }
    return {
        'target_support': [
            r for r in full['target_support'] if r['product_id'] == product_id and held(r)
        ],
        'replicate_estimates': [
            r for r in full['replicate_estimates'] if r['product_id'] == product_id and held(r)
        ],
        'targets': [
            r for r in full[table] if all(r[n] == v for n, v in selector.items()) and held(r)
        ],
    }


def ordered(rows):
    return sorted(rows, key=lambda row: json.dumps(row, sort_keys=True))


def test_core_only_keeps_core_and_refuses_without_it(chain, sample):
    _, inputs = selected(sample, chain)
    assert set(inputs['sources']) > {'acs/core'}
    copied = sample.core_only(inputs)
    assert list(copied['sources']) == ['acs/core']
    assert copied['sources']['acs/core'] == inputs['sources']['acs/core']
    assert {n: v for n, v in copied.items() if n != 'sources'} == {
        n: v for n, v in inputs.items() if n != 'sources'
    }
    copied['sources']['acs/core']['delivery_id'] = 'changed'
    assert inputs['sources']['acs/core']['delivery_id'] != 'changed'
    others = {n: v for n, v in inputs['sources'].items() if n != 'acs/core'}
    unsourced = {n: v for n, v in inputs.items() if n != 'sources'}
    for bad in ({**inputs, 'sources': others}, unsourced):
        with pytest.raises(sample.Refusal) as caught:
            sample.core_only(bad)
        assert caught.value.reason == 'input'


def part_rows_for(relation, height):
    '''A part size with the given relation to `height`, checked so a fixture change shows.'''
    if relation == 'divides':
        rows = next((n for n in range(2, height) if height % n == 0), 1)
        assert rows < height and height % rows == 0
    elif relation == 'does_not_divide':
        rows = next(n for n in range(2, height) if height % n)
        assert rows < height and height % rows
    else:
        rows = height + 1
    return rows


def joined_frame(directory, rows):
    '''A horizontal concat shaped like the core join: a Parquet scan beside a CSV scan's casts.'''
    weights = ('PERWT', 'REPWTP1')
    pl.DataFrame(
        {
            'source_row': list(range(rows)),
            'code': [None if i % 3 == 0 else f'{i:04d}' for i in range(rows)],
            'candidates': [[f'a{i}', f'b{i}'] for i in range(rows)],
            'PERWT': [float(i) for i in range(rows)],
            'REPWTP1': [float(-i) for i in range(rows)],
        },
        schema={
            'source_row': pl.UInt64,
            'code': pl.String,
            'candidates': pl.List(pl.String),
            'PERWT': pl.Float64,
            'REPWTP1': pl.Float64,
        },
    ).write_parquet(directory / 'companion.parquet', row_group_size=4)
    pl.DataFrame(
        {'PERWT': [f'{i}.25' for i in range(rows)], 'REPWTP1': [f'-{i}.5' for i in range(rows)]},
        schema={'PERWT': pl.String, 'REPWTP1': pl.String},
    ).write_csv(directory / 'raw.csv')
    raw = pl.scan_csv(directory / 'raw.csv', infer_schema=False, null_values='')
    return pl.concat(
        [
            pl.scan_parquet(directory / 'companion.parquet').select(pl.exclude(weights)),
            raw.select(pl.col(w).cast(pl.Decimal(38, 2)) for w in weights),
        ],
        how='horizontal',
    )


@pytest.mark.parametrize(
    ('rows', 'part_rows', 'heights'),
    [
        (10, 5, [5, 5]),
        (10, 3, [3, 3, 3, 1]),
        (10, 1, [1] * 10),
        (10, 25, [10]),
        (0, 4, [0]),
    ],
    ids=['divides', 'does_not_divide', 'one_row', 'larger', 'empty'],
)
def test_core_parts_read_as_the_joined_frame(sample, tmp_path, rows, part_rows, heights):
    sources = tmp_path / 'sources'
    sources.mkdir()
    frame = joined_frame(sources, rows)
    expected = frame.collect()
    parts = tmp_path / 'scratch' / sample.CORE_PARTS
    parts.parent.mkdir()
    scanned = sample.write_parts(frame, rows, parts, part_rows=part_rows)
    files = sorted(parts.iterdir())
    assert [f.name for f in files] == [f'part-{i:06d}.parquet' for i in range(len(heights))]
    assert [pl.read_parquet(f).height for f in files] == heights
    # The scan reads only the parts, not the sources they were sliced from.
    shutil.rmtree(sources)
    result = scanned.collect()
    assert result.schema == expected.schema
    assert result.schema['PERWT'] == pl.Decimal(38, 2)
    assert result.equals(expected)


def test_core_parts_refuse_a_slice_short_of_the_row_count(sample, tmp_path):
    frame = joined_frame(tmp_path, 10)
    with pytest.raises(ValueError, match='core part row count differs'):
        sample.write_parts(frame, 12, tmp_path / sample.CORE_PARTS, part_rows=5)


def test_core_parts_refuse_an_existing_directory(sample, tmp_path):
    frame = joined_frame(tmp_path, 4)
    (tmp_path / sample.CORE_PARTS).mkdir()
    with pytest.raises(FileExistsError):
        sample.write_parts(frame, 4, tmp_path / sample.CORE_PARTS, part_rows=2)


@pytest.mark.parametrize('relation', ['divides', 'does_not_divide', 'larger'])
def test_materialized_core_equals_the_joined_frame(chain, sample, tmp_path, relation):
    mapping, inputs = selected(sample, chain)
    (tmp_path / 'materialized').mkdir()
    (tmp_path / 'joined').mkdir()
    joined, joined_summary = sample.estimates.prepare_sources(
        chain['data_dir'], mapping, sample.core_only(inputs), tmp_path / 'joined'
    )
    expected = joined[0].collect()
    assert expected.height >= 3
    # Each part is a slice, and the slice must reach both scans of the horizontal concat, or a
    # part would read every row and the footprint would not follow the part size.
    assert joined[0].slice(1, 2).explain().count('SLICE: Positive { offset: 1, len: 2 }') == 2
    part_rows = part_rows_for(relation, expected.height)
    core, summary = sample.prepare_core(
        chain['data_dir'], mapping, inputs, tmp_path / 'materialized', part_rows=part_rows
    )
    parts = sorted((tmp_path / 'materialized' / sample.CORE_PARTS).iterdir())
    assert len(parts) == -(-expected.height // part_rows)
    # The returned frame reads only the Parquet parts, not the scratch CSV they were built from.
    (tmp_path / 'materialized' / 'acs-core.csv').unlink()
    materialized = core[0].collect()
    assert materialized.schema == expected.schema
    assert materialized.equals(expected)
    assert core[1:] == joined[1:]
    assert summary == joined_summary and list(summary) == ['acs/core']


def test_sampled_rows_equal_the_full_independent_calculation(
    chain, sample, independent, tmp_path
):
    # V1: the subset path and the full calculation run the same code on the same persons, so
    # the rows of the sampled groups are exactly equal, with no tolerance.
    frames = prepared(sample, chain, independent, tmp_path / 'core')
    full, registry, counties, factors = (
        independent[n] for n in ('full', 'registry', 'counties', 'factors')
    )
    seen = {'views': set(), 'residual_products': 0, 'dropped': 0, 'strict': 0}
    for product in registry:
        product_id = product['product_id']
        summary = independent['summary'].filter(pl.col('product_id') == product_id)
        everything = {
            sample.Group(*pair) for pair in summary.select('unit_a_type', 'unit_a').iter_rows()
        }
        ranked = sorted(
            everything, key=lambda g: sample.group_rank(sample.DEFAULT_SEED, product_id, g)
        )
        drawn = {s.group for s in independent['drawn'].get(product_id, [])}
        # Strict subsets too: the lowest-ranked group alone, so the filter and the dropping of
        # partial allocated destinations are exercised even where k=5 draws a product in full,
        # and no group, so a filter that ignored the groups would return rows.
        for groups in (drawn, set(ranked[:1]), set()):
            rows, residuals, origins, sources = subset_rows(
                sample, independent, frames, product, groups
            )
            expected = full_rows(sample, full, product, groups)
            for table in ('target_support', 'replicate_estimates', 'targets'):
                assert ordered(rows[table]) == ordered(expected[table]), (product_id, table)
            if groups:
                seen['views'].add(product['view'])
                assert rows['target_support']
                seen['strict'] += groups < everything
            if product['view'] == 'allocated_msa':
                expected_residuals = [
                    r
                    for r in full['allocation_residuals']
                    if r['product_id'] == product_id and r['workplace_unit'] in origins
                ]
                assert ordered(residuals) == ordered(expected_residuals), product_id
                seen['residual_products'] += bool(residuals)
            if product['view'].startswith('allocated') and groups:
                # Destinations that the subset's origins also reach are partial there; the
                # comparison above shows that they were dropped.
                reached = sample.allocated_census(sources, product['view'], factors, counties)
                seen['dropped'] += bool(reached - groups)
    assert seen['views'] == {'observed', 'canonical', 'allocated_county', 'allocated_msa'}
    assert seen['strict'] > 0
    assert seen['residual_products'] > 0
    assert seen['dropped'] > 0


def test_census_equals_the_full_calculation_group_keys(chain, sample, independent, tmp_path):
    frames = prepared(sample, chain, independent, tmp_path / 'core')
    base, core, codes, usable = frames
    full, registry = independent['full'], independent['registry']
    nodes, counties, factors = (independent[n] for n in ('nodes', 'counties', 'factors'))
    views = set()
    for product in registry:
        if product['view'].startswith('allocated'):
            observed = sample.observed_for(product, registry)
            observed_census = sample.native_subset(
                base, core, observed, nodes, codes, usable, set()
            )[2]
            # The origins of `allocation` are the observed `unit_a`, typed as work PUMAs.
            assert {g.unit_a_type for g in observed_census} <= {'work_migration_puma'}
            census = sample.allocated_census(observed_census, product['view'], factors, counties)
        else:
            census = sample.native_subset(base, core, product, nodes, codes, usable, set())[2]
        expected = {
            sample.Group(r['unit_a_type'], r['unit_a'])
            for r in full['target_support']
            if r['product_id'] == product['product_id']
        }
        assert census == expected, product['product_id']
        if census:
            views.add(product['view'])
    assert views == {'observed', 'canonical', 'allocated_county', 'allocated_msa'}


def test_observed_for_requires_exactly_one_match(sample):
    registry = sample.estimates.products()
    allocated = [p for p in registry if p['view'].startswith('allocated')]
    assert len(allocated) == 16
    for product in allocated:
        observed = sample.observed_for(product, registry)
        assert observed['view'] == 'observed'
        assert all(observed[n] == product[n] for n in sample.COMPARISON_FIELDS)
    duplicated = [*registry, dict(sample.observed_for(allocated[0], registry), product_id='x')]
    for bad in (duplicated, [p for p in registry if p['view'] != 'observed']):
        with pytest.raises(sample.Refusal) as caught:
            sample.observed_for(allocated[0], bad)
        assert caught.value.reason == 'product_mapping'


def test_destination_rules_follow_allocation(sample):
    counties = {
        'c1': {'cbsa_type': 'metropolitan', 'cbsa_id': 'm1'},
        'c2': {'cbsa_type': 'micropolitan', 'cbsa_id': 'u1'},
        'c3': {'cbsa_type': 'metropolitan', 'cbsa_id': 'm1'},
        'c4': {'cbsa_type': None, 'cbsa_id': None},
    }
    factors = {
        'p1': [('c1', 0.5), ('c2', 0.5), ('c4', 0.0)],
        'p2': [('c3', 1.0)],
        'p3': [('c4', 1.0)],
    }
    group = sample.Group
    assert sample.origins_for('allocated_county', {group('county', 'c1')}, factors, counties) == {
        'p1'
    }
    # A zero factor is not a route.
    assert sample.origins_for('allocated_county', {group('county', 'c4')}, factors, counties) == {
        'p3'
    }
    assert sample.origins_for('allocated_msa', {group('cbsa', 'm1')}, factors, counties) == {
        'p1',
        'p2',
    }
    # Only metropolitan counties route to a CBSA, and the key is the pair, not the ID alone.
    assert sample.origins_for('allocated_msa', {group('cbsa', 'u1')}, factors, counties) == set()
    assert sample.origins_for('allocated_msa', {group('county', 'm1')}, factors, counties) == set()
    observed = {group('work_migration_puma', o) for o in ('p1', 'p3')}
    assert sample.allocated_census(observed, 'allocated_county', factors, counties) == {
        group('county', 'c1'),
        group('county', 'c2'),
        group('county', 'c4'),
    }
    assert sample.allocated_census(observed, 'allocated_msa', factors, counties) == {
        group('cbsa', 'm1')
    }


def test_group_filter_keys_on_the_pair(sample):
    frame = pl.LazyFrame(
        {'unit_a_type': ['county', 'cbsa', 'county'], 'unit_a': ['X', 'X', 'Y'], 'n': [1, 2, 3]}
    )
    kept = sample.in_groups(frame, {sample.Group('county', 'X')}).collect()
    assert kept['n'].to_list() == [1]
    assert sample.in_groups(frame, set()).collect().height == 0


def test_failed_conservation_on_the_subset_raises(sample, monkeypatch):
    def allocation(native, product, factors, counties, *, measurements=None):
        measurements.append({'status': 'fail'})
        return {}, []

    monkeypatch.setattr(sample.estimates, 'allocation', allocation)
    with pytest.raises(ValueError, match='conserve'):
        sample.allocated_subset({}, {}, {}, {}, set(), set())


def test_census_refuses_an_origin_its_factors_do_not_cover(sample):
    counties = {
        'c1': {'cbsa_type': 'metropolitan', 'cbsa_id': 'm1'},
        'c2': {'cbsa_type': None, 'cbsa_id': None},
    }
    factors = {
        'covered': [('c1', 0.25), ('c2', 0.75)],
        'short': [('c1', 0.5), ('c2', 0.25)],
        'empty': [],
    }
    group = sample.Group
    covered = group('work_migration_puma', 'covered')
    expected = {
        'allocated_county': {group('county', 'c1'), group('county', 'c2')},
        'allocated_msa': {group('cbsa', 'm1')},
    }
    for view in sample.ALLOCATED_VIEWS:
        assert sample.allocated_census({covered}, view, factors, counties) == expected[view]
        for origin in ('absent', 'empty', 'short'):
            observed = {covered, group('work_migration_puma', origin)}
            with pytest.raises(ValueError, match='workplace factors do not cover native origin'):
                sample.allocated_census(observed, view, factors, counties)
            # The full calculation refuses the same origin.
            native = {
                ('work_migration_puma', origin, 'acs_industry_category', 'x', 2023): {
                    'weights': [Decimal(1)] * 81,
                    'n': 1,
                    'fraction': 1.0,
                    'flags': set(),
                }
            }
            with pytest.raises(ValueError, match='workplace factors do not cover native origin'):
                sample.estimates.allocation(native, {'view': view}, factors, counties)


@pytest.mark.parametrize('view', ['observed', 'canonical'])
def test_subset_filters_cells_and_baseline_on_the_final_unit(sample, view):
    # The fixture has one group per product, so it cannot tell a filtered baseline from an
    # unfiltered one. Here each group's coverage must be the full coverage of that group only.
    from test_acs_targets_independent_spill import classified_input

    base, core, nodes, codes, usable = classified_input(sample.estimates)
    product = next(
        p
        for p in sample.estimates.products()
        if p['view'] == view and p['family'] == 'staffing_pattern'
    )
    cells, coverage, _ = sample.estimates.expected_native(
        base, core, product, nodes, codes, usable
    )
    census = {sample.Group(*key[:2]) for key in cells}
    covered = {sample.Group(*key[:2]) for key in coverage}
    assert len(census | covered) > 1
    if view == 'canonical':
        # Coverage holds a group with no cell, which the re-keyed baseline must also filter.
        assert covered - census
    for group in sorted(census | covered):
        got_cells, got_coverage, got_census = sample.native_subset(
            base, core, product, nodes, codes, usable, {group}
        )
        assert got_cells == {k: v for k, v in cells.items() if sample.Group(*k[:2]) == group}
        assert got_coverage == {
            k: v for k, v in coverage.items() if sample.Group(*k[:2]) == group
        }
        assert got_census == census


def reconciled(sample, chain, scratch, **options):
    '''Run the child's calculation on the fixture's first build, in a fresh scratch directory.'''
    scratch.mkdir()
    return sample.calculate_and_compare(
        chain['data_dir'],
        chain['bundle'],
        scratch,
        mapping_run=chain['mapping_run'],
        mapping_outputs_sha256=chain['mapping_pin'],
        request=chain['request'],
        seed=sample.DEFAULT_SEED,
        k=5,
        **options,
    )


def fixture_draw(sample, chain):
    '''The group summary of every product and its k=5 draw, from the fixture's first build.'''
    registry = sample.estimates.products()
    support = pl.scan_parquet(chain['bundle'] / 'target_support.parquet')
    summary = sample.group_summary(support, [p['product_id'] for p in registry])
    return summary, sample.draw_sample(summary, seed=sample.DEFAULT_SEED, k=5)


def drawn_row(sample, chain, table, condition):
    '''The first row of `table` that meets `condition`, in a group the k=5 draw takes.

    Returns the row's position in the file, its product and the row. A target row's product is
    the one whose selector matches it.
    '''
    _, drawn = fixture_draw(sample, chain)
    owners = {
        (target, tuple(sorted(fields.items()))): product_id
        for product_id, (target, fields) in sample.target_selector(
            sample.estimates.products()
        ).items()
    }
    frame = pl.read_parquet(chain['bundle'] / (table + '.parquet')).with_row_index('_position')
    for row in frame.filter(condition).iter_rows(named=True):
        if table.startswith('targets_'):
            fields = {n: row[n] for n in ('family', 'vintage', 'sample_set', 'universe')}
            product_id = owners[table, tuple(sorted(fields.items()))]
        else:
            product_id = row['product_id']
        group = sample.Group(row['unit_a_type'], row['unit_a'])
        if group in {s.group for s in drawn.get(product_id, [])}:
            return row.pop('_position'), product_id, row
    raise AssertionError('the fixture has no such row in a drawn group: ' + table)


def changed_row(raw, position, column, change):
    '''The Parquet bytes with one cell changed; the schema and the other rows stay the same.'''
    frame = pl.read_parquet(BytesIO(raw))
    at = pl.int_range(pl.len()) == position
    changed = frame.with_columns(
        pl.when(at)
        .then(change(pl.col(column)))
        .otherwise(pl.col(column))
        .cast(frame.schema[column])
        .alias(column)
    )
    assert changed.schema == frame.schema
    assert changed.filter(~at).equals(frame.filter(~at))
    assert not changed.filter(at).equals(frame.filter(at))
    output = BytesIO()
    changed.write_parquet(output)
    return output.getvalue()


def string_leaves(value):
    if isinstance(value, dict):
        return [s for member in value.values() for s in string_leaves(member)]
    if isinstance(value, list):
        return [s for member in value for s in string_leaves(member)]
    return [value] if isinstance(value, str) else []


def bundle_hashes(bundle):
    return {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in bundle.iterdir()}


def test_fixture_reconciles_equal(chain, sample, tmp_path):
    # V1 end to end: the subset path, the census and the comparison find r5 equal.
    before = bundle_hashes(chain['bundle'])
    body, values = reconciled(sample, chain, tmp_path / 'scratch')
    assert bundle_hashes(chain['bundle']) == before
    assert body['status'] == 'equal'
    assert body['mismatch_count'] == 0 and body['mismatches'] == [] and values == []
    assert body['scope'] == 'full'
    assert body['seed'] == sample.DEFAULT_SEED and body['k'] == 5
    registry = sample.estimates.products()
    summary, _ = fixture_draw(sample, chain)
    group_counts = dict(summary.group_by('product_id').len().iter_rows())
    assert list(body['products']) == [p['product_id'] for p in registry]
    compared = {}
    for product in registry:
        record = body['products'][product['product_id']]
        groups = group_counts.get(product['product_id'], 0)
        random = [s for s in record['sampled'] if 'random' in s['roles']]
        assert len(random) >= min(5, groups)
        assert record['census_size_independent'] == record['census_size_r5'] == groups
        assert [(s['unit_a_type'], s['unit_a']) for s in record['finalize_seconds']] == [
            (s['unit_a_type'], s['unit_a']) for s in record['sampled']
        ]
        for name, rows in record['rows_compared'].items():
            compared[product['view'], name] = compared.get((product['view'], name), 0) + rows
    for view in ('observed', 'canonical', 'allocated_county', 'allocated_msa'):
        for name in ('target_support', 'replicate_estimates', 'targets'):
            assert compared[view, name] > 0, (view, name)
    assert compared['allocated_msa', 'allocation_residuals'] > 0
    assert {view for view, name in compared if name == 'allocation_residuals'} == {
        'allocated_msa'
    }
    assert {'selected_mapping', 'prepare_core', 'reference_facts', 'sample'} <= set(
        body['phases']
    )
    assert sample.value_leaks(body) == []
    json.dumps(body, allow_nan=False)


CONDITIONS = {
    'value': pl.col('measure') == 'forward_share',
    'estimate': pl.col('replicate') == 37,
}
CHANGES = {
    'value': lambda column: column + 0.01,
    'estimate': lambda column: column + 0.01,
    'se': lambda column: column + 1,
    'n_unweighted': lambda column: column + 1,
}


@pytest.mark.parametrize(
    'table, column, view',
    [
        ('targets_observed', 'value', None),
        ('replicate_estimates', 'estimate', 'observed'),
        ('targets_observed', 'se', None),
        ('target_support', 'n_unweighted', 'observed'),
    ],
)
def test_mutation_is_named_by_field(chain, sample, tmp_path, table, column, view):
    # V2: one changed cell in a drawn group is one `value` mismatch on that field and product.
    condition = pl.col(column).is_not_null() & CONDITIONS.get(column, pl.lit(True))
    if view is not None:
        condition &= pl.col('view') == view
    position, product_id, row = drawn_row(sample, chain, table, condition)
    with repinned(
        chain['bundle'],
        table + '.parquet',
        lambda raw: changed_row(raw, position, column, CHANGES[column]),
    ):
        body, values = reconciled(sample, chain, tmp_path / 'scratch')
    logical = 'targets' if table.startswith('targets_') else table
    assert body['status'] == 'unequal'
    assert body['mismatch_count'] == 1 and len(values) == 1
    [mismatch] = body['mismatches']
    assert {n: mismatch[n] for n in ('table', 'product_id', 'field', 'kind')} == {
        'table': logical,
        'product_id': product_id,
        'field': column,
        'kind': 'value',
    }
    assert mismatch['key'] == {n: row[n] for n in sample.COMPARISON_KEYS[logical]}
    assert {n: v for n, v in values[0].items() if n not in ('r5', 'independent')} == mismatch
    # Both sides passed the tolerances before the change; an SE may differ by up to 1e-8.
    assert values[0]['independent'] == pytest.approx(row[column], abs=1e-8)
    expected_r5 = row[column] + (1 if column in ('se', 'n_unweighted') else 0.01)
    assert values[0]['r5'] == pytest.approx(expected_r5, abs=1e-12)
    assert sample.value_leaks(body) == []


def test_removed_group_is_caught_by_the_census(chain, sample, tmp_path):
    support = pl.read_parquet(chain['bundle'] / 'target_support.parquet')
    first = support.filter(pl.col('view') == 'observed').row(0, named=True)
    product_id = first['product_id']
    group = {'unit_a_type': first['unit_a_type'], 'unit_a': first['unit_a']}
    in_group = (
        (pl.col('product_id') == product_id)
        & (pl.col('unit_a_type') == group['unit_a_type'])
        & (pl.col('unit_a') == group['unit_a'])
    )

    def removed(raw):
        frame = pl.read_parquet(BytesIO(raw))
        kept = frame.filter(~in_group)
        assert 0 < kept.height < frame.height
        output = BytesIO()
        kept.write_parquet(output)
        return output.getvalue()

    with repinned(chain['bundle'], 'target_support.parquet', removed):
        body, values = reconciled(sample, chain, tmp_path / 'scratch')
    expected = {
        'table': 'census',
        'product_id': product_id,
        'key': group,
        'field': None,
        'kind': 'missing_in_r5',
    }
    assert body['status'] == 'unequal'
    assert body['mismatches'] == [expected] and body['mismatch_count'] == 1
    assert [
        {n: v for n, v in value.items() if n not in ('r5', 'independent')} for value in values
    ] == [expected]
    record = body['products'][product_id]
    assert record['census_size_r5'] == record['census_size_independent'] - 1
    assert group not in [
        {'unit_a_type': s['unit_a_type'], 'unit_a': s['unit_a']} for s in record['sampled']
    ]


def test_r5_rows_are_read_one_sampled_group_at_a_time(chain, sample, tmp_path, monkeypatch):
    # Full run r1 stopped at the memory limit while it held every sampled group's r5 rows. Each
    # group is read and then compared before the next group's read. The residual order is
    # pinned by `test_residuals_are_read_in_chunks_of_sorted_origins`.
    events, read, compare = [], sample.read_r5_rows, sample.compare_into

    def read_spy(directory, product, groups, *rest):
        events.append(('read', product['product_id'], set(groups)))
        return read(directory, product, groups, *rest)

    def compare_spy(found, table, product_id, *rest):
        if table != 'allocation_residuals':
            events.append(('compare', product_id, table))
        return compare(found, table, product_id, *rest)

    monkeypatch.setattr(sample, 'read_r5_rows', read_spy)
    monkeypatch.setattr(sample, 'compare_into', compare_spy)
    body, values = reconciled(sample, chain, tmp_path / 'scratch')
    assert body['status'] == 'equal' and values == []
    _, drawn = fixture_draw(sample, chain)
    registry = sample.estimates.products()
    selector = sample.target_selector(registry)
    expected = []
    for product in registry:
        product_id = product['product_id']
        tables = ('target_support', 'replicate_estimates', selector[product_id][0])
        for s in drawn.get(product_id, []):
            expected.append(('read', product_id, {s.group}))
            expected += [('compare', product_id, table) for table in tables]
    assert events == expected
    per_product = [len(drawn.get(p['product_id'], [])) for p in registry]
    assert max(per_product) > 1
    for phases in body['phases']['products'].values():
        assert set(phases) == {'calculate', 'read_r5', 'compare'}
        assert all(seconds >= 0 for seconds in phases.values())


def msa_product(sample):
    return next(p for p in sample.estimates.products() if p['view'] == 'allocated_msa')


def residual_row(product, origin, **changes):
    '''One hand-made residual row of `product`: the 13 key fields and the value fields.'''
    row = {
        'source': 'acs',
        'family': 'area_mix',
        'workplace_unit_type': 'work_migration_puma',
        'workplace_unit': origin,
        'code_unit_type': 'acs_industry_category',
        'code_unit': 'feature:acs_industry_category:x',
        'sample_set': product['sample_set'],
        'vintage': product['vintage'],
        'universe': product['base_universe'] + ':' + product['evidence_policy'],
        'product_id': product['product_id'],
        'component_year': 0,
        'replicate': 0,
        'residual_type': 'micropolitan',
        'pool_divisor': 2,
        'weighted_mass': 10.0,
        'n_input_support': 3,
        'fractional_support_mass': 0.5,
        'flags': ['size_gate_pending'],
    }
    return row | changes


def compare_residuals_by_hand(sample, monkeypatch, directory, product, r5, independent, origins):
    '''Run `compare_product` on hand-made residuals of one `allocated_msa` product.

    The subset is replaced and no group is sampled, so only the residuals are read. Returns the
    mismatches, the product's record and, in call order, the events `('read', origins)` of each
    residual read and `('compare', table)` of each comparison.
    '''
    directory.mkdir()
    pl.DataFrame(r5).write_parquet(directory / 'allocation_residuals.parquet')
    subset = sample.Subset({}, {}, set(), independent, origins)
    monkeypatch.setattr(sample, 'product_subset', lambda *args, **kwargs: subset)
    events, read, compare = [], sample.read_r5_residuals, sample.compare_into

    def read_spy(r5_directory, product_id, chunk):
        events.append(('read', list(chunk)))
        return read(r5_directory, product_id, chunk)

    def compare_spy(found, table, *rest):
        events.append(('compare', table))
        return compare(found, table, *rest)

    monkeypatch.setattr(sample, 'read_r5_residuals', read_spy)
    monkeypatch.setattr(sample, 'compare_into', compare_spy)
    registry = sample.estimates.products()
    found = sample.Mismatches(None)
    record, _ = sample.compare_product(
        product,
        [],
        set(),
        found,
        registry=registry,
        selector=sample.target_selector(registry),
        r5_directory=directory,
        context={},
    )
    return found, record, events


def test_residuals_are_read_in_chunks_of_sorted_origins(sample, tmp_path, monkeypatch):
    product = msa_product(sample)
    origins = {'o3', 'o5', 'o1', 'o4', 'o2'}
    rows = [residual_row(product, o, replicate=r) for o in sorted(origins) for r in (0, 1)]
    monkeypatch.setattr(sample, 'RESIDUAL_ORIGIN_CHUNK', 2)
    found, record, events = compare_residuals_by_hand(
        sample, monkeypatch, tmp_path / 'r5', product, rows, rows, origins
    )
    # Each chunk is read and then compared before the next chunk's read.
    compared = ('compare', 'allocation_residuals')
    assert events == [
        ('read', ['o1', 'o2']),
        compared,
        ('read', ['o3', 'o4']),
        compared,
        ('read', ['o5']),
        compared,
    ]
    assert found.count == 0
    assert record['rows_compared'] == {
        'target_support': 0,
        'replicate_estimates': 0,
        'targets': 0,
        'allocation_residuals': 10,
    }


def test_residual_chunks_find_first_last_extra_and_outside_rows(sample, tmp_path, monkeypatch):
    product = msa_product(sample)
    shared = ['o1', 'o2', 'o3', 'o4', 'o5']
    # `o6` is an origin with r5 rows and no independent residual, so it is extra in r5.
    origins = {*shared, 'o6'}
    independent = [residual_row(product, o, replicate=r) for o in shared for r in (0, 1)]
    # An independent residual of an origin outside `origins` sorts first. r5 is read only for
    # the origins, so it is missing in r5 although r5 holds the same row.
    independent.append(residual_row(product, 'o0'))
    changed = {('o1', 1), ('o5', 0)}
    r5 = [
        row | {'weighted_mass': 11.0}
        if (row['workplace_unit'], row['replicate']) in changed
        else row
        for row in independent
    ]
    r5.append(residual_row(product, 'o3', code_unit='feature:acs_industry_category:y'))
    r5.append(residual_row(product, 'o6'))
    r5.append(residual_row(product, 'o9'))
    monkeypatch.setattr(sample, 'RESIDUAL_ORIGIN_CHUNK', 2)
    compare = sample.compare_into
    found, record, events = compare_residuals_by_hand(
        sample, monkeypatch, tmp_path / 'r5', product, r5, independent, origins
    )
    # The oracle is one comparison of all of r5's residual rows of the origins.
    oracle = sample.Mismatches(None)
    keys = sample.COMPARISON_KEYS['allocation_residuals']
    held = [row for row in r5 if row['workplace_unit'] in origins]
    rows = compare(oracle, 'allocation_residuals', product['product_id'], held, independent, keys)
    assert (found.kept, found.values, found.count) == (oracle.kept, oracle.values, oracle.count)
    assert record['rows_compared']['allocation_residuals'] == rows == 13
    assert [(m['kind'], m['field'], m['key']['workplace_unit']) for m in found.kept] == [
        ('missing_in_r5', None, 'o0'),
        ('value', 'weighted_mass', 'o1'),
        ('extra_in_r5', None, 'o3'),
        ('value', 'weighted_mass', 'o5'),
        ('extra_in_r5', None, 'o6'),
    ]
    assert [(v['r5'], v['independent']) for v in found.values if v['kind'] == 'value'] == [
        (11.0, 10.0),
        (11.0, 10.0),
    ]
    # Each read holds at most two origins, in sorted order, `o6` too; `o0` and `o9` are never
    # read.
    reads = [chunk for kind, chunk in events if kind == 'read']
    assert all(0 < len(chunk) <= 2 for chunk in reads) and len(reads) > 1
    flattened = [origin for chunk in reads for origin in chunk]
    assert flattened == sorted(origins) and 'o6' in flattened


def test_product_mapping_must_be_one_to_one(sample):
    registry = sample.estimates.products()
    selector = sample.target_selector(registry)
    assert len(selector) == 50
    msa = next(p for p in registry if p['view'] == 'allocated_msa')
    assert selector[msa['product_id']] == (
        'targets_allocated_area_mix',
        {
            'family': msa['family'],
            'vintage': msa['vintage'],
            'sample_set': msa['sample_set'],
            'universe': msa['base_universe'] + ':' + msa['evidence_policy'],
        },
    )
    county = next(
        p
        for p in registry
        if p['view'] == 'allocated_county'
        and all(p[n] == msa[n] for n in sample.COMPARISON_FIELDS)
    )
    collisions = [
        # Two observed entries with one selector, under different product IDs.
        [registry[0], dict(registry[0], product_id='0' * 64), *registry[2:]],
        # Both allocated views share one table, so a county product that takes the MSA
        # product's vintage collides with it.
        [dict(p, vintage=msa['vintage']) if p is county else p for p in registry],
        # One product short of the 50.
        registry[:-1],
    ]
    for bad in collisions:
        assert len(bad) in (49, 50)
        with pytest.raises(sample.Refusal) as caught:
            sample.target_selector(bad)
        assert caught.value.reason == 'product_mapping'


def test_result_holds_no_value_and_values_file_holds_both(chain, sample, tmp_path):
    # V6: a small cell's exact weight sum is close to person-level data. It reaches only
    # mismatch-values.json, never result.json. The plan asks for a one-person cell, but the
    # synthetic fixture has none: on 2026-11-28 its smallest n_unweighted was 3 over all 340
    # support rows, of which 196 are native rows with exact text. So this takes the smallest
    # drawn native cell, and test_one_person_cell_value_reaches_only_the_values_file covers a
    # one-person cell without the chain.
    exact = pl.col('cell_weight_sum_exact').is_not_null()
    support = pl.read_parquet(chain['bundle'] / 'target_support.parquet').filter(exact)
    smallest = support['n_unweighted'].min()
    assert smallest is not None
    condition = exact & (pl.col('n_unweighted') == smallest)
    position, product_id, row = drawn_row(sample, chain, 'target_support', condition)
    old = row['cell_weight_sum_exact']
    new = str(Decimal(old) + 1)
    with repinned(
        chain['bundle'],
        'target_support.parquet',
        lambda raw: changed_row(raw, position, 'cell_weight_sum_exact', lambda _: pl.lit(new)),
    ):
        body, values = reconciled(sample, chain, tmp_path / 'scratch')
    assert body['mismatch_count'] == 1
    assert sample.value_leaks(body) == []
    assert not {old, new} & set(string_leaves(body))
    control = tmp_path / 'control'
    control.mkdir()
    sample.write_outputs(control, body, values)
    assert sorted(f.name for f in control.iterdir()) == ['mismatch-values.json', 'result.json']
    result = json.loads((control / 'result.json').read_text())
    assert result == body
    assert sample.value_leaks(result) == []
    assert not {old, new} & set(string_leaves(result))
    stored = json.loads((control / 'mismatch-values.json').read_text())
    key = {n: row[n] for n in sample.COMPARISON_KEYS['target_support']}
    [record] = [
        v
        for v in stored
        if v['key'] == key and v['field'] == 'cell_weight_sum_exact' and v['kind'] == 'value'
    ]
    assert record['product_id'] == product_id
    assert (record['r5'], record['independent']) == (new, old)


def test_value_leaks_flags_numbers_and_decimal_strings(sample, tmp_path):
    clean = {
        'mismatches': [{'key': {'unit_a': 'x', 'component_year': 0}}],
        'rows_compared': {'targets': 3},
    }
    assert sample.value_leaks(clean) == []
    assert sample.value_leaks({'cell': 1.5}) == ['cell']
    assert sample.value_leaks({'key': {'sum': '12.50'}}) == ['key.sum']
    # Booleans are not values, unit IDs and pins do not match the pattern, and list items are
    # named by position.
    assert (
        sample.value_leaks(
            {
                'environment': {'python_matches': True},
                'unit_a': 'geography:2025:county:01001',
                'outputs_sha256': 'ab' * 32,
                'seed': 20261128,
                'phases': {'products': {'p': {'calculate': 1.5}}},
                'finalize_seconds': [{'unit_a': 'u', 'seconds': 0.25}],
            }
        )
        == []
    )
    assert sample.value_leaks({'values': [3, '-4', 'x']}) == ['values.0', 'values.1']
    control = tmp_path / 'control'
    control.mkdir()
    with pytest.raises(sample.Refusal) as caught:
        sample.write_outputs(control, {'cell': 1.5}, [{'r5': 1.5}])
    assert caught.value.reason == 'value_leak'
    assert list(control.iterdir()) == []
    sample.write_outputs(control, clean, [{'r5': float('nan'), 'independent': 1.5}])
    assert json.loads((control / 'result.json').read_text()) == clean
    assert json.loads((control / 'mismatch-values.json').read_text()) == [
        {'r5': 'nan', 'independent': 1.5}
    ]
    with pytest.raises(FileExistsError):
        sample.write_outputs(control, clean, [])
    assert json.loads((control / 'mismatch-values.json').read_text()) == [
        {'r5': 'nan', 'independent': 1.5}
    ]


def support_row(**changes):
    row = {
        'view': 'observed',
        'source': 'acs',
        'family': 'area_mix',
        'unit_a_type': 'work_migration_puma',
        'unit_a': 'geography:2020:work_migration_puma:0100100',
        'unit_b_type': None,
        'unit_b': None,
        'measure': 'forward_share',
        'sample_set': 'annual-core-2023-2024',
        'vintage': 'acs-naics2022-puma2020',
        'universe': 'civilian_employed:strict',
        'record_kind': 'denominator_status',
        'component_year': 0,
        'denominator_n_unweighted': 4,
    }
    return row | changes


def test_mismatch_on_denominator_status_row_keeps_null_keys(sample):
    keys = sample.COMPARISON_KEYS['target_support']
    r5 = [support_row(denominator_n_unweighted=5), support_row(component_year=2023)]
    independent = [support_row(), support_row(component_year=2024)]
    mismatches, values, rows = sample.compare_table('target_support', 'p', r5, independent, keys)
    assert rows == 3
    assert [(m['kind'], m['field'], m['key']['component_year']) for m in mismatches] == [
        ('value', 'denominator_n_unweighted', 0),
        ('extra_in_r5', None, 2023),
        ('missing_in_r5', None, 2024),
    ]
    for mismatch in mismatches:
        assert set(mismatch) == {'table', 'product_id', 'key', 'field', 'kind'}
        assert mismatch['table'] == 'target_support' and mismatch['product_id'] == 'p'
        assert list(mismatch['key']) == list(keys)
        stored = json.loads(json.dumps(mismatch))
        assert stored['key']['unit_b_type'] is None and stored['key']['unit_b'] is None
    assert values[0] == {**mismatches[0], 'r5': 5, 'independent': 4}
    assert values[1]['r5'] == r5[1] and values[1]['independent'] is None
    assert values[2]['r5'] is None and values[2]['independent'] == independent[1]


def test_one_person_cell_value_reaches_only_the_values_file(sample, tmp_path):
    # The plan's V6 case: a one-person cell, whose exact sum is that person's weight.
    keys = sample.COMPARISON_KEYS['target_support']
    independent = support_row(
        record_kind='cell',
        unit_b_type='acs_industry_category',
        unit_b='feature:acs_industry_category:x',
        n_unweighted=1,
        cell_weight_sum_exact='137',
    )
    r5 = independent | {'cell_weight_sum_exact': '138'}
    mismatches, values, rows = sample.compare_table(
        'target_support', 'p', [r5], [independent], keys
    )
    body = {
        'status': 'unequal',
        'mismatch_count': len(mismatches),
        'mismatches': mismatches,
        'products': {'p': {'rows_compared': {'target_support': rows}}},
    }
    assert sample.value_leaks(body) == []
    # The guard would catch the values had they reached the result.
    assert sorted(sample.value_leaks({**body, 'mismatches': values})) == [
        'mismatches.0.independent',
        'mismatches.0.r5',
    ]
    control = tmp_path / 'control'
    control.mkdir()
    sample.write_outputs(control, body, values)
    result = json.loads((control / 'result.json').read_text())
    assert result == body
    assert not {'137', '138'} & set(string_leaves(result))
    stored = json.loads((control / 'mismatch-values.json').read_text())
    assert [(v['field'], v['r5'], v['independent']) for v in stored] == [
        ('cell_weight_sum_exact', '138', '137')
    ]


def test_zero_person_support_row_expects_size_gate_pending(sample):
    rows = [
        {'n_unweighted': 0, 'flags': ['b_flag']},
        {'n_unweighted': 0, 'flags': ['a_flag', 'size_gate_pending']},
        {'n_unweighted': 0, 'flags': []},
        {'n_unweighted': 3, 'flags': ['b_flag']},
        {'n_unweighted': 3, 'flags': ['size_gate_pending']},
    ]
    kept = [dict(row, flags=list(row['flags'])) for row in rows]
    assert [r['flags'] for r in sample.expect_size_gate_on_empty_cells(rows)] == [
        ['b_flag', 'size_gate_pending'],
        ['a_flag', 'size_gate_pending'],
        ['size_gate_pending'],
        ['b_flag'],
        ['size_gate_pending'],
    ]
    assert rows == kept


def test_zero_person_ruling_closes_the_flag_mismatch_on_a_hand_made_pair(sample):
    keys = sample.COMPARISON_KEYS['target_support']
    for kind in ('denominator_status', 'cell'):
        r5 = [support_row(record_kind=kind, n_unweighted=0, flags=['size_gate_pending'])]
        raw = [support_row(record_kind=kind, n_unweighted=0, flags=[])]
        before = sample.compare_table('target_support', 'p', r5, raw, keys)[0]
        assert [m['field'] for m in before] == ['flags']
        ruled = sample.expect_size_gate_on_empty_cells(raw)
        assert sample.compare_table('target_support', 'p', r5, ruled, keys)[0] == []


def test_expected_rows_flags_the_zero_person_year_and_only_that_year(sample):
    estimates = sample.estimates
    product = {
        'product_id': 'p',
        'view': 'observed',
        'family': 'area_mix',
        'sample_set': 'annual-core-2023-2024',
        'vintage': 'v',
        'base_universe': 'civilian_employed',
        'evidence_policy': 'strict',
        'pool_divisor': 2,
        'years': [2023, 2024],
    }
    unit = ('work_migration_puma', 'a', 'residence_county', 'b')

    def fact(n, mass, flags):
        weights = [Decimal(mass)] * len(estimates.WEIGHTS)
        return {'weights': weights, 'n': n, 'fraction': 0.0, 'flags': set(flags)}

    cells = {
        (*unit, 0): fact(3, 10, ['q_flag']),
        (*unit, 2023): fact(3, 10, ['q_flag']),
        (*unit, 2024): estimates.zero(),
    }
    rows = sample.expected_rows(cells, {}, product)['target_support']
    by_year = {row['component_year']: row for row in rows if row['measure'] == 'forward_share'}
    assert by_year[2024]['n_unweighted'] == 0
    assert by_year[2024]['flags'] == ['size_gate_pending']
    assert by_year[2023]['flags'] == ['q_flag']
    assert by_year[0]['flags'] == ['q_flag']


def test_compare_table_tolerances_duplicates_and_target_names(sample):
    keys = sample.COMPARISON_KEYS['targets']
    base = {n: 'x' for n in keys} | {'measure': 'forward_share', 'unit_b': None}
    share = base | {'value': 0.25, 'se': 0.5, 'se_method': 'replicate'}
    close = share | {'value': 0.25 + 1e-13, 'se': 0.5 + 1e-9}
    # Shares within 1e-12 and SEs within 1e-8 are equal; an se_method change is a value.
    assert sample.compare_table('targets_observed', 'p', [close], [share], keys)[:2] == ([], [])
    changed = sample.compare_table(
        'targets_observed', 'p', [close | {'se_method': 'none'}], [share], keys
    )[0]
    assert [(m['table'], m['field'], m['kind']) for m in changed] == [
        ('targets', 'se_method', 'value')
    ]
    total = base | {'measure': 'annual_average_total', 'value': 100.0}
    near = total | {'value': 100.0 + 1e-9}
    # A native total is exact, an allocated total takes the allocated tolerance.
    assert len(sample.compare_table('targets_observed', 'p', [near], [total], keys)[0]) == 1
    assert sample.compare_table('targets_allocated_area_mix', 'p', [near], [total], keys)[0] == []
    duplicated, values, rows = sample.compare_table(
        'targets_canonical', 'p', [share, share], [share], keys
    )
    assert rows == 1
    assert [(m['table'], m['field'], m['kind']) for m in duplicated] == [
        ('targets', None, 'duplicate_key')
    ]
    assert values[0]['r5'] == [share, share] and values[0]['independent'] == [share]


def test_mismatches_are_counted_beyond_the_cap(sample):
    found = sample.Mismatches(2)
    for index in range(3):
        found.add({'kind': 'value', 'index': index}, float(index), None)
    assert found.count == 3
    assert found.kept == [{'kind': 'value', 'index': 0}, {'kind': 'value', 'index': 1}]
    assert found.values == [
        {'kind': 'value', 'index': i, 'r5': float(i), 'independent': None} for i in (0, 1)
    ]
    unlimited = sample.Mismatches(None)
    for index in range(3):
        unlimited.add({'index': index}, float('inf'), 1.0)
    assert unlimited.count == len(unlimited.kept) == 3
    assert unlimited.values[0] == {'index': 0, 'r5': 'inf', 'independent': 1.0}


def test_unknown_or_empty_products_are_refused_before_any_read(sample, tmp_path):
    # The data directory is empty, so any read before the refusal would raise instead.
    for products in (['0' * 64], []):
        with pytest.raises(sample.Refusal) as caught:
            sample.calculate_and_compare(
                tmp_path,
                tmp_path,
                tmp_path,
                mapping_run='mapping',
                mapping_outputs_sha256='1' * 64,
                request={},
                seed=sample.DEFAULT_SEED,
                k=5,
                products=products,
            )
        assert caught.value.reason == 'products'
    assert list(tmp_path.iterdir()) == []


# Task 5: the supervisor, the limits, the parent and the command.

def test_supervise_stops_at_the_wall_limit(sample, tmp_path):
    outcome = sample.supervise(
        [sys.executable, '-c', 'import time; time.sleep(60)'],
        scratch=tmp_path,
        memory_limit_bytes=sample.MEMORY_LIMIT_BYTES,
        wall_limit_seconds=0.5,
        poll_seconds=0.05,
    )
    assert outcome.stop == 'wall_limit'
    assert outcome.returncode < 0
    assert 0.5 <= outcome.wall_seconds < 30


def test_supervise_stops_at_the_memory_limit(sample, tmp_path):
    outcome = sample.supervise(
        [sys.executable, '-c', 'import time; block = bytearray(256 * 2**20); time.sleep(60)'],
        scratch=tmp_path,
        memory_limit_bytes=64 * 2**20,
        wall_limit_seconds=60,
        poll_seconds=0.05,
    )
    assert outcome.stop == 'memory_limit'
    assert outcome.max_footprint_bytes >= 64 * 2**20
    assert outcome.returncode < 0


def test_supervise_returns_the_exit_and_keeps_the_child_off_the_parent_streams(
    sample, tmp_path, capfd
):
    # The child runs in scratch, and what it prints reaches neither of the parent's streams.
    code = (
        'import sys, time; open("marker", "w").close(); print("out 12.5");'
        ' print("err 12.5", file=sys.stderr); time.sleep(0.3); sys.exit(3)'
    )
    outcome = sample.supervise(
        [sys.executable, '-c', code],
        scratch=tmp_path,
        memory_limit_bytes=sample.MEMORY_LIMIT_BYTES,
        wall_limit_seconds=60,
        poll_seconds=0.05,
    )
    assert (outcome.returncode, outcome.stop) == (3, None)
    assert outcome.max_footprint_bytes > 0
    assert (tmp_path / 'marker').is_file()
    assert capfd.readouterr() == ('', '')


# Supervise a child that sleeps `sys.argv[3]` seconds; print its pid at the first sample, then
# the outcome and whether SIGHUP is still ignored afterwards.
SUPERVISE_UNTIL_SIGNALED = """
import importlib.util, json, signal, sys
from pathlib import Path
spec = importlib.util.spec_from_file_location('supervisor', sys.argv[1])
supervisor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(supervisor)
real, seen = supervisor.phys_footprint, []
def probe(pid):
    if not seen:
        seen.append(pid)
        print(pid, flush=True)
    return real(pid)
supervisor.phys_footprint = probe
outcome = supervisor.supervise(
    [sys.executable, '-c', 'import sys, time; time.sleep(float(sys.argv[1]))', sys.argv[3]],
    scratch=Path(sys.argv[2]), memory_limit_bytes=2**40, wall_limit_seconds=60,
    poll_seconds=0.05)
hup_ignored = signal.getsignal(signal.SIGHUP) == signal.SIG_IGN
print(json.dumps(outcome._asdict() | {'hup_ignored': hup_ignored}), flush=True)
"""


def supervising_wrapper(tmp_path, seconds, *, launcher=()):
    return subprocess.Popen(
        [*launcher, sys.executable, '-c', SUPERVISE_UNTIL_SIGNALED, str(SUPERVISOR),
         str(tmp_path), str(seconds)],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        text=True,
    )  # fmt: skip


@pytest.mark.parametrize('number', [signal.SIGINT, signal.SIGTERM, signal.SIGHUP])
def test_supervise_kills_the_child_on_a_stop_signal(tmp_path, number):
    # The signal goes to a supervising subprocess, never to the pytest process.
    wrapper = supervising_wrapper(tmp_path, 60)
    try:
        child = int(wrapper.stdout.readline())
        wrapper.send_signal(number)
        output, _ = wrapper.communicate(timeout=30)
    finally:
        if wrapper.poll() is None:
            wrapper.kill()
            wrapper.wait()
    assert wrapper.returncode == 0
    outcome = json.loads(output.splitlines()[-1])
    assert outcome['stop'] == 'interrupted' and outcome['returncode'] < 0
    with pytest.raises(ProcessLookupError):
        os.kill(child, 0)


def test_supervise_keeps_an_inherited_sighup_ignore(tmp_path):
    # Long runs start under `nohup`, so SIGHUP arrives ignored. The supervisor must keep it
    # ignored, and so must the child, which inherits the ignore across exec.
    wrapper = supervising_wrapper(tmp_path, 2, launcher=('nohup',))
    try:
        child = int(wrapper.stdout.readline())
        wrapper.send_signal(signal.SIGHUP)
        os.kill(child, signal.SIGHUP)
        output, _ = wrapper.communicate(timeout=30)
    finally:
        if wrapper.poll() is None:
            wrapper.kill()
            wrapper.wait()
    assert wrapper.returncode == 0
    outcome = json.loads(output.splitlines()[-1])
    assert (outcome['stop'], outcome['returncode'], outcome['hup_ignored']) == (None, 0, True)


def always_failing_probe(pids):
    def probe(pid):
        pids.append(pid)
        raise PermissionError(1, 'Operation not permitted')

    return probe


def test_supervise_stops_when_the_footprint_probe_keeps_failing(sample, tmp_path, monkeypatch):
    # Without the probe, the footprint limit cannot hold, so a live child is stopped after
    # `FOOTPRINT_PROBE_LIMIT` failures in a row (the limit of `stage9_guard.py`).
    pids = []
    monkeypatch.setattr(sample.supervisor, 'phys_footprint', always_failing_probe(pids))
    outcome = sample.supervise(
        [sys.executable, '-c', 'import time; time.sleep(60)'],
        scratch=tmp_path,
        memory_limit_bytes=sample.MEMORY_LIMIT_BYTES,
        wall_limit_seconds=60,
        poll_seconds=0.05,
    )
    assert sample.supervisor.FOOTPRINT_PROBE_LIMIT == 3
    assert outcome.stop == 'footprint_probe'
    assert outcome.returncode < 0 and outcome.max_footprint_bytes == 0
    assert outcome.wall_seconds < 30
    assert len(pids) == 3
    with pytest.raises(ProcessLookupError):
        os.kill(pids[0], 0)


def test_probe_errors_on_a_child_that_ended_are_harmless(sample, tmp_path, monkeypatch):
    # The child exits at once. A pass of 2 s leaves the probe one failure before the child ends,
    # and the next poll reaps it, so its exit code stands.
    monkeypatch.setattr(sample.supervisor, 'phys_footprint', always_failing_probe([]))
    outcome = sample.supervise(
        [sys.executable, '-c', 'import sys; sys.exit(4)'],
        scratch=tmp_path,
        memory_limit_bytes=sample.MEMORY_LIMIT_BYTES,
        wall_limit_seconds=60,
        poll_seconds=2.0,
    )
    assert (outcome.returncode, outcome.stop) == (4, None)


# Task 5b: the child's phase markers and the parent's profile of them.

# Mark each phase named after `sys.argv[1]` in that file, each line in two writes 0.15 s apart,
# then hold the phase for 0.3 s. The parent therefore also reads half-written lines.
PHASED_CHILD = """
import json, sys, time
with open(sys.argv[1], 'a', encoding='utf-8') as stream:
    for name in sys.argv[2:]:
        line = json.dumps({'phase': name, 'at': time.monotonic()}) + '\\n'
        stream.write(line[:5])
        stream.flush()
        time.sleep(0.15)
        stream.write(line[5:])
        stream.flush()
        time.sleep(0.3)
"""


def phase_probe(marker, footprints, before):
    '''A footprint stub: the value of the phase on the marker file's last complete line.

    It parses the file on its own, so it does not trust the reader under test. The values must
    rise with the phases: a sample that the parent credits to the next phase at a boundary then
    changes no phase's maximum.
    '''

    def probe(pid):
        try:
            complete = marker.read_text(encoding='utf-8').split('\n')[:-1]
        except FileNotFoundError:
            return before
        return footprints[json.loads(complete[-1])['phase']] if complete else before

    return probe


def test_latest_phase_reads_the_last_complete_known_line(sample, tmp_path):
    latest = sample.supervisor.latest_phase
    marker = tmp_path / sample.supervisor.PHASE_FILE
    assert latest(marker) is None
    marker.write_text('')
    assert latest(marker) is None
    first = json.dumps({'phase': 'selected_mapping', 'at': 1.0}) + '\n'
    marker.write_text(first[:9])
    assert latest(marker) is None
    marker.write_text(first + '{"phase": "prepare_co')
    assert latest(marker) == 'selected_mapping'
    marker.write_text(first + json.dumps({'phase': 'prepare_core:sources', 'at': 2.0}) + '\n')
    assert latest(marker) == 'prepare_core:sources'
    # A malformed line, or a name outside the known phases, is skipped. A key is never checked
    # by `value_leaks`, so a name that could hold a value must not reach the profile. The last
    # case is a byte that is not UTF-8.
    for bad in ('not json', '[1]', '{}', '{"phase": 12.5}', '{"phase": "12.5"}',
                '{"phase": "0123abcd:sum_12"}', '{"phase": "0123abc:compare"}', '\udcff'):
        marker.write_bytes((first + bad + '\n').encode('utf-8', 'surrogateescape'))
        assert latest(marker) == 'selected_mapping', bad
    marker.write_text(first + json.dumps({'phase': '0123abcd:read_r5', 'at': 3.0}) + '\n')
    assert latest(marker) == '0123abcd:read_r5'


def test_supervise_profiles_each_phase_in_order(sample, tmp_path, monkeypatch):
    footprints = {'selected_mapping': 100, 'prepare_core:sources': 200, 'prepare_core:sink': 300}
    marker = tmp_path / sample.supervisor.PHASE_FILE
    monkeypatch.setattr(sample.supervisor, 'phys_footprint', phase_probe(marker, footprints, 10))
    outcome = sample.supervise(
        [sys.executable, '-c', PHASED_CHILD, sample.supervisor.PHASE_FILE, *footprints],
        scratch=tmp_path,
        memory_limit_bytes=sample.MEMORY_LIMIT_BYTES,
        wall_limit_seconds=60,
        poll_seconds=0.02,
    )
    assert (outcome.returncode, outcome.stop) == (0, None)
    # No half-written line became a phase, and the phases keep the order the child reached.
    assert [p.name for p in outcome.phases] == list(footprints)
    assert [p.max_footprint_bytes for p in outcome.phases] == [100, 200, 300]
    assert outcome.max_footprint_bytes == 300
    starts = [p.first_seen for p in outcome.phases]
    assert starts == sorted(starts) and starts[0] > 0
    # Each phase is current for 0.3 s to 0.45 s. The parent sees its first and last poll in it.
    assert all(0.1 <= p.last_seen - p.first_seen < 30 for p in outcome.phases)
    assert outcome.phases[-1].last_seen <= outcome.wall_seconds


def test_failed_probe_credits_no_phase(sample, tmp_path, monkeypatch):
    # A probe error is no sample, so it must not show as a phase with a footprint of 0 bytes.
    # The marker is there before the child starts, so every pass reads the same phase.
    marker = tmp_path / sample.supervisor.PHASE_FILE
    marker.write_text(json.dumps({'phase': 'selected_mapping', 'at': 0.0}) + '\n')
    monkeypatch.setattr(sample.supervisor, 'phys_footprint', always_failing_probe([]))
    outcome = sample.supervise(
        [sys.executable, '-c', 'import time; time.sleep(60)'],
        scratch=tmp_path,
        memory_limit_bytes=sample.MEMORY_LIMIT_BYTES,
        wall_limit_seconds=60,
        poll_seconds=0.05,
    )
    assert (outcome.stop, outcome.max_footprint_bytes, outcome.phases) == (
        'footprint_probe', 0, ()
    )


def parent_options(sample, **changes):
    return {
        'mapping_run': 'mapping',
        'mapping_outputs_sha256': '1' * 64,
        'request': {},
        'seed': sample.DEFAULT_SEED,
        'k': 5,
        'products': None,
        'memory_limit_bytes': sample.MEMORY_LIMIT_BYTES,
        'wall_limit_seconds': sample.WALL_LIMIT_SECONDS,
    } | changes


def refused(control, reason, *, profiled=False):
    '''Assert the one refused `result.json` and no scratch; return the result.

    Its keys are the five of the refusal rule, plus `phases_profile` when `profiled`.
    '''
    assert [f.name for f in control.iterdir()] == ['result.json']
    result = json.loads((control / 'result.json').read_text())
    keys = {'status', 'reason', 'run_id', 'wall_seconds', 'max_footprint_bytes'}
    assert set(result) == keys | ({'phases_profile'} if profiled else set())
    assert (result['status'], result['reason'], result['run_id']) == ('refused', reason, 'first')
    assert not control.with_name(control.name + '.scratch').exists()
    return result


def diagnostic_line(reason, path):
    return f'Stage 26 sampled reconciliation failed: {reason}; run first; path {path}\n'


@pytest.mark.parametrize(
    'changes, reason, path',
    [
        ({'k': 4}, 'input', 'k=4'),
        ({'products': ['0' * 64]}, 'products', '0' * 64),
        ({'products': []}, 'products', 'products'),
    ],
)
def test_parent_refuses_k_and_products_before_any_check(
    sample, tmp_path, monkeypatch, capsys, cli_runner, changes, reason, path
):
    calls = []
    monkeypatch.setattr(sample, 'identity_checks', lambda *a, **kw: calls.append('identity'))
    monkeypatch.setattr(sample, 'supervise', lambda *a, **kw: calls.append('supervise'))
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    code = sample.run(tmp_path, 'first', '0' * 64, control, **parent_options(sample, **changes))
    assert code == 2 and calls == []
    refused(control, reason)
    assert capsys.readouterr().err == diagnostic_line(reason, path)
    if 'k' not in changes:
        return
    # The command has no option check of its own, so it refuses the same way.
    request_file = tmp_path / 'request.json'
    request_file.write_text('{}')
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r2'
    result = cli_runner.invoke(
        sample.app,
        ['reconcile', 'first', '--data-dir', str(tmp_path), '--control-dir', str(control),
         '--outputs-sha256', '0' * 64, '--mapping-run', 'mapping',
         '--mapping-outputs-sha256', '1' * 64, '--request', str(request_file),
         '--random-groups', '4'],
    )  # fmt: skip
    assert result.exit_code == 2 and calls == []
    assert result.stderr == diagnostic_line('input', 'k=4')
    refused(control, 'input')


BODY = {
    'status': 'equal',
    'scope': 'pilot',
    'seed': 20261128,
    'k': 5,
    'products': {},
    'mismatch_count': 0,
    'mismatches': [],
    'phases': {'sample': 0.5},
}
# Each case: what the fake child leaves in scratch, its outcome and the parent's refusal.
CHILD_FAILURES = {
    'memory_limit': ({}, (None, 'memory_limit', 2.0, 3), 'memory_limit'),
    'wall_limit_after_a_body': (
        {'child-body.json': BODY, 'child-values.json': []},
        (-9, 'wall_limit', 2.0, 3),
        'wall_limit',
    ),
    'interrupted': ({}, (-9, 'interrupted', 2.0, 3), 'interrupted'),
    'footprint_probe': ({}, (-9, 'footprint_probe', 2.0, 3), 'footprint_probe'),
    'child_refusal': ({'child-refusal.json': {'reason': 'product_mapping'}}, (2, None, 2.0, 3),
                      'product_mapping'),
    'child_claims_a_parent_reason': ({'child-refusal.json': {'reason': 'pin'}},
                                     (2, None, 2.0, 3), 'input'),
    'crash_without_files': ({}, (1, None, 2.0, 3), 'input'),
    'nonzero_exit_with_a_body': (
        {'child-body.json': BODY, 'child-values.json': []}, (1, None, 2.0, 3), 'input'
    ),
    'body_without_values': ({'child-body.json': BODY}, (0, None, 2.0, 3), 'input'),
    'malformed_body': (
        {'child-body.json': 'not json', 'child-values.json': []}, (0, None, 2.0, 3), 'input'
    ),
    'post_check_pin': (
        {'child-body.json': BODY, 'child-values.json': []}, (0, None, 2.0, 3), 'pin'
    ),
    'post_check_software': (
        {'child-body.json': BODY, 'child-values.json': []}, (0, None, 2.0, 3), 'software'
    ),
}


def fake_child(sample, files, outcome, calls):
    '''A `supervise` that leaves a person-level file and the given child files in scratch.'''

    def supervised(child_argv, *, scratch, memory_limit_bytes, wall_limit_seconds):
        calls.append({'argv': child_argv, 'scratch': scratch, 'limits': (
            memory_limit_bytes, wall_limit_seconds)})
        (scratch / 'core.parquet').write_bytes(b'person-level rows')
        for name, value in files.items():
            text = value if isinstance(value, str) else json.dumps(value)
            (scratch / name).write_text(text)
        return sample.Outcome(*outcome)

    return supervised


def fake_identity(sample, tmp_path, monkeypatch, software):
    record = {'pin': 'pass', 'software_files_checked': len(software)}

    def identity_checks(data_dir, run_id, outputs_sha256, **options):
        return tmp_path / 'r5', {'software': {'files': software}}, record

    monkeypatch.setattr(sample, 'identity_checks', identity_checks)
    return record


@pytest.mark.parametrize('case', list(CHILD_FAILURES))
def test_child_failures_and_post_checks_are_refused_without_scratch(
    sample, tmp_path, monkeypatch, capsys, case
):
    files, outcome, reason = CHILD_FAILURES[case]
    software = {'missing.py': {'sha256': '0' * 64, 'size': 1}} if case.endswith('software') else {}
    fake_identity(sample, tmp_path, monkeypatch, software)
    if case == 'post_check_software':
        monkeypatch.setattr(sample.io.stage8, 'authenticate_bundle', lambda *a: {})
    calls = []
    monkeypatch.setattr(sample, 'supervise', fake_child(sample, files, outcome, calls))
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    code = sample.run(
        tmp_path, 'first', '0' * 64, control, checkout_root=tmp_path, **parent_options(sample)
    )
    assert code == 2 and len(calls) == 1
    result = refused(control, reason)
    assert result['max_footprint_bytes'] == 3
    path = {'pin': tmp_path / 'r5', 'software': tmp_path}.get(reason, control)
    assert capsys.readouterr().err == diagnostic_line(reason, path)


@pytest.mark.parametrize('status, expected', [('equal', 0), ('unequal', 1)])
def test_parent_writes_the_result_from_the_child_body(
    sample, tmp_path, monkeypatch, capsys, status, expected
):
    identity = fake_identity(sample, tmp_path, monkeypatch, {})
    monkeypatch.setattr(sample.io.stage8, 'authenticate_bundle', lambda *a: {})
    body = BODY | {'status': status}
    values = [{'r5': 1.5, 'independent': 1.25}]
    calls = []
    Phase = sample.supervisor.Phase
    phases = (Phase('sample:draw', 0.5, 1.25, 6), Phase('0123abcd:read_r5', 1.5, 1.5, 7))
    monkeypatch.setattr(
        sample,
        'supervise',
        fake_child(
            sample,
            {'child-body.json': body, 'child-values.json': values},
            (0, None, 2.0, 7, phases),
            calls,
        ),
    )
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    # The parent refuses unknown product IDs, so these are two of the registry's.
    products = [p['product_id'] for p in sample.estimates.products()[:2]]
    options = parent_options(sample, products=products, wall_limit_seconds=100.0)
    code = sample.run(tmp_path, 'first', 'ab' * 32, control, checkout_root=tmp_path, **options)
    assert code == expected
    assert capsys.readouterr() == ('', '')
    assert sorted(f.name for f in control.iterdir()) == ['mismatch-values.json', 'result.json']
    assert not control.with_name(control.name + '.scratch').exists()
    result = json.loads((control / 'result.json').read_text())
    assert {n: result[n] for n in body if n != 'phases'} == {
        n: v for n, v in body.items() if n != 'phases'
    }
    assert result['run_id'] == 'first' and result['outputs_sha256'] == 'ab' * 32
    assert result['identity'] == identity
    assert result['post_checks'] == {'pin': 'pass', 'software_differing': []}
    assert result['max_footprint_bytes'] == 7 and result['wall_seconds'] > 0
    assert result['phases']['sample'] == 0.5
    assert {'identity', 'child', 'post_checks'} <= set(result['phases'])
    assert result['phases_profile'] == {
        'sample:draw': {'seconds': 0.75, 'max_footprint_bytes': 6},
        '0123abcd:read_r5': {'seconds': 0.0, 'max_footprint_bytes': 7},
    }
    assert sample.value_leaks(result) == []
    assert json.loads((control / 'mismatch-values.json').read_text()) == values
    [call] = calls
    argv = call['argv']
    assert argv[:4] == [sys.executable, str(SCRIPT), '_child', 'first']
    assert re.search(HOST_PATTERN, ' '.join(argv))
    assert argv[argv.index('--scratch') + 1] == str(call['scratch'])
    assert argv[argv.index('--products') + 1] == ','.join(products)
    memory, wall = call['limits']
    assert memory == sample.MEMORY_LIMIT_BYTES and 0 < wall <= 100.0


INTERRUPTED_IDENTITY = """
import importlib.util, os, signal, sys, time
from pathlib import Path
spec = importlib.util.spec_from_file_location('reconcile_stage9_sample', sys.argv[1])
sample = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sample)
def identity_checks(*args, **kwargs):
    os.kill(os.getpid(), signal.SIGTERM)
    time.sleep(10)
    raise AssertionError('the stop signal did not interrupt the parent')
sample.identity_checks = identity_checks
root = Path(sys.argv[2])
sys.exit(sample.run(
    root, 'first', '0' * 64, root / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1',
    mapping_run='mapping',
    mapping_outputs_sha256='1' * 64, request={}, seed=sample.DEFAULT_SEED, k=5, products=None,
    memory_limit_bytes=sample.MEMORY_LIMIT_BYTES, wall_limit_seconds=sample.WALL_LIMIT_SECONDS))
"""


def test_failing_footprint_probe_is_refused_without_scratch(
    sample, tmp_path, monkeypatch, capsys
):
    # The real supervisor runs a sleeping stand-in for the child, and every probe fails.
    fake_identity(sample, tmp_path, monkeypatch, {})
    pids = []
    monkeypatch.setattr(sample.supervisor, 'phys_footprint', always_failing_probe(pids))
    monkeypatch.setattr(
        sample, 'supervise', functools.partial(sample.supervisor.supervise, poll_seconds=0.05)
    )
    sleeper = [sys.executable, '-c', 'import time; time.sleep(60)']
    monkeypatch.setattr(sample, 'child_command', lambda *args, **kwargs: sleeper)
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    code = sample.run(
        tmp_path, 'first', '0' * 64, control, checkout_root=tmp_path, **parent_options(sample)
    )
    assert code == 2
    result = refused(control, 'footprint_probe')
    assert result['max_footprint_bytes'] == 0
    assert capsys.readouterr().err == diagnostic_line('footprint_probe', control)
    with pytest.raises(ProcessLookupError):
        os.kill(pids[0], 0)


def test_limit_stop_records_the_phases_reached(sample, tmp_path, monkeypatch, capsys):
    # The real supervisor runs a stand-in child that marks three phases in scratch. The stub
    # footprint crosses the 16 GiB limit in the third, as the r1 pilot did at 202 s.
    fake_identity(sample, tmp_path, monkeypatch, {})
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    marker = control.with_name(control.name + '.scratch') / sample.supervisor.PHASE_FILE
    footprints = {
        'selected_mapping': 2**30,
        'prepare_core:sources': 2 * 2**30,
        'prepare_core:sink': 17 * 2**30,
    }
    monkeypatch.setattr(
        sample.supervisor, 'phys_footprint', phase_probe(marker, footprints, 2**20)
    )
    monkeypatch.setattr(
        sample, 'supervise', functools.partial(sample.supervisor.supervise, poll_seconds=0.02)
    )
    argv = [sys.executable, '-c', PHASED_CHILD, sample.supervisor.PHASE_FILE, *footprints]
    monkeypatch.setattr(sample, 'child_command', lambda *args, **kwargs: argv)
    code = sample.run(
        tmp_path, 'first', '0' * 64, control, checkout_root=tmp_path, **parent_options(sample)
    )
    assert code == 2
    result = refused(control, 'memory_limit', profiled=True)
    profile = result['phases_profile']
    assert {name: p['max_footprint_bytes'] for name, p in profile.items()} == footprints
    assert all(set(p) == {'seconds', 'max_footprint_bytes'} for p in profile.values())
    assert all(isinstance(p['seconds'], float) and p['seconds'] >= 0 for p in profile.values())
    assert result['max_footprint_bytes'] == 17 * 2**30
    assert sample.value_leaks(result) == []
    assert capsys.readouterr().err == diagnostic_line('memory_limit', control)


def test_refusal_before_the_child_keeps_the_five_keys(sample, tmp_path, monkeypatch, capsys):
    # No child ran, so no phase was seen, and the refusal keeps the exact five-key shape.
    def identity_checks(*args, **kwargs):
        raise sample.Refusal('pin', tmp_path / 'r5')

    calls = []
    monkeypatch.setattr(sample, 'identity_checks', identity_checks)
    monkeypatch.setattr(sample, 'supervise', lambda *a, **kw: calls.append('supervise'))
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    code = sample.run(
        tmp_path, 'first', '0' * 64, control, checkout_root=tmp_path, **parent_options(sample)
    )
    assert code == 2 and calls == []
    refused(control, 'pin')
    assert capsys.readouterr().err == diagnostic_line('pin', tmp_path / 'r5')


def test_value_leaks_allows_numbers_only_at_the_profile_leaves(sample):
    leaves = {'seconds': 0.5, 'max_footprint_bytes': 7}
    assert sample.value_leaks({'phases_profile': {'sample:draw': leaves}}) == []
    stray = {'seconds': 0.5, 'sum': 1.5}
    assert sample.value_leaks({'phases_profile': {'sample:draw': stray}}) == [
        'phases_profile.sample:draw.sum'
    ]
    assert sample.value_leaks({'phases_profile': {'sample:draw': 3}}) == [
        'phases_profile.sample:draw'
    ]
    assert sample.value_leaks({'phases_profile': {'a': {'b': {'seconds': 1.5}}}}) == [
        'phases_profile.a.b.seconds'
    ]
    assert sample.value_leaks({'phases_profile': {'a': {'seconds': '12.5'}}}) == [
        'phases_profile.a.seconds'
    ]
    # `seconds` is no numeric field outside the profile.
    assert sample.value_leaks({'products': {'p': {'seconds': 1.5}}}) == ['products.p.seconds']


def test_short_product_ids_are_distinct_phase_prefixes(sample):
    # The profile names each product step by the first 8 hex digits of the product ID, so two
    # products that shared them would merge their phases.
    ids = [p['product_id'] for p in sample.estimates.products()]
    assert len(ids) == sample.PRODUCT_COUNT
    assert all(re.fullmatch('[0-9a-f]{64}', i) for i in ids)
    assert len({i[:8] for i in ids}) == len(ids)
    for step in ('native_subset', 'allocated_subset', 'read_r5', 'compare'):
        name = sample.product_phase(ids[0], step)
        assert name == ids[0][:8] + ':' + step
        assert sample.supervisor.PHASE_NAME.fullmatch(name)


def test_stop_signal_outside_the_child_is_refused_and_removes_scratch(tmp_path):
    # SIGTERM reaches the parent during its identity checks, in a subprocess of its own.
    done = subprocess.run(
        [sys.executable, '-c', INTERRUPTED_IDENTITY, str(SCRIPT), str(tmp_path)],
        capture_output=True,
        text=True,
        timeout=120,
    )
    control = tmp_path / 'derived' / 'acs' / 'target-controls' / 'stage26_test_r1'
    assert done.returncode == 2, done.stderr
    assert done.stderr == diagnostic_line('interrupted', control)
    refused(control, 'interrupted')


def child_argv(sample, tmp_path, scratch):
    return sample.child_command(
        tmp_path,
        'first',
        scratch,
        mapping_run='mapping',
        mapping_outputs_sha256='1' * 64,
        request={'codes_run': 'c'},
        seed=7,
        k=5,
        products=['p', 'q'],
    )


def test_child_command_writes_only_the_body_and_values(sample, tmp_path, monkeypatch, cli_runner):
    calls = []
    values = [{'r5': 1.5, 'independent': 1.25}]

    def calculated(data_dir, r5_directory, scratch, **options):
        calls.append((data_dir, r5_directory, scratch, options))
        return BODY, values

    monkeypatch.setattr(sample, 'calculate_and_compare', calculated)
    scratch = tmp_path / 'scratch'
    scratch.mkdir()
    argv = child_argv(sample, tmp_path, scratch)
    assert argv[:3] == [sys.executable, str(SCRIPT), '_child']
    # The arguments after the interpreter and the script, `_child` first.
    result = cli_runner.invoke(sample.app, argv[2:])
    assert result.exit_code == 0, result.output
    assert (result.stdout, result.stderr) == ('', '')
    assert sorted(f.name for f in scratch.iterdir()) == ['child-body.json', 'child-values.json']
    assert json.loads((scratch / 'child-body.json').read_text()) == BODY
    assert json.loads((scratch / 'child-values.json').read_text()) == values
    [(data_dir, r5_directory, got, options)] = calls
    assert (data_dir, got) == (tmp_path, scratch)
    assert r5_directory == tmp_path / 'derived/acs/targets/first'
    assert options == {
        'mapping_run': 'mapping',
        'mapping_outputs_sha256': '1' * 64,
        'request': {'codes_run': 'c'},
        'seed': 7,
        'k': 5,
        'products': ['p', 'q'],
    }


@pytest.mark.parametrize(
    'error, reason',
    [
        ('refusal', 'products'),
        ('value_error', 'input'),
        ('key_error', 'input'),
    ],
)
def test_child_command_turns_a_failure_into_a_refusal_file(
    sample, tmp_path, monkeypatch, cli_runner, error, reason
):
    # A failed conservation or preparation check raises ValueError, whose message may hold a
    # value; the child writes only the reason, and nothing to its streams.
    raised = {
        'refusal': sample.Refusal('products', Path('0' * 64)),
        'value_error': ValueError('sampled allocation does not conserve 12.5'),
        'key_error': KeyError('12.5'),
    }[error]

    def calculated(*args, **kwargs):
        raise raised

    monkeypatch.setattr(sample, 'calculate_and_compare', calculated)
    scratch = tmp_path / 'scratch'
    scratch.mkdir()
    result = cli_runner.invoke(sample.app, child_argv(sample, tmp_path, scratch)[2:])
    assert result.exit_code == 2
    assert (result.stdout, result.stderr) == ('', '')
    assert [f.name for f in scratch.iterdir()] == ['child-refusal.json']
    assert json.loads((scratch / 'child-refusal.json').read_text()) == {'reason': reason}


def run_on_chain(sample, chain, control, **changes):
    options = {
        'mapping_run': chain['mapping_run'],
        'mapping_outputs_sha256': chain['mapping_pin'],
        'request': chain['request'],
        'seed': sample.DEFAULT_SEED,
        'k': 5,
        'products': None,
        'memory_limit_bytes': sample.MEMORY_LIMIT_BYTES,
        'wall_limit_seconds': sample.WALL_LIMIT_SECONDS,
    } | changes
    return sample.run(chain['data_dir'], 'first', chain['pin'], control, **options)


def test_limit_stop_removes_scratch_and_records_refusal(
    chain, sample, tmp_path, monkeypatch, capsys
):
    # The fake supervisor leaves a person-level file in scratch and reports a wall-limit stop.
    calls = []
    monkeypatch.setattr(
        sample, 'supervise', fake_child(sample, {}, (None, 'wall_limit', 1.0, 1), calls)
    )
    control = chain_control(chain)
    assert run_on_chain(sample, chain, control) == 2
    assert len(calls) == 1
    assert not control.with_name(control.name + '.scratch').exists()
    result = refused(control, 'wall_limit')
    assert result['max_footprint_bytes'] == 1
    assert capsys.readouterr().err == diagnostic_line('wall_limit', control)


def test_command_exits_0_on_the_fixture_and_leaves_no_scratch(chain, sample, tmp_path):
    before = bundle_hashes(chain['bundle'])
    request_file = tmp_path / 'request.json'
    request_file.write_text(json.dumps(chain['request']))
    control = chain_control(chain)
    done = subprocess.run(
        [
            sys.executable, str(SCRIPT), 'reconcile', 'first',
            '--data-dir', str(chain['data_dir']),
            '--control-dir', str(control),
            '--outputs-sha256', chain['pin'],
            '--mapping-run', chain['mapping_run'],
            '--mapping-outputs-sha256', chain['mapping_pin'],
            '--request', str(request_file),
            '--random-groups', '5',
        ],
        capture_output=True,
        text=True,
        timeout=600,
    )  # fmt: skip
    assert done.returncode == 0, done.stderr
    assert (done.stdout, done.stderr) == ('', '')
    assert {f.name for f in control.iterdir()} == {'result.json', 'mismatch-values.json'}
    assert not control.with_name(control.name + '.scratch').exists()
    assert bundle_hashes(chain['bundle']) == before
    result = json.loads((control / 'result.json').read_text())
    assert result['status'] == 'equal' and result['scope'] == 'full'
    assert result['max_footprint_bytes'] > 0
    assert result['post_checks'] == {'pin': 'pass', 'software_differing': []}
    assert result['identity']['pin'] == 'pass'
    assert sample.value_leaks(result) == []
    assert json.loads((control / 'mismatch-values.json').read_text()) == []


def test_running_child_is_visible_to_the_host_pgrep(chain, sample, tmp_path, monkeypatch):
    # The first footprint sample comes right after the child starts, so the child is alive.
    real, listed = sample.supervisor.phys_footprint, []

    def probe(pid):
        if not listed:
            found = [
                subprocess.run(
                    ['pgrep', '-f', pattern], capture_output=True, text=True, timeout=30
                ).stdout.split()
                for pattern in ('reconcile_stage9', HOST_PATTERN)
            ]
            listed.append((pid, found))
        return real(pid)

    monkeypatch.setattr(sample.supervisor, 'phys_footprint', probe)
    control = chain_control(chain)
    assert run_on_chain(sample, chain, control) == 0
    [(pid, found)] = listed
    assert all(str(pid) in pids for pids in found)


def test_child_marks_each_phase_and_the_parent_profiles_them(chain, sample, tmp_path, monkeypatch):
    registry = sample.estimates.products()
    expected = [
        'selected_mapping',
        'prepare_core:sources',
        'prepare_core:sink',
        'reference_facts',
        'sample:group_summary',
        'sample:draw',
    ]
    for product in registry:
        allocated = product['view'] in sample.ALLOCATED_VIEWS
        steps = ('native_subset', *(('allocated_subset',) if allocated else ()), 'read_r5',
                 'compare')
        expected += [product['product_id'][:8] + ':' + step for step in steps]
    assert all(sample.supervisor.PHASE_NAME.fullmatch(name) for name in expected)
    # The child: every phase, in order, one line each, from a direct calculation.
    scratch = tmp_path / 'scratch'
    reconciled(sample, chain, scratch)
    lines = [json.loads(line) for line in (scratch / sample.CHILD_PHASES).read_text().splitlines()]
    assert [line['phase'] for line in lines] == expected
    assert all(set(line) == {'phase', 'at'} for line in lines)
    times = [line['at'] for line in lines]
    assert times == sorted(times)
    # The parent: the fixture's child runs in about 2 s, so it polls every 5 ms here. A phase
    # shorter than a poll may be missing, so only the phases that took at least 10 polls in the
    # direct calculation must be there. On 2026-11-28 only `selected_mapping` took 0.1 s or more.
    poll = 0.005
    long = {line['phase'] for line, end in zip(lines, times[1:]) if end - line['at'] >= 10 * poll}
    assert long
    monkeypatch.setattr(
        sample, 'supervise', functools.partial(sample.supervisor.supervise, poll_seconds=poll)
    )
    control = chain_control(chain)
    assert run_on_chain(sample, chain, control) == 0
    result = json.loads((control / 'result.json').read_text())
    profile = result['phases_profile']
    assert long <= set(profile) <= set(expected), sorted(long - set(profile))
    assert all(set(p) == {'seconds', 'max_footprint_bytes'} for p in profile.values())
    assert all(p['seconds'] >= 0 and p['max_footprint_bytes'] > 0 for p in profile.values())
    assert max(p['max_footprint_bytes'] for p in profile.values()) <= result['max_footprint_bytes']
    assert sample.value_leaks(result) == []
