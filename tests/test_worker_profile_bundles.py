'''Published aggregates, detached authentication, replay and exclusive staging.'''

import json
import math
import random
import shutil
import statistics
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import polars as pl
import pytest
from acs_target_fixtures import install_counted_guards
from worker_profile_fixtures import seed_profiles, seed_stage12_chain

from embedding_data import manifest, target_io
from embedding_data import worker_profile_bundle as bundles
from embedding_data import worker_profile_contract as contract
from embedding_data import worker_profiles as cli
from embedding_data.worker_profile_estimation import STAT_KEY

def _cli(args, capsys):
    assert cli.main(args) == 0, capsys.readouterr().err
    return json.loads(capsys.readouterr().out)


def _replay_inputs(case, bundle, tmp):
    selection = tmp / (bundle + '.json')
    target_io.write_json(selection, getattr(case, bundle))
    return ['--data-dir', str(case.root), '--selection', str(selection)]


def _assert_series(directory, target, expected_count, expected_den):
    key = {k: target[k] for k in STAT_KEY}
    table = pl.scan_parquet(directory / 'support.parquet')
    pool = table.filter(**key, frame='native', component='pool').collect().row(0, named=True)
    assert float(pool['denominator_weight_sum_exact']) == expected_den
    series = (pl.scan_parquet(directory / 'replicates.parquet')
              .filter(**key, frame='native').collect())
    assert series['replicate'].to_list() == list(range(1, expected_count + 1))
    return series['estimate'].to_list()


def _assert_acs(directory, targets):
    for policy in ('strict', 'sensitivity'):
        for base in ('civilian_employed', 'private_wage_salary'):
            subset = targets.filter(universe=f'{base}:{policy}')
            for axis in ('industry', 'occupation'):
                t = subset.filter(unit_a_type=f'acs_{axis}_category',
                                  unit_b='feature:acs_educd:062').row(0, named=True)
                assert t['value'] == 0.5 and t['n_weighted'] == 2
                assert t['se'] == pytest.approx(math.sqrt(4 / 80) * (2 / 3 - 0.5))
                reps = _assert_series(directory, t, 80, 8)
                assert reps == [2 / 3] + [0.5] * 79
                wage = subset.filter(unit_a_type=f'acs_{axis}_category',
                                     unit_b_type='acs_incwage_cpiu_2010',
                                     measure='quantile_50').row(0, named=True)
                assert wage['value'] == 50000.25
                assert _assert_series(directory, wage, 80, 8) == [40000.25] * 2 + [50000.25] * 78
                assert wage['se'] == pytest.approx(math.sqrt(8 / 80) * 10000)
    strict = targets.filter(pl.col('universe').str.ends_with(':strict'))
    assert strict.filter(unit_b_type='acs_degfield').is_empty()
    unsupported = (pl.scan_parquet(directory / 'support.parquet')
                   .filter(pl.col('universe').str.ends_with(':strict'), component='pool',
                           unit_b_type='acs_degfield').collect())
    assert unsupported.height and set(unsupported['point_status']) == {'undefined'}


def _assert_cps(directory, targets, report):
    groups = [r for r in report['support_availability'] if r['source'] == 'cps'
              and r['family'] == 'staffing_pattern' and r['frame'] == 'native'
              and r['universe'] == 'civilian_employed:strict' and r['measure'] == 'forward_share'
              and r['point_status'] == 'defined' and r['se_status'] == 'undefined']
    assert [(r['se_reason'], r['len']) for r in groups] == [('zero_denominator', 5)]
    units = pl.read_parquet(directory / 'units.parquet')
    assert report['monthly_design']['caps_cents'] == [100 * x for x in range(11, 31)]
    # Twenty repeated (two-person) earner households followed in sort order by nine
    # distinct Stage 11 flow-control households. A point cell has mass 20 * 2 * 4.
    rng = random.Random(20261123)
    total_reps = [sum(k < 20 for k in rng.choices(range(29), k=29)) * 8 / 20
                  for _ in range(200)]
    diagnostics = pl.read_parquet(directory / 'diagnostics.parquet')
    lost = diagnostics.filter(feature='sector_major', unit_a='all', source='cps',
                              policy='sensitivity', reason='industry_special_military')
    assert lost['n_unweighted'].sum() == 1
    summaries = [row for row in report['diagnostic_counts'] if row['feature'] == 'sector_major'
                 and row['policy'] == 'sensitivity' and row['source'] == 'cps'
                 and row['reason'] == 'industry_special_military']
    assert len(summaries) == 1 and summaries[0]['n_unweighted'] == 1
    assert diagnostics.filter(family='migration_flow', partition_kind='first_exclusion',
                              reason='origin:out_of_frame')['n_unweighted'].sum() > 0
    assert diagnostics.filter(reason='missing_reason')['n_unweighted'].sum() > 0
    unavailable = targets.filter(se_method='none', family='staffing_pattern')
    assert unavailable.height and unavailable['se'].is_null().all()
    comparison = pl.read_parquet(directory / 'staffing_comparison.parquet')
    assert comparison.filter(cps_present=True, acs_present=False)['delta_pp'].is_null().all()
    assert comparison.filter(cps_present=True, acs_present=False).height > 0
    for policy in ('strict', 'sensitivity'):
        native = targets.filter(universe='civilian_employed:' + policy,
                                family='staffing_pattern', measure='monthly_average_total')
        total = native.filter(pl.col('unit_a').str.ends_with('8780'),
                              pl.col('unit_b').str.ends_with('0020')).row(0, named=True)
        assert total['value'] == 8 and total['se'] == pytest.approx(statistics.stdev(total_reps))
        assert _assert_series(directory, total, 200, 160) == total_reps
        for axis, code in [('industry', '8780'), ('occupation', '0020')]:
            t = targets.filter(pl.col('unit_a').str.ends_with(code),
                               universe='earner_study:' + policy,
                               unit_a_type=f'cps_{axis}_category',
                               unit_b_type='cps_hourwage2',
                               measure='quantile_50').row(0, named=True)
            assert t['value'] == 11 and t['se'] == 0
            assert _assert_series(directory, t, 200, 80) == [11] * 200
        for year in ('2025', '2026'):
            populations = [('interstate_movers', 8), ('job_related_interstate_movers', 4)]
            for base, denominator in populations:
                t = targets.filter(pl.col('unit_b').str.ends_with(':06'), measure='annual_total',
                                   universe=f'{base}:{policy}', sample_set='asec-' + year).row(
                                       0, named=True)
                assert t['value'] == 4 and t['se'] == pytest.approx(math.sqrt(4 / 160) * 5)
                assert _assert_series(directory, t, 160, denominator) == [-1] + [4] * 159
        paired = comparison.filter(
            pl.col('unit_a').str.ends_with(':81'), pl.col('unit_b').str.ends_with(':11-0000'),
            policy=policy).row(0, named=True)
        assert (paired['acs_total'], paired['cps_total'], paired['delta_pp']) == (4, 8, 0)
        assert paired['acs_total_se'] == pytest.approx(math.sqrt(4 / 80) * 2)
        assert paired['cps_total_se'] == total['se']
        for survey, n, exact, denominator in [('acs', 4, '8', 4), ('cps', 40, '160.0000', 8)]:
            assert paired[survey + '_denominator_n_unweighted'] == n
            assert paired[survey + '_denominator_weight_sum_exact'] == exact
            assert paired[survey + '_denominator'] == denominator
            for side, axis, code in [('a', 'industry', '811192' if survey == 'acs' else '8780'),
                                     ('b', 'occupation', '111021' if survey == 'acs' else '0020')]:
                kind, node = paired['unit_' + side + '_type'], paired['unit_' + side]
                assert units.filter(unit_type=kind, unit=node, kind='selected_node').height == 1
                mapping = units.filter(unit_type=f'{survey}_{axis}_category',
                                       staffing_source=survey, staffing_native_code=code).row(
                                           0, named=True)
                assert mapping['staffing_disposition'] == 'assigned'
                assert (mapping['staffing_frame_unit_type'], mapping['staffing_frame_unit']) == (
                    kind, node)
                assert mapping['staffing_reference_ids'] and mapping['staffing_reference_locators']
            shared = (pl.scan_parquet(directory / 'support.parquet')
                      .filter(frame='sector_major', source=survey, measure='forward_share',
                              universe='civilian_employed:' + policy, component='pool',
                              unit_a=paired['unit_a'], unit_b=paired['unit_b']).collect())
            assert shared['denominator_weight_sum_exact'].to_list() == [exact]
            assert shared['denominator_mass'].to_list() == [denominator]


def _reject_incomplete_aggregates(directory, tmp_path):
    # Isolate each damaged table in a private, unpublished aggregate directory.
    scratch = tmp_path / 'incomplete'
    scratch.mkdir()
    for table in contract.tables('cps'):
        shutil.copyfile(directory / (table + '.parquet'), scratch / (table + '.parquet'))
    for table, transform, reason in [
        ('features', lambda df: df.clear(), 'feature_registry'),
        ('features', lambda df: df.filter(pl.col('feature') != 'cps_degfield'),
         'feature_registry'),
        ('features', lambda df: df.with_columns(pl.lit('unavailable').alias('availability')),
         'feature_registry'),
        ('features', lambda df: df.with_columns(pl.lit('documented').alias('availability')),
         'feature_registry'),
        ('staffing_comparison', lambda df: df.slice(1), 'comparison_support'),
        ('staffing_comparison', lambda df: df.with_columns(pl.lit(False).alias('acs_present')),
         'comparison_support'),
    ]:
        path = scratch / (table + '.parquet')
        original = pl.read_parquet(directory / path.name)
        transform(original).write_parquet(path)
        with pytest.raises(ValueError, match=reason):
            contract.summarize('cps', scratch, {})
        shutil.copyfile(directory / path.name, path)


def test_offline_stage12_chain(tmp_path, monkeypatch, capsys):
    from collections import Counter
    from functools import partial

    from embedding_data import (
        acs_mapping_bundle,
        acs_target_bundle,
        code_build,
        cps_flow_bundle,
        geography_build,
        ipums_conversion,
        ipums_verification_run,
    )

    counts = Counter()
    case = seed_stage12_chain(tmp_path, monkeypatch,
                              guard=partial(install_counted_guards, counts=counts))

    def forbidden(*args, **kwargs):
        counts['upstream'] += 1
        pytest.fail('Stage 12 attempted upstream production')

    for module, method in [(acs_mapping_bundle, 'build'), (acs_target_bundle, 'build'),
                           (cps_flow_bundle, 'build'), (geography_build, 'build'),
                           (code_build, 'build'), (ipums_verification_run, 'measure'),
                           (ipums_conversion, 'convert')]:
        monkeypatch.setattr(module, method, forbidden)
    retired = tmp_path / 'retired_project'
    shutil.copytree(bundles.paths.PROJECT_ROOT / 'src', retired / 'src')
    for resource in ('uv.lock', 'pyproject.toml'):
        shutil.copyfile(bundles.paths.PROJECT_ROOT / resource, retired / resource)
    completed = retired / 'specs/completed'
    completed.mkdir(parents=True)
    (completed / 'worker-profiles-cps-cross-sections.md').write_text('Retired with closure notes.')
    acs_root = case.root / 'derived/acs/worker-profiles'
    for bundle in ('cps', 'acs'):
        if bundle == 'cps':
            assert not acs_root.exists()
        run = bundle + '_first'
        args = _replay_inputs(case, bundle, tmp_path)
        built = _cli([bundle, 'build', run, *args], capsys)
        directory = Path(built['directory'])
        tables = {'targets', 'features', 'units', 'diagnostics', 'support', 'replicates'}
        if bundle == 'cps':
            tables.add('staffing_comparison')
        assert set(p.name for p in directory.iterdir()) == {
            'inputs.json', 'report.json', 'outputs.json', *(n+'.parquet' for n in tables)}
        for n in tables:
            assert not {'CPSID', 'SERIAL', 'source_row', 'draw_1', 'PERNUM'}.intersection(
                pl.read_parquet_schema(directory / (n + '.parquet')))
        targets = pl.read_parquet(directory / 'targets.parquet')
        units = pl.read_parquet(directory / 'units.parquet')
        registry = set(units.select('unit_type', 'unit').iter_rows())
        for side in 'ab':
            assert set(targets.select(f'unit_{side}_type', f'unit_{side}').iter_rows()) <= registry
        assert targets.select(STAT_KEY).n_unique() == targets.height
        assert targets['flags'].list.contains('size_gate_pending').all()
        inputs = json.loads((directory / 'inputs.json').read_text())
        assert inputs['selection'] == getattr(case, bundle)
        report = json.loads((directory / 'report.json').read_text())
        if bundle == 'acs':
            _assert_acs(directory, targets)
        else:
            _assert_cps(directory, targets, report)
        with monkeypatch.context() as patch:
            patch.setattr(bundles.paths, 'PROJECT_ROOT', retired)
            verified = _cli([bundle, 'verify', run, *args, '--outputs-sha256',
                             built['outputs_sha256']], capsys)
        if bundle == 'cps':
            assert not acs_root.exists()
            _reject_incomplete_aggregates(directory, tmp_path)
        assert verified['status'] == 'verified'
        assert verified['outputs_sha256'] == built['outputs_sha256']
        _repinned_tampering(case, bundle, directory)
    assert not counts


@pytest.mark.parametrize('name', ['occupied', 'partial', '../escape', 'symlink'])
def test_occupied_or_unsafe_names_precede_source_access(tmp_path, monkeypatch, name):
    def forbidden(*args):
        pytest.fail('accessed sources before rejecting an unsafe or occupied run name')

    monkeypatch.setattr(bundles, 'select_inputs', forbidden)
    root = tmp_path / 'derived/acs/worker-profiles'
    root.mkdir(parents=True)
    if name == 'symlink':
        (root / name).symlink_to(tmp_path, target_is_directory=True)
    elif name in ('occupied', 'partial'):
        (root / ('partial.part' if name == 'partial' else name)).mkdir()
    before = sorted(root.iterdir())
    with pytest.raises(ValueError):
        bundles.build(tmp_path, 'acs', name, {})
    assert sorted(root.iterdir()) == before


def test_concurrent_builder_preserves_active_owner_on_interrupt(tmp_path, monkeypatch):
    first, release = Event(), Event()

    def blocked(*args):
        first.set()
        assert release.wait(10)
        raise KeyboardInterrupt

    monkeypatch.setattr(bundles, 'select_inputs', blocked)
    with ThreadPoolExecutor(1) as pool:
        owner = pool.submit(bundles.build, tmp_path, 'acs', 'race', {})
        assert first.wait(10)
        staging = tmp_path / 'derived/acs/worker-profiles/race.part'
        (staging / 'owned').write_text('first')
        try:
            with pytest.raises(ValueError):
                bundles.build(tmp_path, 'acs', 'race', {})
            assert (staging / 'owned').read_text() == 'first'
        finally:
            release.set()
        with pytest.raises(KeyboardInterrupt):
            owner.result()
    assert list(staging.parent.iterdir()) == []


def test_wrong_detached_pin_precedes_report_and_selection_parsing(tmp_path, capsys):
    directory = tmp_path / 'derived/acs/worker-profiles/run'
    directory.mkdir(parents=True)
    for name in ('report.json', 'outputs.json'):
        (directory / name).write_bytes(b'{corrupt')
    assert cli.main(['acs', 'verify', 'run', '--data-dir', str(tmp_path), '--selection',
                     str(tmp_path / 'absent'), '--outputs-sha256', '0' * 64]) != 0
    assert 'output_pin' in capsys.readouterr().err
    with pytest.raises(bundles.BundleError, match='output_pin'):
        bundles.verify(tmp_path, 'acs', 'run', {}, outputs_sha256='0' * 64)



def _repinned_tampering(case, bundle, original):
    mutations = (['se', 'weight', 'report', 'report_type', 'selection', 'input_type',
                  'inventory_type', 'member'] if bundle == 'acs' else ['missing_id', 'state'])
    for mutation in mutations:
        directory = original.parent / ('alter_' + mutation)
        shutil.copytree(original, directory)
        inputs = json.loads((directory / 'inputs.json').read_text())
        inputs['run_id'] = directory.name
        if mutation == 'selection':
            inputs['selection']['codes']['sha256'] = 'f' * 64
        if mutation == 'input_type':
            citation = inputs['deliveries']['acs/core']['raw_citations'][0]
            citation['size'] = float(citation['size'])
        target_io.write_json(directory / 'inputs.json', inputs)
        reason = 'table_replay'
        if mutation in ('report', 'report_type'):
            report = json.loads((directory / 'report.json').read_text())
            if mutation == 'report':
                report['products'] = []
            else:
                one = next(p for p in report['products'] if p['len'] == 1)
                one['len'] = True
            target_io.write_json(directory / 'report.json', report)
            reason = 'report_replay'
        elif mutation == 'inventory_type':
            reason = 'output_inventory'
        elif mutation in ('selection', 'input_type'):
            reason = 'recorded_inputs'
        elif mutation == 'member':
            (directory / 'scratch').mkdir()
            reason = 'member_set'
        else:
            table = {'se': 'targets', 'weight': 'support', 'missing_id': 'replicates',
                     'state': 'targets'}[mutation]
            file = directory / (table + '.parquet')
            df = pl.read_parquet(file)
            if mutation == 'se':
                df = df.with_columns((pl.col('se') + 0.125).alias('se'))
            elif mutation == 'weight':
                df = df.with_columns(pl.lit('12345').alias('denominator_weight_sum_exact'))
            elif mutation == 'missing_id':
                df = df.filter(pl.int_range(pl.len()) != 79)
            else:
                df = df.with_columns(pl.when(pl.col('family') == 'migration_flow')
                                     .then(pl.lit('geography:2025:state:72'))
                                     .otherwise(pl.col('unit_b')).alias('unit_b'))
            df.write_parquet(file)
        names = [f.name for f in directory.iterdir() if f.is_file() and f.name != 'outputs.json']
        inventory = target_io.inventory(directory, names)
        if mutation == 'inventory_type':
            target = inventory['targets.parquet']
            target['rows'] = float(target['rows'])
        target_io.write_json(directory / 'outputs.json', inventory)
        before = {p.name: manifest.sha256_file(p) for p in directory.iterdir() if p.is_file()}
        with pytest.raises(bundles.BundleError, match=reason):
            bundles.verify(case.root, bundle, directory.name, getattr(case, bundle),
                           outputs_sha256=before['outputs.json'])
        assert before == {p.name: manifest.sha256_file(p) for p in directory.iterdir()
                          if p.is_file()}


@pytest.mark.parametrize('change', ['clean', 'late_source', 'late_software', 'other_lineage',
                                    'shift', 'missing_registry'])
def test_build_failures_before_publication(tmp_path, monkeypatch, change):
    from test_acs_worker_profiles import code

    from embedding_data import acs_mapping_contract as mapping

    industry, occupation = code('naics', '111111'), code('soc', '111011')

    def populate(rows):
        for row in rows:
            row.update(INDNAICS='111111', OCCSOC='111011')

    def annotate(df):
        return df.with_columns(industry_code_lookup_id=pl.lit(industry['code_lookup_id']),
                               occupation_code_lookup_id=pl.lit(occupation['code_lookup_id']))

    def swap(rows):
        rows[0]['PERWT'], rows[1]['PERWT'] = rows[1]['PERWT'], rows[0]['PERWT']

    cases = {'rows': populate, 'companion': annotate}
    if change == 'shift':
        cases['raw_after_conversion'] = swap
    fixture = seed_profiles(tmp_path, source_cases={'acs/core': cases})
    table = pl.DataFrame([industry, occupation], schema=mapping.CODE_SCHEMA)
    table.sort(list(mapping.NATURAL_KEYS['code'])).write_parquet(
        fixture.dirs['mapping'] / 'acs_code_lookup.parquet')
    fixture.repin('mapping', 'acs_code_lookup.parquet')
    if change == 'clean':
        result = bundles.build(fixture.root, 'acs', 'ok', fixture.acs)
        receipt = fixture.root / 'derived/acs/worker-profiles/ok/outputs.json'
        assert result['outputs_sha256'] == manifest.sha256_file(receipt)
        return

    reason = 'bundle_invalid'
    if change in ('late_source', 'late_software'):
        # Change a real dependency after the serialized output inventory is complete.
        real_inventory = target_io.inventory
        source = next((fixture.root / 'raw/acs/core').glob('*/*.csv.gz'))
        production_software = bundles.software
        snapshots = []

        def inventory(directory, names):
            result = real_inventory(directory, names)
            if directory.name == 'bad.part':
                if change == 'late_source':
                    source.write_bytes(b'changed after serialization')
                else:
                    snapshots.append('changed')
            return result

        monkeypatch.setattr(target_io, 'inventory', inventory)
        monkeypatch.setattr(bundles, 'software', lambda: {**production_software(),
                                                          'changes': len(snapshots)})
        reason = 'input_member' if change == 'late_source' else 'software_changed'
    elif change == 'missing_registry':
        write_profiles = bundles.acs_worker_profiles.write_acs_profiles

        def omit_features(selected, directory):
            fragment = write_profiles(selected, directory)
            return {name: file for name, file in fragment.items() if name != 'features'}

        monkeypatch.setattr(bundles.acs_worker_profiles, 'write_acs_profiles', omit_features)
    elif change == 'other_lineage':
        file = fixture.dirs['mapping'] / 'inputs.json'
        data = json.loads(file.read_text())
        data['selected_upstreams']['request']['ipums_run'] = 'other'
        target_io.write_json(file, data)
        fixture.repin('mapping', file.name)
        reason = 'input_lineage'
    with pytest.raises(bundles.BundleError, match=reason):
        bundles.build(fixture.root, 'acs', 'bad', fixture.acs)
    assert list((fixture.root / 'derived/acs/worker-profiles').iterdir()) == []


def test_software_snapshot_covers_module_cli(tmp_path):
    import subprocess
    import sys
    from importlib.metadata import version

    probe = """import json, sys
from embedding_data import worker_profiles
from pathlib import Path
print(json.dumps(sorted('src/embedding_data/' + Path(m.__file__).name
                        for name, m in sys.modules.items()
                        if name == 'embedding_data' or name.startswith('embedding_data.'))))"""
    run = subprocess.run([sys.executable, '-c', probe], check=True, capture_output=True, text=True)
    frozen = bundles.software()
    assert set(json.loads(run.stdout)) <= set(frozen['files'])
    assert {'uv.lock', 'pyproject.toml'} <= set(frozen['files'])
    assert frozen['approved_design'] == {
        'commit': '42ee6b526eb473d73333c15b16407184fae2a373',
        'sha256': '778fa45e68879a17550f38f42fa97b42b278501b95e321aa486c72c5fc8e882e',
    }
    assert frozen['uv_lock_sha256'] == frozen['files']['uv.lock']['sha256']
    assert frozen['python'] == sys.version
    assert frozen['dependencies']['polars'] == version('polars')
    run = subprocess.run([sys.executable, '-m', 'embedding_data.worker_profiles', 'cps', 'verify',
                          'absent', '--data-dir', str(tmp_path), '--selection',
                          str(tmp_path / 'private'), '--outputs-sha256', 'f' * 64],
                         capture_output=True, text=True)
    assert run.returncode == 1 and json.loads(run.stderr)['reason'] == 'output_pin'


@pytest.mark.parametrize('field,value', [
    ('measure', 'other_total'), ('unit_a_type', 'county'), ('universe', 'interstate_movers:other'),
    ('frame', 'sector_major'), ('sample_set', 'asec-2024'), ('pool_divisor', 2),
])
def test_invalid_aggregate_design(field, value):
    row = dict(source='cps', family='migration_flow', unit_a_type='state', unit_b_type='state',
               unit_a='geography:2025:state:06', unit_b='geography:2025:state:01',
               frame='native', measure='annual_total', universe='interstate_movers:strict',
               sample_set='asec-2025', pool_divisor=1, replicate=1)
    row[field] = value
    with pytest.raises(ValueError, match='statistic_design'):
        contract._design_checks(pl.DataFrame([row]).lazy(), 'replicates', 'cps')
