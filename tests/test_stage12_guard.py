'''Resource and scientific gates for the Stage 12 ACS pilot, using synthetic sources only.'''

import json
import os
import shutil
import sys
import time
from dataclasses import replace
from pathlib import Path

import polars as pl
import pytest
from test_stage9_guard import make_repository
from worker_profile_fixtures import seed_profiles, seed_stage12_chain

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import stage12_guard as guard  # noqa: E402

GIB = 2 ** 30


@pytest.fixture
def host(tmp_path):
    repo = make_repository(tmp_path / 'checkout')
    root = tmp_path / 'data'
    root.mkdir()
    selector = tmp_path / 'acs.json'
    selector.write_text('{}')
    return dict(repository=repo, data_dir=root, selection=selector, control=tmp_path / 'new',
                operation='pilot', run='fixture', pin=None)


def free(_):
    return 500 * GIB


def safe_probes():
    return guard.stage9.Probes(lambda _: 1024, free, time.monotonic)


def test_selection_preserves_original_positions_in_interleaved_years():
    frame = pl.DataFrame({'period': ['2023', '2024'] * 5, 'source_row': list(range(10))})
    positions, counts = guard.positions_by_year(frame.lazy(), 3)
    assert positions == {0, 4, 8, 1, 5, 9}
    assert counts == {'2023': 5, '2024': 5}
    assert guard.positions_by_year(frame.lazy(), 50000)[0] == set(range(10))
    assert guard.SAMPLE_PER_YEAR == 50_000


def test_group_winners_use_eligible_positions_distinct_values_and_typed_ties():
    values = [('z', 10, 3), ('a', 10, 2), ('b', 4, 4), ('c', 5, 4)]
    groups = {('civilian_employed', 'industry', 'strict', u): dict(
        eligible_positions=n, distinct_values=k) for u, n, k in values}
    a, b, c, z = sorted(groups)
    assert guard.winners(groups) == [a, b]
    assert guard.winners({z: groups[z], a: groups[a]}) == [a, z]
    assert guard.winners({c: groups[c]}) == [c]


@pytest.mark.parametrize('fault,operation,reason', [
    ('footprint', 'pilot', 'footprint'), ('unreadable', 'verify', 'footprint_probe'),
    ('data49', 'reconcile', 'disk_soft'), ('temp49', 'pilot', 'disk_soft'),
    ('data19', 'verify', 'disk_hard'), ('temp19', 'reconcile', 'disk_hard'),
    ('deadline', 'pilot', 'deadline')])
def test_limits_stop_live_child_during_final_sort(host, fault, operation, reason):
    control = host['control']
    if operation in ('verify', 'reconcile'):
        directory = guard.bundle.run_directory(host['data_dir'], 'acs', host['run'])
        directory.mkdir(parents=True)
        (directory / 'outputs.json').write_text('{}')
        host['pin'] = guard.digest(directory / 'outputs.json')
    host['operation'] = operation
    def footprint(pid):
        assert pid != os.getpid()
        if (control / 'phase').exists():
            if fault == 'footprint':
                return 24 * GIB
            if fault == 'unreadable':
                raise OSError('unreadable fixture')
        return 1024

    def space(path):
        volume = 'data' if path.is_relative_to(host['data_dir']) else 'temp'
        if (control / 'phase').exists() and fault.startswith(volume):
            return int(fault[len(volume):]) * GIB
        return free(path)
    def clock():
        return time.monotonic() + (48 * 3600 if fault == 'deadline' and
                                   (control / 'phase').exists() else 0)
    child = [sys.executable, '-c', "import sys,time; from pathlib import Path; "
             "Path(sys.argv[1], 'phase').write_text('final_sort'); time.sleep(30)", str(control)]
    limits = replace(guard.Limits(), disk_interval=0.01, footprint_interval=0.01)
    result = guard.supervise(**host, limits=limits, probes=guard.stage9.Probes(
        footprint, space, clock), child_prefix=child)
    assert result['stop_reason'] == reason and not result['success']
    assert result['last_phase'] == 'final_sort' and result['exit_code'] < 0
    assert result['footprint_peak_bytes'] >= 1024
    assert (control / 'result.json').is_file()


def test_build_refuses_launch_floor_before_creating_control(host):
    host['operation'] = 'build'
    probes = guard.stage9.Probes(lambda _: 1, lambda _: 349 * GIB, time.monotonic)
    with pytest.raises(guard.Refusal, match='launch floor'):
        guard.supervise(**host, probes=probes)
    assert not host['control'].exists()


@pytest.mark.parametrize('fault', ['used', 'inside', 'symlink', 'dirty', 'pin', 'no_pilot'])
def test_control_checkout_and_detached_pins(host, fault):
    if fault == 'used':
        host['control'].mkdir()
    elif fault == 'inside':
        parent = host['data_dir'] / guard.bundle.ROOTS['acs']
        parent.mkdir(parents=True)
        host['control'] = parent / 'wrong'
    elif fault == 'symlink':
        alias = host['control'].parent / 'alias'
        alias.symlink_to(host['control'].parent, target_is_directory=True)
        host['control'] = alias / 'nested'
    elif fault == 'dirty':
        (host['repository'] / 'untracked').touch()
    elif fault == 'no_pilot':
        host['operation'] = 'build'
    else:
        host['operation'] = 'verify'
    with pytest.raises(guard.Refusal):
        guard.supervise(**host, probes=safe_probes())
    assert not (host['control'] / 'launch.json').exists()


def test_projection_combines_volumes_and_requires_evidence():
    # Each phase needs two simultaneous scratch sets in addition to retained output.
    base = dict(footprint=2 * GIB, data_bytes=3 * GIB, temp_bytes=4 * GIB)
    def allowed(same, data=60, temp=60, **change):
        return guard.permits(dict(base, **change), dict(data=data * GIB, temp=temp * GIB),
                             same, guard.Limits())
    assert allowed(False, 53, 54) and allowed(True, 57, 57)
    assert not allowed(True, 56, 56) and not allowed(False, 52, 100)
    assert not allowed(False, 100, 53) and not allowed(False, footprint=24 * GIB)
    assert not allowed(False, footprint=0)


@pytest.fixture(scope='module')
def measured(tmp_path_factory):
    home = tmp_path_factory.mktemp('guard-science')
    with pytest.MonkeyPatch.context() as patch:
        case = seed_stage12_chain(home, patch)
    control = home / 'pilot'
    control.mkdir()
    from embedding_data import worker_profile_estimation as estimation
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(estimation, 'SOURCE_BATCH', 1)
        patch.setattr(estimation, 'MERGE_FAN_IN', 2)
        result = guard.measure_pilot(case.root, case.acs, control)
    return case, control, result


def test_pilot_measures_real_spills_compares_all_estimates_and_keeps_only_aggregates(measured):
    case, control, result = measured
    assert sum(result['available_rows'].values()) == sum(result['selected_rows'].values()) == 4
    assert len(result['selected_groups']) == 1
    group, = result['selected_groups']
    assert [group[k] for k in ('eligible_positions', 'distinct_values', 'largest_tie')] == [
        4, 3, 2]
    for domain in ('slice', 'wage_groups'):
        evidence = result[domain]
        check = evidence['independent_comparison']
        assert check['status'] == 'equal' and check['missing_keys'] == check['extra_rows'] == 0
        assert check['expected']['profile_replicates'] == evidence['tables']['replicates'] > 0
        assert evidence['tables']['support'] and evidence['report_bytes'] > 0
    assert result['wage_groups']['tables']['replicates'] == 3 * 80
    metrics = result['resources']
    assert metrics['leaf_spills'] > 1 and metrics['merge_spills'] > 0
    assert metrics['max_merge_readers'] == 2 and metrics['largest_merged_tie'] >= 2
    assert metrics['replicate_blocks'] >= 11 and metrics['max_scanner_rows'] == 1
    assert metrics['peak_scratch_bytes'] > metrics['peak_spill_bytes'] > 0
    buffers = metrics['buffers_by_phase']['slice_estimate']
    assert buffers['merge_readers'] == 2 and buffers['merge_writers'] == 1
    assert buffers['sqlite_caches'] == 2 and buffers['simultaneous_bytes'] > 2 * (8 << 20)
    assert metrics['buffers_by_phase']['slice_final_sort']['report_writers'] == 1
    assert metrics['buffers_by_phase']['slice_report']['report_readers'] >= 2
    assert metrics['phases']['wage_groups_estimate']['largest_merged_tie'] == 2
    assert result['projection']['full_table_row_bounds']['replicates'] == result[
        'slice']['tables']['replicates']
    assert metrics['phases']['slice_report']['footprint_bytes'] > 0
    for phase in ('slice_estimate', 'slice_independent'):
        assert metrics['phases'][phase]['fixed_workspace_bytes'] > 0
        assert metrics['phases'][phase]['variable_workspace_bytes'] > 0
    assert metrics['phases']['slice_independent_alignment']['variable_workspace_bytes'] > 0
    assert metrics['phases']['wage_groups_final_sort']['scratch_bytes'] > 0
    assert result['projection']['footprint'] >= metrics['peak_footprint_bytes'] > 0
    assert result['projection']['data_bytes'] > 0 and result['projection']['temp_bytes'] > 0
    assert not (case.root / guard.bundle.ROOTS['acs']).exists()
    assert not list(control.rglob('*.parquet')) and not list(control.rglob('*.sqlite'))


@pytest.mark.parametrize('changed', ['missing', 'exact', 'missingness'])
def test_independent_comparison_detects_bad_producer_rows(tmp_path, changed):
    from test_acs_worker_profiles import inputs

    from embedding_data import worker_profile_estimation as estimation
    parts = estimation.write_distributions(inputs([10, 20], [1, 1], [1, -1]),
                                           design='acs', scratch=tmp_path)
    tables = ('targets', 'support', 'replicates')
    expected = [(t, r) for t in tables for r in pl.read_parquet(parts[t]).to_dicts()]
    file = parts['replicates']
    frame = pl.read_parquet(file)
    if changed == 'missing':
        frame = frame.slice(1)
    else:
        field, new = (('denominator_sum_exact', '0.0001') if changed == 'exact'
                      else ('estimate', 0.))
        frame = frame.with_columns(pl.when(pl.col('replicate') == 1).then(pl.lit(new))
                                   .otherwise(pl.col(field)).alias(field))
    frame.write_parquet(file)
    assert guard.compare_domain(iter(expected), tmp_path, tmp_path)['status'] == 'unequal'


def test_stopped_build_child_cannot_publish_prepared_directory(host, monkeypatch):
    host['operation'] = 'build'
    monkeypatch.setattr(guard, 'require_pilot', lambda *args: None)
    final = guard.bundle.run_directory(host['data_dir'], 'acs', host['run'])
    control = host['control']
    child = [sys.executable, '-c',
             'from pathlib import Path; import sys,json,time; '
             'p=Path(sys.argv[1]); p.mkdir(parents=True); '
             "p.joinpath('outputs.json').write_text('{}'); "
             "Path(sys.argv[2], 'phase').write_text('final_sort'); time.sleep(30)",
             str(final) + '.part', str(control)]
    def footprint(_):
        return (24 * GIB) if (control / 'phase').exists() else 1
    watched = guard.supervise(**host, child_prefix=child, probes=guard.stage9.Probes(
        footprint, free, time.monotonic), limits=replace(guard.Limits(), footprint_interval=.01))
    assert watched['stop_reason'] == 'footprint' and not final.exists()
    assert final.with_name(final.name + '.part').exists()



def test_guard_dispatches_all_real_operations_and_stops_real_build_sort(measured, host):
    case, _, _ = measured
    shutil.copytree(case.root, host['data_dir'], dirs_exist_ok=True)
    host['selection'].write_text(json.dumps(case.acs))
    base = host['control'].parent
    host['control'] = base / 'acs-pilot'
    probes = guard.stage9.Probes(guard.stage9.phys_footprint, free, time.monotonic)
    limits = replace(guard.Limits(), footprint_interval=.03, disk_interval=.3)
    result = guard.supervise(**host, probes=probes, limits=limits)
    assert result['success'] and result['footprint_peak_bytes'] > 0
    assert result['peak_rss_bytes'] > 0 and result['elapsed_seconds'] > 0
    host.update(operation='build', control=base / 'stopped-build', run='interrupted')

    def kill_sort(pid):
        if guard.phase_name(host['control']) == 'final_sort_active':
            return 24 * GIB
        return guard.stage9.phys_footprint(pid)

    stopped = guard.supervise(**host, probes=replace(probes, footprint=kill_sort), limits=limits)
    assert not stopped['success'] and stopped['stop_reason'] == 'footprint'
    assert not guard.bundle.run_directory(host['data_dir'], 'acs', 'interrupted').exists()
    host.update(control=base / 'build', run='complete')
    built = guard.supervise(**host, probes=probes, limits=limits)
    assert built['success']
    final = guard.bundle.run_directory(host['data_dir'], 'acs', 'complete')
    assert set(os.listdir(final)) == set(guard.bundle._names('acs')) | {'outputs.json'}
    assert built['outputs_sha256'] == guard.digest(final / 'outputs.json')
    for operation, expected in [('verify', 'verified'), ('reconcile', 'equal')]:
        host.update(operation=operation, pin=built['outputs_sha256'], control=base / operation)
        checked = guard.supervise(**host, probes=probes, limits=limits)
        assert checked['success'] and guard.read(host['control'] / 'response.json')[
            'status'] == expected


def test_soft_stop_grace_escalates_with_live_child(host):
    control = host['control']
    child = [sys.executable, '-c',
             'import sys,time,signal; from pathlib import Path; '
             'signal.signal(signal.SIGTERM, signal.SIG_IGN); '
             "Path(sys.argv[1], 'phase').write_text('report'); time.sleep(30)", str(control)]
    ticks = 0

    def clock():
        nonlocal ticks
        if (control / 'phase').exists():
            ticks += 1
        return time.monotonic() + ticks * 3601

    def space(path):
        return (49 if (control / 'phase').exists() else 500) * GIB

    assert guard.Limits().grace_seconds == 2 * 3600
    result = guard.supervise(**host, child_prefix=child,
                             probes=guard.stage9.Probes(lambda _: 1, space, clock),
                             limits=replace(guard.Limits(), disk_interval=.01,
                                            footprint_interval=.01))
    assert result['stop_reason'] == 'disk_soft' and result['kill_reason'] == 'grace'


def test_projection_refuses_unexercised_native_bounds_and_includes_parent_volume_peaks():
    needed = dict(scanner_rows=100, merge_readers=8, report_rows=8192)
    peak = dict(max_scanner_rows=100, max_merge_readers=8, max_report_rows=8192)
    assert guard.missing_capacity(needed, peak) == []
    assert guard.missing_capacity(needed, dict(peak, max_merge_readers=7)) == ['merge_readers']
    assert guard.missing_capacity(needed, dict(peak, max_report_rows=900)) == ['report_rows']
    assert guard.missing_capacity(needed, dict(peak, max_scanner_rows=33)) == ['scanner_rows']


@pytest.mark.parametrize('fault', ['latched_stop', 'selector_change', 'dirty_checkout'])
def test_parent_withholds_complete_staging_after_late_failure(host, monkeypatch, fault):
    host['operation'] = 'build'
    monkeypatch.setattr(guard, 'require_pilot', lambda *args: None)
    final = guard.bundle.run_directory(host['data_dir'], 'acs', host['run'])
    stage = final.with_name(host['run'] + '.part')
    child = """
import json,shutil,signal,sys,time
from pathlib import Path
stage, control, selector, checkout = map(Path, sys.argv[1:5])
fault, seed = sys.argv[5], Path(sys.argv[6])
sys.path.insert(0, sys.argv[7])
import stage12_guard as guard
stage.parent.mkdir(parents=True)
shutil.copytree(seed, stage)
stop = []
signal.signal(signal.SIGTERM, lambda *_: stop.append(True))
response = dict(run_id='fixture', staging_identity=[stage.stat().st_dev,stage.stat().st_ino],
                outputs_sha256=guard.digest(stage/'outputs.json'))
guard.authenticate_prepared(stage, response)
(control/'response.json').write_text(json.dumps(response))
(control/'phase').write_text('report')
if fault == 'latched_stop':
    while not stop:
        time.sleep(.005)
elif fault == 'dirty_checkout':
    (checkout/'modified').touch()
else:
    selector.write_text('{ }')
"""
    seed, _ = prepared_fixture(host['control'].parent / 'seed')
    argv = [sys.executable, '-c', child, str(stage), str(host['control']), str(host['selection']),
            str(host['repository']), fault, str(seed), str(Path(guard.__file__).parent)]
    press = False

    def space(path):
        nonlocal press
        if fault == 'latched_stop' and (host['control'] / 'phase').exists() and not press:
            press = True
            return 49 * GIB
        return free(path)

    observed = guard.supervise(**host, child_prefix=argv, probes=guard.stage9.Probes(
        lambda _: 1, space, time.monotonic), limits=replace(guard.Limits(), footprint_interval=.01,
                                                           disk_interval=.01))
    assert not observed['success'] and observed['exit_code'] == 0
    assert stage.is_dir() and not final.exists()
    if fault == 'latched_stop':
        assert observed['stop_reason'] == 'disk_soft'
    else:
        assert observed['refusal'] == 'completion_evidence'


@pytest.mark.parametrize('changed', ['none', 'parquet', 'manifest', 'parity', 'directory',
                                      'after_recheck', 'missing_witness', 'staged_output'])
def test_input_changes_between_child_authentication_and_publish(tmp_path, monkeypatch, changed):
    case = seed_profiles(tmp_path)
    selected = guard.inputs.select_inputs(case.root, 'acs', case.acs)
    control = tmp_path / 'control'
    control.mkdir()
    guard.save(control / 'selection.json', case.acs)
    def derive(_, staged, work):
        # Keep the real selection, final input recheck and staged inventory in the child path.
        for name in guard.contract.tables('acs'):
            pl.DataFrame(schema=guard.contract.SCHEMAS[name]).write_parquet(
                staged / (name + '.parquet'))
        guard.save(staged / 'report.json', {})
    monkeypatch.setattr(guard.bundle, '_derive', derive)
    if changed == 'after_recheck':
        build = guard.bundle.build
        def edit_before_staging_authentication(*args, **kwargs):
            result = build(*args, **kwargs)
            with selected.deliveries['acs/core'].csv_gz.open('ab') as output:
                output.write(b' ')
            return result
        monkeypatch.setattr(guard.bundle, 'build', edit_before_staging_authentication)
    observer = guard.Resources(control, [control])
    response = guard.dispatch('build', 'fixture', case.root, case.acs, None, control, observer)
    final = guard.bundle.run_directory(case.root, 'acs', 'fixture')
    staged = final.with_name('fixture.part')
    if changed == 'directory':
        # Replace an ancestor while keeping both the delivery directory and all its files.
        parent = selected.deliveries['acs/core'].extract.parent.parent
        old = parent.rename(parent.with_name('previous'))
        parent.mkdir()
        for child in old.iterdir():
            child.rename(parent / child.name)
    elif changed == 'missing_witness':
        del response['input_snapshot_sha256']
    elif changed == 'staged_output':
        (staged / 'report.json').write_text('{ }')
    elif changed in {'parquet', 'manifest', 'parity'}:
        file = {'parquet': selected.deliveries['acs/core'].parquet,
                'manifest': case.root / 'raw/manifest.jsonl',
                'parity': selected.members['conversion_parity']}[changed]
        with file.open('ab') as output:
            output.write(b' ')
    result = {'identity': {'root': str(case.root),
                           'selection_sha256': guard.digest(control / 'selection.json')}}
    published = guard._complete(result, response, 'build', 'fixture', final, None,
                                guard.Limits(), safe_probes(), control)
    assert published == (changed == 'none')
    assert final.exists() == published and staged.exists() != published


def test_input_snapshot_covers_every_authenticated_acs_file(tmp_path):
    case = seed_profiles(tmp_path)
    selected = guard.inputs.select_inputs(case.root, 'acs', case.acs)
    delivery = selected.deliveries['acs/core']
    inventories = [case.dirs[key] / 'outputs.json' for key in case.acs]
    files = [*selected.members.values(), *inventories, delivery.extract, delivery.xml,
             delivery.csv_gz, delivery.parquet, case.root / 'raw/manifest.jsonl']
    assert len(set(files)) == 19
    before = guard.input_snapshot(case.root, case.acs, delivery.delivery_id)
    (case.dirs['codes'] / 'unselected').touch()
    assert guard.input_snapshot(case.root, case.acs, delivery.delivery_id) == before
    for file in files:
        info = file.stat()
        os.utime(file, ns=(info.st_atime_ns, info.st_mtime_ns + 1_000_000_000))
        after = guard.input_snapshot(case.root, case.acs, delivery.delivery_id)
        assert after != before, file
        before = after


@pytest.mark.parametrize('subtree', ['raw', 'derived/acs/mapping', 'derived/acs/core',
                                     'derived/cps/cross-sections', 'derived/stage12-controls'])
def test_only_protected_data_subtrees_refuse_new_controls(host, subtree):
    parent = host['data_dir'] / subtree
    parent.mkdir(parents=True)
    host['control'] = parent / 'pilot'
    if subtree == 'derived/stage12-controls':
        child = [sys.executable, '-c', 'import time; time.sleep(10)']
        result = guard.supervise(**host, child_prefix=child,
                                 probes=guard.stage9.Probes(lambda _: 24 * GIB, free,
                                                            time.monotonic))
        assert result['stop_reason'] == 'footprint'
        assert (host['control'] / 'launch.json').exists()
    else:
        with pytest.raises(guard.Refusal):
            guard.supervise(**host, probes=safe_probes())
        assert not host['control'].exists()


@pytest.mark.parametrize('ignored', [True, False])
def test_checkout_control_must_preserve_clean_status(host, ignored):
    repo = host['repository']
    if ignored:
        with (repo / '.git/info/exclude').open('a') as file:
            file.write('\n/local-controls/\n')
    parent = repo / 'local-controls'
    parent.mkdir()
    control = parent / 'new'
    assert guard.control_conflicts(control, host['data_dir'], repo) is not ignored


def prepared_fixture(parent):
    staged = parent / 'fixture.part'
    staged.mkdir(parents=True)
    names = guard.bundle._names('acs')
    for name in names:
        if name.endswith('.parquet'):
            pl.DataFrame({'v': [1]}).write_parquet(staged / name)
        else:
            (staged / name).write_text('{}')
    guard.save(staged / 'outputs.json', guard.bundle.target_io.inventory(staged, names))
    return staged, guard.digest(staged / 'outputs.json')


@pytest.mark.parametrize('when', ['before_authentication', 'during_authentication',
                                  'after_authentication'])
def test_authenticated_stage_refuses_repinned_member_bytes(tmp_path, when, monkeypatch):
    stage, pin = prepared_fixture(tmp_path)
    owner = guard.bundle._identity(stage)
    response = dict(run_id='fixture', staging_identity=owner, outputs_sha256=pin)
    def corrupt():
        file = stage / 'targets.parquet'
        old = file.stat()
        table = pl.read_parquet(file)
        table.with_columns(v=pl.lit(2, dtype=table.schema['v'])).write_parquet(file)
        assert file.stat().st_size == old.st_size and file.stat().st_ino == old.st_ino
        os.utime(file, ns=(old.st_atime_ns, old.st_mtime_ns))
        assert guard.bundle._identity(stage) == owner
        assert guard.digest(stage / 'outputs.json') == pin
    if when == 'before_authentication':
        corrupt()
        with pytest.raises(ValueError, match='inventory'):
            guard.authenticate_prepared(stage, response)
    elif when == 'during_authentication':
        authenticate = guard.bundle._authenticate
        def change_after_hash(*args):
            authenticate(*args)
            corrupt()
        monkeypatch.setattr(guard.bundle, '_authenticate', change_after_hash)
        with pytest.raises(guard.Refusal, match='during authentication'):
            guard.authenticate_prepared(stage, response)
    else:
        guard.authenticate_prepared(stage, response)
        corrupt()
        assert not guard._complete({}, response, 'build', 'fixture', tmp_path / 'fixture', None,
                                   guard.Limits(), safe_probes(), tmp_path)
    assert not (tmp_path / 'fixture').exists()


@pytest.mark.parametrize('operation', ['pilot', 'build', 'verify', 'reconcile'])
def test_short_child_footprint_peak_latches_at_limit_on_clean_exit(host, monkeypatch, operation):
    host['operation'] = operation
    monkeypatch.setattr(guard, 'require_pilot', lambda *args: None)
    if operation in ('verify', 'reconcile'):
        final = guard.bundle.run_directory(host['data_dir'], 'acs', 'fixture')
        final.mkdir(parents=True)
        (final / 'outputs.json').write_text('{}')
        host['pin'] = guard.digest(final / 'outputs.json')
    child = [sys.executable, '-c', """
from pathlib import Path
import json, sys, time
c = Path(sys.argv[1])
(c/'resources.json').write_text(json.dumps(dict(peak_footprint_bytes=24*2**30)))
(c/'response.json').write_text(json.dumps(dict(run_id='fixture',outputs_sha256=sys.argv[3],
                         status='verified' if sys.argv[2]=='verify' else 'equal')))
time.sleep(.03)
""", str(host['control']), operation, host['pin'] or '']
    result = guard.supervise(**host, probes=safe_probes(), child_prefix=child)
    assert result['exit_code'] == 0 and result['stop_reason'] == 'footprint'
    assert not result['success'] and result['footprint_peak_bytes'] == 24 * GIB


def test_synchronous_child_probe_stops_at_configured_boundary(tmp_path, monkeypatch):
    control = tmp_path / 'test'
    control.mkdir()
    monkeypatch.setattr(guard.stage9, 'phys_footprint', lambda _: 128)
    observer = guard.Resources(control, [control], footprint_limit=128)
    with pytest.raises(guard.Refusal, match='footprint'):
        observer.snapshot()
    record = guard.read(control / 'resources.json')
    assert record['stop_reason'] == 'footprint' and record['peak_footprint_bytes'] == 128


def test_real_worker_enforces_child_probe_boundary_before_parent_tick(host):
    probes = guard.stage9.Probes(lambda _: 1, free, time.monotonic)
    limits = replace(guard.Limits(), footprint_bytes=128, footprint_interval=.02)
    result = guard.supervise(**host, probes=probes, limits=limits)
    assert not result['success'] and result['exit_code'] == -9
    assert result['kill_reason'] == result['stop_reason'] == 'footprint'
    assert result['resources']['stop_reason'] == 'footprint'
    assert result['footprint_peak_bytes'] >= limits.footprint_bytes


def test_destination_mount_determines_launch_live_watch_and_pilot_devices(host, monkeypatch):
    root = host['data_dir']
    mount = root / 'derived' / 'acs'
    mount.mkdir(parents=True)
    final = guard.bundle.run_directory(root, 'acs', 'fixture')
    assert not final.parent.exists()
    def volumes(data, temp):
        return dict(data=str(data), temp=str(temp), same_device=data != mount)
    monkeypatch.setattr(guard.stage9, 'watched_volumes', volumes)
    readings = []
    def space(path):
        readings.append(path)
        if path == mount:
            return (19 if (host['control'] / 'phase').exists() else 349) * GIB
        return 500 * GIB
    probes = guard.stage9.Probes(lambda _: 1234, space, time.monotonic)
    with pytest.raises(guard.Refusal, match='launch floor'):
        guard.supervise(**(host | {'operation': 'build'}), probes=probes)
    assert not host['control'].exists()
    child = [sys.executable, '-c',
             "from pathlib import Path; import time,sys; "
             "Path(sys.argv[1], 'phase').write_text('source_census'); time.sleep(3)",
             str(host['control'])]
    result = guard.supervise(**host, probes=probes, child_prefix=child,
                             limits=replace(guard.Limits(), disk_interval=.01,
                                            footprint_interval=.01))
    assert result['volumes']['data'] == str(mount) and not result['volumes']['same_device']
    assert result['stop_reason'] == 'disk_hard' and root not in readings
    assert result['phases']['source_census']['disk_low_bytes']['data'] == 19 * GIB


def test_parent_assigns_transient_volume_growth_to_the_observed_phase(host):
    control = host['control']
    child = [sys.executable, '-c', """
from pathlib import Path
import sys,time
root=Path(sys.argv[1])
for ticket in ['1 source_census', '2 slice_estimate']:
    (root/'phase.part').write_text(ticket)
    (root/'phase.part').replace(root/'phase')
    while not (root/'phase-seen').exists() or (root/'phase-seen').read_text() != ticket:
        time.sleep(.005)
time.sleep(.6)
""", str(control)]
    def space(path):
        census = path == control / 'temp' and guard.phase_name(control) == 'source_census'
        growth = 80 if census else 0
        return (500 - growth) * GIB
    result = guard.supervise(**host, child_prefix=child, probes=guard.stage9.Probes(
        lambda _: 1, space, time.monotonic),
        limits=replace(guard.Limits(), footprint_interval=.005, disk_interval=.4))
    assert result['phases']['source_census']['peak_growth_bytes'] == 80*GIB
    assert result['phases']['slice_estimate']['peak_growth_bytes'] == 0


def test_pilot_admission_charges_the_actual_destination_device(host, monkeypatch):
    data = host['data_dir']
    destination = data / 'derived' / 'acs'
    destination.mkdir(parents=True)
    parent = host['control'].parent
    pilot = parent / 'acs-pilot'
    pilot.mkdir()
    identity = guard.identity(host['repository'], data, host['selection'])
    comparison = dict(independent_comparison={'status': 'equal'})
    guard.save(pilot / 'response.json', dict(slice=comparison, wage_groups=comparison))
    guard.save(pilot / 'result.json', dict(operation='pilot', success=True, stop_reason=None,
        exit_code=0, identity=identity, response_sha256=guard.digest(pilot / 'response.json'),
        projection=dict(footprint=GIB, data_bytes=355*GIB, temp_bytes=60*GIB,
                        shared_bytes=415*GIB)))
    monkeypatch.setattr(guard.stage9, 'watched_volumes', lambda data, temp: dict(
        data=str(data), temp=str(temp), same_device=data != destination))
    probes = guard.stage9.Probes(lambda _: 1, lambda p: (120 if p == parent else 420) * GIB,
                                 time.monotonic)
    _, _, volumes, _ = guard._preflight('build', 'fixture', data, host['selection'],
                                       host['control'], host['repository'], None, probes,
                                       guard.Limits(), pilot)
    assert not volumes['same_device']


def test_phase_projection_preserves_complete_scratch_and_projects_sample_growth_once():
    def phase(work, variable, native=0):
        return dict(fixed_workspace_bytes=work*GIB, variable_workspace_bytes=variable*GIB,
                    native_temp_bytes=native*GIB)
    phases = {'source_census': phase(80, 0), 'wage_groups_estimate': phase(100, 0),
              'slice_estimate': phase(70, 1), 'slice_independent': phase(10, 1)}
    # Sixteenfold row expansion, twofold output expansion. Parent sees 70 GiB
    # at slice entry and 72 GiB at peak, including a transient outside private files.
    timed = {'slice_estimate': dict(entry_growth_bytes=70*GIB, peak_growth_bytes=72*GIB)}
    model = guard.disk_projection(phases, timed, source_factor=16, output_factor=2,
                                  output_bytes=2*GIB)
    assert model['phase_scratch_bytes']['wage_groups_estimate'] == 100*GIB
    assert model['phase_scratch_bytes']['slice_estimate'] == (70+2*16)*GIB
    assert model['phase_scratch_bytes']['slice_independent'] == 26*GIB
    assert model['operations']['verify']['temp_bytes'] >= 102*GIB
    assert model['operations']['reconcile']['temp_bytes'] >= 26*GIB
    evidence = dict(model, footprint=GIB)
    assert guard.permits(evidence, dict(data=160*GIB, temp=160*GIB), True, guard.Limits())
    assert not guard.permits(evidence, dict(data=150*GIB, temp=150*GIB), True, guard.Limits())
    assert not guard.permits(evidence, dict(data=1000*GIB, temp=75*GIB), False, guard.Limits())


@pytest.mark.parametrize('domain', ['slice', 'wage_groups'])
def test_unequal_pilot_domain_blocks_admission_and_later_build(host, measured, domain):
    _, _, response = measured
    import copy
    bad = copy.deepcopy(response)
    bad[domain]['independent_comparison']['status'] = 'unequal'
    control = host['control']
    control.mkdir()
    resource = bad['resources']
    evidence = guard.identity(host['repository'], host['data_dir'], host['selection'])
    result = dict(operation='pilot', exit_code=0, stop_reason=None, identity=evidence,
                  footprint_peak_bytes=resource['peak_footprint_bytes'], resources=resource,
                  volumes=guard.stage9.watched_volumes(host['data_dir'], control),
                  phases={p: dict(entry_growth_bytes=0, peak_growth_bytes=0,
                                  disk_low_bytes=dict(data=free(None), temp=free(None)))
                          for p in resource['phases']},
                  launch_free_bytes=dict(data=free(None), temp=free(None)),
                  disk_low_bytes=dict(data=free(None), temp=free(None)))
    result['success'] = guard._complete(result, bad, 'pilot', 'fixture',
                                        host['data_dir'] / 'fixture', None, guard.Limits(),
                                        safe_probes(), control)
    assert not result['success']
    guard.save(control / 'response.json', bad)
    # Even a stale optimistic summary cannot overrule either independent comparison.
    result.update(success=True, response_sha256=guard.digest(control / 'response.json'))
    guard.save(control / 'result.json', result)
    with pytest.raises(guard.Refusal, match='pilot measurement'):
        guard.supervise(**(host | dict(operation='build', control=control.parent / 'build')),
                        pilot_control=control, probes=safe_probes())


def test_pilot_refuses_missing_phase_volume_evidence(measured, tmp_path):
    _, _, response = measured
    resource = response['resources']
    timed = {p: dict(entry_growth_bytes=0, peak_growth_bytes=0,
                     disk_low_bytes=dict(data=free(None), temp=free(None)))
             for p in resource['phases']}
    del timed['slice_estimate']['disk_low_bytes']['temp']
    result = dict(phases=timed, footprint_peak_bytes=resource['peak_footprint_bytes'],
                  volumes=guard.stage9.watched_volumes(tmp_path, tmp_path))
    assert not guard._complete(result, response, 'pilot', 'fixture', tmp_path, None,
                               guard.Limits(), safe_probes(), tmp_path)
    assert 'volume:slice_estimate' in result['projection']['insufficient_evidence']


def test_source_and_native_scratch_stay_on_their_measured_volumes(tmp_path):
    native = tmp_path / 'temp'
    native.mkdir()
    (native / 'engine').write_bytes(bytes(40_000))
    aggregate = tmp_path / 'producer-slice'
    aggregate.mkdir()
    (aggregate / 'fragment').write_bytes(bytes(80_000))
    aligned = tmp_path / 'full-source.parquet'
    aligned.write_bytes(bytes(600_000))
    observer = guard.Resources(tmp_path, [tmp_path])
    observer('full_source', path=aligned)
    observer.prefix = 'slice_'
    observer.set_phase('estimate')
    estimate = observer.phases['slice_estimate']
    assert estimate['fixed_workspace_bytes'] == guard.tree_bytes(aligned)
    assert estimate['variable_workspace_bytes'] >= guard.tree_bytes(aggregate)
    assert estimate['native_temp_bytes'] == guard.tree_bytes(native)
    observer.retained_outputs = [aggregate]
    observer.set_phase('independent_alignment')
    alignment = observer.phases['slice_independent_alignment']
    assert alignment['variable_workspace_bytes'] == guard.tree_bytes(aggregate)
    model = guard.disk_projection({'slice_independent_alignment': alignment}, {},
                                  source_factor=16, output_factor=3, output_bytes=100)
    assert model['operations']['reconcile']['temp_bytes'] == (
        alignment['fixed_workspace_bytes'] + 3 * alignment['variable_workspace_bytes']
        + alignment['native_temp_bytes'])


def test_missing_reconciliation_pin_refused_before_control(host):
    final = guard.bundle.run_directory(host['data_dir'], 'acs', 'fixture')
    final.mkdir(parents=True)
    (final / 'outputs.json').write_text('{}')
    with pytest.raises(guard.Refusal):
        guard.supervise(**(host | {'operation': 'reconcile'}), probes=safe_probes())
    assert not host['control'].exists()

def test_replicate_projection_needs_each_complete_reader_and_writer(measured):
    from copy import deepcopy

    _, _, pilot = measured
    original = pilot['resources']
    # The end-to-end pilot must reach the measured publication, design/key/coverage check,
    # two-file replay, independent numerical audit and bounded byte-sizing pass in both domains.
    rows = pilot['slice']['tables']['replicates']
    memory = guard.replicate_memory(pilot, original, rows)
    assert memory['method'] == 'bounded_groups'
    assert memory['charged_bytes'] == sum(memory['allocations'].values()) > 0
    limit = guard.replicas
    footer_capacity = (limit.FOOTER_BYTES - 256) // limit.GROUP_RESERVATION * limit.GROUP_ROWS
    if rows < limit.GROUP_ROWS:
        assert guard.replicate_memory(pilot, original, footer_capacity)[
            'method'] == 'complete_table'
    for domain in ('slice', 'wage_groups'):
        for op, phase in (('write', 'estimate'), ('publish', 'final_sort_active'),
                          ('validate', 'report'),
                          ('replay', 'replay'), ('audit', 'independent'),
                          ('measure', 'independent')):
            proof = deepcopy(original)
            record = proof['replicate_io'][f'{domain}_{phase}'][op]
            record['rows'] -= 1
            assert guard.replicate_memory(pilot, proof, rows)['method'] == 'complete_table'
    proof = deepcopy(original)
    proof['replicate_io']['slice_independent']['audit']['plain'] = False
    assert guard.replicate_memory(pilot, proof, rows)['method'] == 'complete_table'
    projected = pilot['projection']
    assert projected['replicate_memory']['method'] == 'bounded_groups'
    other = [max(s['decoded'], s['uncompressed'], s['bytes']) for k, s in
             pilot['slice']['table_sizes'].items() if k != 'replicates']
    assert projected['largest_unbounded_table_bytes'] == max(other)
    full_replicates = projected['replicate_memory']['full_table_bytes']
    assert projected['output_bytes'] >= full_replicates + max(other)


@pytest.fixture
def replicate_witnesses():
    limit = guard.replicas
    domains, receipts = {}, {}
    for domain, rows in [('slice', 32_800), ('wage_groups', 240)]:
        domains[domain] = {'tables': {'replicates': rows}}
        group_rows = min(rows, limit.GROUP_ROWS)
        groups = (rows + limit.GROUP_ROWS - 1) // limit.GROUP_ROWS
        batch_rows = min(rows, limit.WRITE_ROWS)
        operations = {
            ('estimate', 'write'): dict(max_group_rows=group_rows, max_batch_rows=batch_rows,
                                        max_group_bytes=group_rows*160,
                                        max_batch_bytes=batch_rows*160,
                                        footer_bytes=3000, reserved_footer_bytes=8000*groups),
            ('final_sort_active', 'publish'): {}, ('report', 'validate'): {},
            ('replay', 'replay'): dict(max_batch_rows=min(rows, limit.READ_ROWS),
                                       simultaneous_arrow_bytes=min(rows, limit.READ_ROWS)*320),
            ('independent', 'audit'): dict(max_group_rows=group_rows, footer_bytes=3000,
                                           max_compressed_bytes=group_rows*8,
                                           max_decoded_bytes=group_rows*120,
                                           max_uncompressed_bytes=group_rows*160, plain=True),
            ('independent', 'measure'): {},
        }
        for (phase, op), fields in operations.items():
            record = dict(rows=rows, groups=groups, operation=op, **fields)
            receipts.setdefault(f'{domain}_{phase}', {})[op] = record
    return domains, {'replicate_io': receipts}


def test_multigroup_pilot_projects_through_footer_capacity(replicate_witnesses):
    limit = guard.replicas
    capacity = (limit.FOOTER_BYTES - 256) // limit.GROUP_RESERVATION * limit.GROUP_ROWS
    domains, proof = replicate_witnesses
    assert domains['slice']['tables']['replicates'] < capacity
    assert proof['replicate_io']['slice_estimate']['write']['groups'] == 2
    assert guard.replicate_memory(domains, proof, capacity)['method'] == 'bounded_groups'
    assert guard.replicate_memory(domains, proof, capacity+1)['method'] == 'complete_table'


@pytest.mark.parametrize(('phase', 'op', 'field', 'invalid'), [
    ('slice_estimate', 'write', 'max_group_rows', guard.replicas.GROUP_ROWS + 1),
    ('slice_estimate', 'write', 'max_batch_rows', guard.replicas.WRITE_ROWS + 1),
    ('slice_replay', 'replay', 'max_batch_rows', guard.replicas.READ_ROWS + 1),
    ('slice_independent', 'audit', 'max_group_rows', guard.replicas.GROUP_ROWS + 1),
    ('wage_groups_estimate', 'write', 'max_group_rows', 241),
    ('wage_groups_estimate', 'write', 'max_batch_rows', 241),
    ('wage_groups_replay', 'replay', 'max_batch_rows', 241),
    ('wage_groups_independent', 'audit', 'max_group_rows', 241),
    ('wage_groups_final_sort_active', 'publish', 'rows', 240.0),
    ('wage_groups_report', 'validate', 'groups', True),
    ('wage_groups_replay', 'replay', 'max_batch_rows', 240.0),
    ('slice_estimate', 'write', 'reserved_footer_bytes', 2999),
    ('wage_groups_estimate', 'write', 'max_group_bytes', True),
    ('slice_estimate', 'write', 'max_batch_bytes', guard.replicas.layout.BATCH_BYTES + 1),
    ('wage_groups_replay', 'replay', 'simultaneous_arrow_bytes',
     2 * guard.replicas.READ_BYTES + 1),
    ('wage_groups_independent', 'audit', 'max_uncompressed_bytes', guard.replicas.GROUP_BYTES + 1),
    ('slice_independent', 'audit', 'footer_bytes', 2999),
    ('slice_independent', 'audit', 'max_decoded_bytes', None),
    ('slice_report', 'validate', 'operation', 'publish'),
])
def test_inconsistent_replicate_witness_falls_back(replicate_witnesses, phase, op, field, invalid):
    domains, proof = replicate_witnesses
    witness = proof['replicate_io'][phase][op]
    if invalid is None:
        del witness[field]
    else:
        witness[field] = invalid
    assert guard.replicate_memory(domains, proof, 80_000)['method'] == 'complete_table'


def test_underfilled_slices_cannot_borrow_wage_group_capacity(replicate_witnesses):
    domains, proof = replicate_witnesses
    # Swap independently consistent populations so only the wage group fills a reader.
    domains['slice'], domains['wage_groups'] = domains['wage_groups'], domains['slice']
    original = proof['replicate_io']
    swapped = {k.replace('slice_', 'wage_groups_', 1) if k.startswith('slice_') else
               k.replace('wage_groups_', 'slice_', 1): v for k, v in original.items()}
    assert guard.replicate_memory(domains, {'replicate_io': swapped}, 80_000)[
        'method'] == 'complete_table'
