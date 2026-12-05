'''Independent reconciliation over real, authenticated fixture publications.'''

import hashlib
import json
import shutil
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
    import cps_flow_fixtures

    monthly_row = cps_flow_fixtures.monthly_row

    def fractional_earner(**fields):
        if 400000 <= fields.get('CPSIDP', 0) < 400040:
            fields.update(EARNWT='0.0700', WTFINL='0.0700')
        return monthly_row(**fields)

    with pytest.MonkeyPatch.context() as patch:
        # Adjust the synthetic originals before manifesting them and measuring any upstream.
        patch.setattr(cps_flow_fixtures, 'monthly_row', fractional_earner)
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


@pytest.fixture
def legacy_manifest(releases, tmp_path):
    root = shutil.copytree(releases['acs'][0], tmp_path / 'data')
    rows = [json.loads(line) for line in (root / 'raw/manifest.jsonl').read_text().splitlines()]
    for profile in ('acs/core', 'cps/monthly', 'cps/asec'):
        triple = [row for row in rows if row['path'].startswith(profile + '/')]
        assert len(triple) == 3
        for row in triple:
            assert row.pop('through_date') is None
    return root, rows


def write_manifest(root, rows):
    (root / 'raw/manifest.jsonl').write_text(''.join(json.dumps(row) + '\n' for row in rows))


@pytest.mark.parametrize('survey', ['acs', 'cps'])
def test_historical_delivery_citations(releases, legacy_manifest, survey):
    root, rows = legacy_manifest
    write_manifest(root, rows)
    _, deliveries = audit.read_inputs(root, survey, json.loads(releases[survey][1].read_bytes()))
    assert all(citation['through_date'] is None for delivery in deliveries.values()
               for citation in delivery['raw_citations'])


@pytest.mark.parametrize('prefix,field,value,reason', [
    ('cps/monthly/', 'source_url', None, 'input_evidence'),
    ('cps/asec/', 'retrieved_at', '2001-01-01T00:00:00+00:00', 'input_evidence'),
    ('cps/monthly/', 'through_date', '2026-01-01', 'input_evidence'),
    ('references/ipums-verification/references/receipt.json', 'through_date', None,
     'input_evidence'),
    ('references/stage12-cps-earnings/earnings_fixture/hourly_topcodes.html', 'through_date',
     None, 'earnings_evidence'),
])
def test_historical_citation_metadata_remains_binding(releases, legacy_manifest, prefix, field,
                                                       value, reason):
    root, rows = legacy_manifest
    row = next(row for row in rows if row['path'].startswith(prefix))
    if value is None:
        del row[field]
    else:
        row[field] = value
    write_manifest(root, rows)
    with pytest.raises(audit.Invalid, match=f'^{reason}$'):
        audit.read_inputs(root, 'cps', json.loads(releases['cps'][1].read_bytes()))


def test_historical_delivery_bytes_must_match_agreeing_citations(releases, legacy_manifest):
    root, rows = legacy_manifest
    write_manifest(root, rows)
    file, = (root / 'raw/acs/core').glob('*/*.xml')
    data = bytearray(file.read_bytes())
    data[-1] ^= 1
    file.write_bytes(data)
    with pytest.raises(audit.Invalid, match='^member_identity$'):
        audit.read_inputs(root, 'acs', json.loads(releases['acs'][1].read_bytes()))


def audit_occ_categories(tmp_path, categories_xml, frozen_pairs):
    xml = tmp_path / 'codebook.xml'
    xml.write_text(
        '<codeBook xmlns="ddi:codebook:2_5"><dataDscr><var name="OCC">'
        + categories_xml + '</var></dataDscr></codeBook>'
    )
    frozen = [{'value': value, 'label': label} for value, label in frozen_pairs]
    return audit.domains(xml, {'variables': [{'name': 'OCC', 'categories': frozen}]})


@pytest.mark.parametrize('label_xml', ['<labl/>', '<labl>  </labl>', ''])
def test_ddi_domains_empty_label_preserves_occupation_code(tmp_path, label_xml):
    category = f'<catgry><catValu>0000</catValu>{label_xml}</catgry>'
    assert audit_occ_categories(tmp_path, category, [('0000', None)]) == {'OCC': {'0000': None}}


def test_ddi_domains_read_complete_text_and_preserve_internal_space(tmp_path):
    category = ('<catgry><catValu>  00<em>0</em>1 </catValu>'
                '<labl>  Sales  <em>and</em> service </labl></catgry>')
    label = 'Sales  and service'
    assert audit_occ_categories(tmp_path, category, [('0001', label)]) == {'OCC': {'0001': label}}


@pytest.mark.parametrize('value,label', [
    ('0', 'Technician'), ('0000', 'Engineer'), ('0000', None),
])
def test_ddi_domains_require_frozen_code_and_label(tmp_path, value, label):
    category = '<catgry><catValu>0000</catValu><labl>Technician</labl></catgry>'
    with pytest.raises(audit.Invalid, match='^input_evidence$'):
        audit_occ_categories(tmp_path, category, [(value, label)])


@pytest.mark.parametrize('values,frozen_value', [
    ('<catgry/>', None),
    ('<catgry><catValu> </catValu></catgry>', ' '),
    ('<catgry><catValu>0000</catValu></catgry>' * 2, '0000'),
    ('<catgry><catValu>0000</catValu></catgry><catgry><catValu> 0000 </catValu></catgry>',
     '0000'),
])
def test_ddi_domains_reject_missing_or_duplicate_codes(tmp_path, values, frozen_value):
    with pytest.raises(audit.Invalid, match='^input_evidence$'):
        audit_occ_categories(tmp_path, values, [(frozen_value, None)])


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


@pytest.mark.parametrize('defect', ['unregistered', 'receipt_hash', 'receipt_size', 'empty',
                                    'unrelated', 'negated', 'hidden', 'wrong_rule', 'duplicate'])
def test_earnings_receipt_requires_registered_affirmative_evidence(releases, tmp_path, defect):
    root, selection, directory, _ = releases['cps']
    selected = json.loads(selection.read_bytes())
    manifest = root / 'raw/manifest.jsonl'
    snapshot = root / 'raw/references/stage12-cps-earnings' / selected['earnings']['id']
    receipt = snapshot / 'receipt.json'
    document = snapshot / 'hourly_topcodes.html'
    index, inputs = directory / 'outputs.json', directory / 'inputs.json'
    files = [manifest, receipt, document, inputs, index]
    saved = {p: p.read_bytes() for p in files}
    try:
        records = [json.loads(line) for line in saved[manifest].splitlines()]
        receipt_name = receipt.relative_to(root / 'raw').as_posix()
        if defect == 'unregistered':
            records = [r for r in records if r['path'] != receipt_name]
        elif defect in ('receipt_hash', 'receipt_size'):
            registration, = [r for r in records if r['path'] == receipt_name]
            if defect == 'receipt_hash':
                registration['sha256'] = '0' * 64
            else:
                registration['size'] += 1
        else:
            data = json.loads(saved[receipt])
            original = data['originals']['hourly_topcodes']
            rule, = [r for r in original['rules'] if r['rule'] == 'common_ceiling']
            locator = rule['locator']
            if defect in ('negated', 'hidden'):
                replacement = ('Never use ' + locator if defect == 'negated' else
                               '<script>' + locator + '</script>')
                document.write_text(document.read_text().replace(locator, replacement))
                original['citation'].update(target_io.file_record(document))
            elif defect == 'duplicate':
                original['rules'].append(rule.copy())
            elif defect == 'wrong_rule':
                rule['locator'] = next(r['locator'] for r in original['rules']
                                       if r['rule'] == 'monthly_cap')
            else:
                rule['locator'] = '' if defect == 'empty' else 'IPUMS'
            receipt.write_text(json.dumps(data))
            for r in records:
                if r['path'] == receipt_name:
                    r.update(target_io.file_record(receipt))
                if r['path'] == original['citation']['path']:
                    r.update(original['citation'])
            pin = hashlib.sha256(receipt.read_bytes()).hexdigest()
            selected['earnings']['sha256'] = pin
            child = json.loads(saved[inputs])
            child['selection'] = selected
            child['receipts']['earnings']['receipt_sha256'] = pin
            inputs.write_text(json.dumps(child))
            inventory = json.loads(saved[index])
            inventory['inputs.json'] = target_io.file_record(inputs)
            index.write_text(json.dumps(inventory))
        manifest.write_text(''.join(json.dumps(r) + '\n' for r in records))
        file = tmp_path / 'selection.json'
        file.write_text(json.dumps(selected))
        current = (root, file, directory, hashlib.sha256(index.read_bytes()).hexdigest())
        outcome = check(current, tmp_path / 'check', 'cps')
        assert outcome['status'] == 'invalid'
        assert outcome['reasons'] == {'earnings_evidence': 1}
    finally:
        for p, data in saved.items():
            p.write_bytes(data)


@pytest.mark.parametrize('tamper', ['selected_pin', 'inventory_bytes'])
def test_wrong_upstream_pin_prevents_scientific_comparison(releases, tmp_path, tamper):
    root, file, directory, pin = releases['cps']
    selection = json.loads(file.read_bytes())
    inventory = root / 'derived/codes' / selection['codes']['id'] / 'outputs.json'
    previous = inventory.read_bytes()
    try:
        if tamper == 'selected_pin':
            selection['codes']['sha256'] = '0' * 64
        else:
            # Keep all members, embedded lineage and selected identity logically identical.
            inventory.write_bytes(previous + b'\n')
        wrong = tmp_path / 'wrong.json'
        wrong.write_text(json.dumps(selection))
        result = check((root, wrong, directory, pin), tmp_path / 'audit', 'cps')
        assert result == {'status': 'invalid', 'reasons': {'input_pin': 1}}
    finally:
        inventory.write_bytes(previous)


@pytest.mark.parametrize('damaged', ['extra_state_pair', 'missing_replicate'])
def test_migration_key_union_and_intermediate_replicate(releases, tmp_path, damaged):
    release = releases['cps']
    directory = release[2]
    table = 'targets' if damaged == 'extra_state_pair' else 'replicates'
    file, index = directory / (table + '.parquet'), directory / 'outputs.json'
    old, old_index = file.read_bytes(), index.read_bytes()
    try:
        frame = pl.read_parquet(file)
        migration = frame.filter(family='migration_flow', sample_set='asec-2025',
                                 measure='forward_share', universe='interstate_movers:strict')
        if damaged == 'extra_state_pair':
            # A new well-typed edge within the 51-state frame, under a previously absent origin.
            extra = migration[:1].with_columns(pl.lit('geography:2025:state:56').alias('unit_a'))
            assert frame.filter(unit_a='geography:2025:state:56').is_empty()
            changed = pl.concat([frame, extra]).sort(audit.ORDER[table])
        else:
            stat = migration.filter(replicate=77).row(0, named=True)
            changed = frame.filter(~pl.all_horizontal(pl.col(k) == stat[k]
                                                      for k in audit.ORDER[table]))
        changed.write_parquet(file)
        inventory = json.loads(old_index)
        inventory[file.name] = target_io.file_record(file)
        index.write_text(json.dumps(inventory))
        pin = hashlib.sha256(index.read_bytes()).hexdigest()
        result = check(release, tmp_path / 'check', 'cps', pin)
        assert result['status'] == 'unequal'
        assert result['extra_rows'] == (damaged == 'extra_state_pair')
        assert result['missing_keys'] == result['missing_rows'] == (damaged == 'missing_replicate')
        assert result['reasons'] == {('extra_key' if damaged == 'extra_state_pair'
                                      else 'missing_key'): 1}
    finally:
        file.write_bytes(old)
        index.write_bytes(old_index)


def test_negative_total_quantile_replicate_remains_undefined():
    frame = pl.DataFrame({'v': [10, 30], 'component': ['2023', '2023'],
                          'PERWT': [1, 2], 'REPWTP1': [2, -3]})
    meta = dict(source='acs', count=1, point='PERWT', components=['2023', '2024'])
    parts, series = estimates.profile_mass(frame.lazy(), meta, 'UHRSWORK', [])
    assert series['quantile_50'] == [(3, 3, 30.0), (-1, -1, None)]
    stat = dict(frame='native', measure='quantile_50')
    records = list(estimates.emit(stat, parts['quantile_50'], series['quantile_50'],
                                  divisor=2, method='replicate', flags=[]))
    replicate, = [r for t, r in records if t == 'replicates']
    assert (replicate['estimate'], replicate['reason']) == (None, 'nonpositive_total')


def test_float_tolerance_absolute_boundary_and_relative_term(tmp_path):
    import math
    import sqlite3
    from contextlib import closing

    with closing(sqlite3.connect(tmp_path / 'fields.sqlite')) as db:
        book = audit.Book(db, ('2023', '2024'))
        book.fields_equal({'se': 1_000_000.0}, {'se': 1_000_000.0000005}, 'share')
        book.fields_equal({'se': 0.0}, {'se': 1e-8}, 'share')
        assert not book.fields
        book.fields_equal({'se': 0.0}, {'se': math.nextafter(1e-8, math.inf)}, 'share')
        assert book.fields == {'se': 1}


def test_fresh_fractional_monthly_publication_rounds_mass_once(releases, tmp_path):
    from decimal import Decimal

    root, file, _, _ = releases['cps']
    # Always invoke the real producer here, including during repeated mutation probes.
    result = worker_profile_bundle.build(root, 'cps', 'fractional', json.loads(file.read_bytes()))
    directory = Path(result['directory'])
    pin = result['outputs_sha256']
    targets = pl.read_parquet(directory / 'targets.parquet')
    support = pl.read_parquet(directory / 'support.parquet')
    for family in ('worker_profile', 'staffing_pattern'):
        stats = support.filter(family=family, source='cps', frame='native', component='pool',
                               cell_weight_sum_exact='2.8000',
                               denominator_weight_sum_exact='2.8000')
        assert stats.height and stats['n_unweighted'].min() == 40
        assert set(stats['cell_mass']) == set(stats['denominator_mass']) == {0.14}
        public = targets.join(stats.select(audit.STAT), on=audit.STAT, how='semi')
        assert public.height == stats.height and set(public['n_weighted']) == {0.14}
    monthly = pl.read_parquet(directory / 'diagnostics.parquet').filter(
        pl.col('family').is_in(['worker_profile', 'staffing_pattern']),
        pl.col('weight_sum_exact').is_not_null(), source='cps')
    assert monthly.filter(weight_sum_exact='0.1400').height
    for mass, weighted in monthly.select('weight_sum_exact', 'weighted_mass').iter_rows():
        assert weighted == float(Decimal(mass) / 20)
    selection = json.loads(file.read_bytes())
    verified = worker_profile_bundle.verify(root, 'cps', 'fractional', selection,
                                            outputs_sha256=pin)
    assert verified['status'] == 'verified'
    assert check((root, file, directory, pin), tmp_path / 'checked', 'cps')['status'] == 'equal'
