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
from decimal import Decimal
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
    if not product['view'].startswith('allocated'):
        cells, coverage, _ = sample.native_subset(
            base, core, product, nodes, codes, usable, groups
        )
        return sample.expected_rows(cells, coverage, product), [], set(), set()
    observed = sample.observed_for(product, independent['registry'])
    origins = sample.origins_for(product['view'], groups, factors, counties)
    native, _, _ = sample.native_subset(
        base,
        core,
        observed,
        nodes,
        codes,
        usable,
        {sample.Group('work_migration_puma', origin) for origin in origins},
    )
    cells, residuals = sample.allocated_subset(
        native, product, factors, counties, groups, origins
    )
    sources = {sample.Group(*key[:2]) for key in native}
    return sample.expected_rows(cells, {}, product), residuals, origins, sources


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


def test_materialized_core_equals_the_joined_frame(chain, sample, tmp_path):
    mapping, inputs = selected(sample, chain)
    (tmp_path / 'materialized').mkdir()
    (tmp_path / 'joined').mkdir()
    core, summary = sample.prepare_core(
        chain['data_dir'], mapping, inputs, tmp_path / 'materialized'
    )
    joined, joined_summary = sample.estimates.prepare_sources(
        chain['data_dir'], mapping, sample.core_only(inputs), tmp_path / 'joined'
    )
    assert (tmp_path / 'materialized' / 'core.parquet').is_file()
    # The returned frame reads only the Parquet copy, not the scratch CSV it was built from.
    (tmp_path / 'materialized' / 'acs-core.csv').unlink()
    materialized, expected = core[0].collect(), joined[0].collect()
    assert materialized.height > 0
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
