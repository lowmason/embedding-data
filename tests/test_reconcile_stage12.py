'''Independent reconciliation over real, authenticated fixture publications.'''

import hashlib
import json
import sys
from pathlib import Path

import polars as pl
import pytest
from worker_profile_fixtures import seed_stage12_chain

from embedding_data import target_io, worker_profile_bundle

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import reconcile_stage12 as audit
import stage12_independent_estimates as estimates

@pytest.fixture(scope='module')
def releases(tmp_path_factory):
    home = tmp_path_factory.mktemp('independent-stage12')
    return build_fixture_releases(home)


def build_fixture_releases(home):
    with pytest.MonkeyPatch.context() as patch:
        case = seed_stage12_chain(home, patch)
        result = {}
        for survey in ('acs', 'cps'):
            selection = getattr(case, survey)
            file = home / (survey + '.json')
            file.write_text(json.dumps(selection))
            built = worker_profile_bundle.build(case.root, survey, 'release', selection)
            result[survey] = (case.root, file, Path(built['directory']), built['outputs_sha256'])
    return result


def check(release, control, survey, pin=None):
    root, selection, directory, original_pin = release
    code = audit.main([survey, directory.name, '--data-dir', str(root), '--selection',
                       str(selection), '--outputs-sha256', pin or original_pin,
                       '--control-dir', str(control)])
    result = json.loads((control / 'result.json').read_text())
    assert code == (0 if result['status'] == 'equal' else 1)
    assert list(control.iterdir()) == [control / 'result.json']
    return result


def test_source_sample_includes_ties_and_remaining_hash():
    stratum = ['acs', 'civilian_employed', 'industry', 'strict', 'acs_sex']
    units = {('acs_industry_category', f'feature:acs_industry_category:{i}'): n
             for i, n in enumerate([1, 1, 4, 7, 7, 2, 3, 0])}
    expected = list(units)
    smallest, largest = expected[0], expected[3]
    rest = set(expected[:-1]) - {smallest, largest}

    def rank(unit):
        encoded = json.dumps(['O31-profile-v1', stratum, unit], separators=(',', ':'),
                             ensure_ascii=False).encode()
        return hashlib.sha256(encoded).digest()

    assert estimates.select_units(stratum, units) == {smallest, largest, min(rest, key=rank)}
    assert estimates.select_units(stratum, {expected[-1]: 0}) == set()


def test_reconciles_both_real_fixture_bundles(releases, tmp_path):
    for survey, release in releases.items():
        result = check(release, tmp_path / survey, survey)
        assert result['status'] == 'equal', result.get('reasons')
        assert result['profile_strata'] and result['uncovered_strata']
        assert sum(r['sampled_statistics'] for r in result['profile_strata']) > 0
        assert result['expected'] == result['compared']
        for pop in result['population_coverage']:
            assert pop['expected'] == pop['compared']
        if survey == 'cps':
            enumerated = {(p['sample_set'], p['universe']) for p in result['population_coverage']
                          if p['table'] == 'replicates' and p['family'] == 'migration_flow'}
            assert len(enumerated) == 8
        assert result['missing_keys'] == 0
        if survey == 'cps':
            assert result['seed'] == 20261123
            assert result['expected']['migration_replicates'] >= 2 * 2 * 2 * 160
            assert result['expected']['shared_staffing_replicates'] >= 2 * (80 + 200)
        wrong = check(release, tmp_path / (survey + '-pin'), survey, '0' * 64)
        assert wrong['status'] != 'equal' and wrong['reasons'] == {'output_pin': 1}


@pytest.mark.parametrize('survey,table,predicate,field,delta', [
    ('acs', 'targets', dict(unit_b_type='acs_incwage_cpiu_2010', measure='quantile_50'),
     'value', 0.01),
    ('cps', 'staffing_comparison', dict(acs_present=False, cps_present=True), 'cps_total', 1.0),
    ('cps', 'targets', dict(family='worker_profile', se_method='bootstrap'), 'se', 0.5),
    ('cps', 'support', dict(family='migration_flow', record_kind='component'),
     'denominator_weight_sum_exact', '1000'),
    ('cps', 'replicates', dict(family='migration_flow', numerator_sum_exact='-1.0000'),
     'estimate', 0.5),
    ('cps', 'diagnostics', dict(feature='sector_major', unit_a='all', reason='pre_rollup'),
     'n_unweighted', 1),
    ('cps', 'diagnostics', dict(family='migration_flow', partition_kind='primary_reason',
                                reason='04'), 'weight_sum_exact', '123'),
    ('cps', 'staffing_comparison', dict(acs_present=True, cps_present=True), None, None),
])
def test_reconciler_detects_repinned_changes(releases, tmp_path, survey, table, predicate,
                                             field, delta):
    release = releases[survey]
    directory = release[2]
    path, index = directory / (table + '.parquet'), directory / 'outputs.json'
    original, original_index = path.read_bytes(), index.read_bytes()
    try:
        frame = pl.read_parquet(path).with_row_index('_i')
        first = frame.filter(**predicate)['_i'][0]
        if field is None:
            frame = frame.filter(pl.col('_i') != first)
        else:
            expr = pl.lit(delta) if isinstance(delta, str) else pl.col(field) + delta
            frame = frame.with_columns(pl.when(pl.col('_i') == first).then(expr)
                                       .otherwise(pl.col(field)).alias(field))
        frame.drop('_i').write_parquet(path)
        inventory = json.loads(original_index)
        inventory[path.name] = target_io.file_record(path)
        index.write_text(json.dumps(inventory))
        pin = hashlib.sha256(index.read_bytes()).hexdigest()
        result = check(release, tmp_path / 'audit', survey, pin)
        assert result['status'] == 'unequal', result['reasons']
        if field is None:
            assert result['missing_keys'] == 1
        else:
            assert result['field_mismatches'][field] == 1
    finally:
        path.write_bytes(original)
        index.write_bytes(original_index)


def test_complete_omission_counts_one_supported_statistic(releases, tmp_path):
    release = releases['cps']
    directory = release[2]
    index = directory / 'outputs.json'
    previous = {index: index.read_bytes()}
    inventory = json.loads(previous[index])
    try:
        key = dict(family='migration_flow', measure='forward_share',
                   universe='interstate_movers:sensitivity', sample_set='asec-2026')
        target = pl.read_parquet(directory / 'targets.parquet').filter(**key).row(0, named=True)
        key.update(unit_a=target['unit_a'], unit_b=target['unit_b'])
        for table in ('support', 'targets', 'replicates'):
            file = directory / (table + '.parquet')
            previous[file] = file.read_bytes()
            frame = pl.read_parquet(file)
            frame.filter(~pl.all_horizontal(pl.col(k) == v for k, v in key.items())).write_parquet(
                file)
            inventory[file.name] = target_io.file_record(file)
        index.write_text(json.dumps(inventory))
        pin = hashlib.sha256(index.read_bytes()).hexdigest()
        result = check(release, tmp_path / 'omitted', 'cps', pin)
        assert result['status'] == 'unequal' and result['missing_keys'] == 1
        assert result['missing_rows'] == 163
    finally:
        for file, data in previous.items():
            file.write_bytes(data)


def test_pilot_enumerates_slice_and_full_wage_group(releases, tmp_path):
    root, file, _, _ = releases['acs']
    pilot = audit.acs_pilot_estimates
    selected = json.loads(file.read_bytes())
    subset = list(pilot(root, selected, tmp_path, positions={0, 2}))
    keys = dict(family='worker_profile', universe='civilian_employed:strict',
                unit_b_type='acs_incwage_cpiu_2010', unit_a_type='acs_industry_category',
                measure='quantile_50')
    def matches(row):
        return all(row[k] == v for k, v in keys.items())
    mid, = [r for table, r in subset if table == 'targets' and matches(r)]
    assert (mid['n_unweighted'], mid['value']) == (2, 40000.25)
    upper_key = dict(keys, measure='quantile_75')
    upper, = [r for table, r in subset if table == 'targets'
              and all(r[k] == v for k, v in upper_key.items())]
    assert upper['value'] == 60000.25
    group = ('civilian_employed', 'industry', 'strict', mid['unit_a'])
    full = list(pilot(root, selected, tmp_path, wage_groups={group}))
    assert len([r for t, r in full if t == 'targets']) == 3
    median, = [r for t, r in full if t == 'targets' and matches(r)]
    assert (median['n_unweighted'], median['value']) == (4, 50000.25)
    reps = [r for t, r in full if t == 'replicates' and matches(r)]
    assert [r['estimate'] for r in reps] == [40000.25] * 2 + [50000.25] * 78


def test_scientific_field_comparisons_distinguish_missing_exact_and_tolerance(tmp_path):
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(tmp_path / 'audit.sqlite')) as db:
        book = audit.Book(db, ('2023', '2024'))
        book.fields_equal({'estimate': 1.0}, {'estimate': 1.0 + 1e-9}, 'share')
        assert not book.fields
        book.fields_equal({'estimate': 1.0}, {'estimate': 1.0 + 1e-9}, 'quantile_50')
        book.fields_equal({'se': None}, {'se': 0.0}, 'quantile_50')
        book.fields_equal({'cell_weight_sum_exact': '10000000000000000.00001'},
                          {'cell_weight_sum_exact': '10000000000000000.00002'}, 'share')
        assert book.fields == {'estimate': 1, 'se': 1, 'cell_weight_sum_exact': 1}
        maxima = book.result()['maximum_absolute_discrepancies']
        assert maxima['cell_weight_sum_exact'] == '0.00001'


def test_census_keeps_undefined_unsampled_units(tmp_path):
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(tmp_path / 'audit.sqlite')) as db:
        book = audit.Book(db, ('2023', '2024'))
        stat = dict(frame='native', source='acs', family='worker_profile',
                    unit_a_type='acs_industry_category', unit_a='a', unit_b_type='acs_sex',
                    unit_b='feature:acs_sex:2', measure='share', vintage='acs-native',
                    universe='civilian_employed:strict', sample_set=estimates.PERIOD['acs'])
        book.add('profile_census', dict(**stat, n_unweighted=1, defined=False))
        assert book.expected == {'profile_support': 3}


def test_fresh_control_refuses_bundle_and_existing_directory(releases, tmp_path):
    root, selection, directory, pin = releases['acs']
    for nonfresh in (directory / 'audit', tmp_path):
        args = ['acs', directory.name, '--data-dir', str(root), '--selection', str(selection),
                '--outputs-sha256', pin, '--control-dir', str(nonfresh)]
        assert audit.main(args) == 1
        assert not (nonfresh / 'result.json').exists()
    reasons = check(releases['acs'], tmp_path / 'fresh', 'acs')['reasons']
    assert reasons == {}


def test_tie_collapse_and_nonpositive_replicate_in_quantile():
    from decimal import Decimal

    frame = pl.DataFrame({'v': [10, 10, 20], 'component': ['2023'] * 3,
                          'PERWT': [1, 3, 2], 'REPWTP1': [8, -9, 5], 'REPWTP2': [0, 0, 0]})
    meta = dict(source='acs', count=2, point='PERWT', components=['2023', '2024'])
    parts, results = estimates.profile_mass(frame.lazy(), meta, 'UHRSWORK', [])
    assert parts['quantile_50']['2024'] == (0, 0, 0, 0)
    assert results['quantile_50'] == [(6, 6, 10.0), (4, 4, 20.0), (0, 0, None)]
    emitted = dict(measure='quantile_50', frame='native')
    output = list(estimates.emit(emitted, parts['quantile_50'], results['quantile_50'],
                                 divisor=2, method='replicate', flags=['size_gate_pending']))
    pool, = [r for t, r in output if t == 'support' and r['component'] == 'pool']
    assert pool['undefined_replicates'] == [2] and pool['se_reason'] == '2:nonpositive_total'
    rep, = [r for t, r in output if t == 'replicates' and r['replicate'] == 2]
    assert Decimal(rep['denominator_sum_exact']) == 0 and rep['estimate'] is None


@pytest.mark.parametrize('damage', ['extra', 'order', 'recorded_run'])
def test_repinned_key_order_and_run_identity(releases, tmp_path, damage):
    release = releases['acs']
    directory = release[2]
    index = directory / 'outputs.json'
    file = directory / ('inputs.json' if damage == 'recorded_run' else 'targets.parquet')
    original, orig_index = file.read_bytes(), index.read_bytes()
    try:
        if damage == 'recorded_run':
            child = json.loads(original)
            child['run_id'] = 'another_run'
            file.write_text(json.dumps(child))
        else:
            frame = pl.read_parquet(file)
            mutant = pl.concat([frame, frame[-1:]]) if damage == 'extra' else frame.reverse()
            mutant.write_parquet(file)
        inventory = json.loads(orig_index)
        inventory[file.name] = target_io.file_record(file)
        index.write_text(json.dumps(inventory))
        pin = hashlib.sha256(index.read_bytes()).hexdigest()
        result = check(release, tmp_path / 'control', 'acs', pin)
        if damage == 'recorded_run':
            assert result['status'] == 'invalid' and result['reasons'] == {'output_inputs': 1}
        else:
            assert result['status'] == 'unequal' and result['reasons']['table_order'] > 0
            if damage == 'extra':
                assert result['extra_rows'] == 1
    finally:
        file.write_bytes(original)
        index.write_bytes(orig_index)


def test_position_alignment_uses_independent_monthly_original(releases, tmp_path):
    root, selection, _, _ = releases['cps']
    files, deliveries = audit.read_inputs(root, 'cps', json.loads(selection.read_bytes()))
    record = deliveries['cps/monthly'].copy()
    converted = root / record['parquet']
    before = converted.read_bytes()
    try:
        pl.read_parquet(converted).reverse().write_parquet(converted)
        with pytest.raises(audit.Invalid, match='source_alignment'):
            audit.prepare(root, 'cps/monthly', record, files, tmp_path)
    finally:
        converted.write_bytes(before)
