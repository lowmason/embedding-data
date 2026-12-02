'''Exact source positions, measured DDI evidence and independent conversion checks.'''

import json
from copy import deepcopy
from decimal import Decimal

import polars as pl
import pytest
from worker_profile_fixtures import SAMPLES, seed_profiles

from embedding_data.worker_profile_inputs import select_inputs
from embedding_data.worker_profile_rules import feature_rules, flag_status, value_status
from embedding_data.worker_profile_sources import aligned_source

def select_source(tmp_path, profile, **changes):
    fixture = seed_profiles(tmp_path, source_cases={profile: changes})
    bundle = profile.split('/')[0]
    return select_inputs(fixture.root, bundle, getattr(fixture, bundle))


@pytest.mark.parametrize(('profile', 'weight'), [
    ('acs/core', 'PERWT'), ('cps/monthly', 'EARNWT'), ('cps/asec', 'ASECWT')])
def test_distinct_source_positions(tmp_path, profile, weight):
    selected = select_source(tmp_path, profile)
    scratch = tmp_path / 'scratch'
    with aligned_source(selected, profile, scratch) as lazy:
        frame = lazy.collect()
        rows = frame.head(2)
        assert rows['source_row'].to_list() == [0, 1]
        assert rows['source_row'].dtype == pl.UInt64
        assert rows[weight].dtype == pl.Decimal(38, 2)
        assert rows[weight].sum() == Decimal('0.30')
        assert frame['sample_id'].unique(maintain_order=True).to_list() == SAMPLES[profile]
        assert frame['source'].unique().to_list() == [profile]
        if profile == 'cps/monthly':
            assert rows['HOURWAGE2_cents'].to_list() == [1542, 1542]
            assert rows['EARNWEEK2_cents'].to_list() == [50005, 50005]
            assert rows['WTFINL'].sum() == Decimal('5.02')
            assert frame['period'].n_unique() == 20
        else:
            assert rows['REPWTP1'].min() == Decimal('-0.25')
            if profile == 'acs/core':
                assert rows['INCWAGE_CPIU_2010'][0] == 48567.25 and rows['UHRSWORK'][0] == 99
                assert 'industry_code_lookup_id' in rows
    assert list(scratch.iterdir()) == []


@pytest.mark.parametrize(('profile', 'column'), [
    ('acs/core', 'AGE'), ('cps/monthly', 'EARNWT'), ('cps/monthly', 'WTFINL'),
    ('cps/asec', 'REPWTP160'), ('acs/core', 'REPWTP80'), ('cps/monthly', 'AGE')])
def test_position_shift_refused(tmp_path, profile, column):
    def before(rows):
        rows[0][column] = 25 if column == 'AGE' else '1.25'

    def swap(rows):
        rows[0][column], rows[1][column] = rows[1][column], rows[0][column]

    selected = select_source(tmp_path, profile, rows=before, raw_after_conversion=swap)
    with pytest.raises(ValueError, match='ordered|position|conversion'):
        with aligned_source(selected, profile, tmp_path / 'scratch'):
            pytest.fail('accepted a positionally shifted source')


@pytest.mark.parametrize('change', ['source_row', 'source_parquet_sha256', 'acs_sample_id',
                                    'PERWT'])
def test_companion_alignment(tmp_path, change):
    def alter(frame):
        wrong = {'source_row': pl.lit(0, dtype=pl.UInt64),
                 'source_parquet_sha256': pl.lit('e' * 64),
                 'acs_sample_id': pl.lit('us2023a'), 'PERWT': pl.lit(0.99)}
        return frame.with_columns(wrong[change].alias(change))

    selected = select_source(tmp_path, 'acs/core', companion=alter)
    with pytest.raises(ValueError):
        with aligned_source(selected, 'acs/core', tmp_path / 'scratch'):
            pytest.fail('accepted altered Stage 8 evidence')


def test_manifest_sample_order_is_binding(tmp_path, monkeypatch):
    selected = select_source(tmp_path, 'cps/monthly')
    source = selected.deliveries['cps/monthly']
    # Isolate this adapter's check from the separate Task 1 digest check.
    monkeypatch.setattr(type(selected), 'verify', lambda self: None)
    definition = json.loads(source.extract.read_text())
    definition['samples'] = dict(reversed(definition['samples'].items()))
    source.extract.write_text(json.dumps(definition))
    with pytest.raises(ValueError):
        with aligned_source(selected, 'cps/monthly', tmp_path / 'scratch'):
            pytest.fail('accepted reordered sample IDs')


@pytest.mark.parametrize(('profile', 'change'), [
    ('acs/core', 'year'), ('cps/monthly', 'absent'), ('cps/asec', 'wrong_month')])
def test_observed_periods_require_selected_samples(tmp_path, profile, change):
    def alter(rows):
        if change == 'year':
            rows[0]['YEAR'] = 2023
        elif change == 'absent':
            rows.pop()
        else:
            rows[0]['MONTH'] = 4

    selected = select_source(tmp_path, profile, rows=alter)
    with pytest.raises(ValueError, match='sample|period'):
        with aligned_source(selected, profile, tmp_path / 'scratch'):
            pytest.fail('accepted incompatible sample observations')


@pytest.mark.parametrize(('profile', 'last'), [('acs/core', 80), ('cps/asec', 160)])
def test_helper_cannot_replace_numbered_replicate(tmp_path, profile, last):
    def omit(rows):
        for row in rows:
            assert 'REPWTP' in row
            del row[f'REPWTP{last}']

    selected = select_source(tmp_path, profile, rows=omit)
    with pytest.raises(ValueError, match='weight|replicate'):
        with aligned_source(selected, profile, tmp_path / 'scratch'):
            pytest.fail('accepted missing numbered replicate')


@pytest.mark.parametrize(('column', 'value'), [
    ('HOURWAGE2', '12.345'), ('EARNWEEK2', '1e2'), ('WTFINL', '-1.0'), ('EARNWT', 'bad')])
def test_malformed_amounts_refused(tmp_path, column, value):
    def alter(rows):
        rows[0][column] = value

    selected = select_source(tmp_path, 'cps/monthly', rows=alter)
    with pytest.raises(ValueError):
        with aligned_source(selected, 'cps/monthly', tmp_path / 'scratch'):
            pytest.fail('accepted invalid amount')


def test_absent_or_null_flag_and_niu_value(tmp_path):
    def omit(rows):
        for row in rows:
            del row['QEDUC']

    selected = select_source(tmp_path, 'cps/monthly', rows=omit, metadata=lambda m: m.pop('QEDUC'))
    profile = 'cps/monthly'
    rules = feature_rules(profile, selected.deliveries[profile].ddi)
    assert rules['flags']['QEDUC']['availability'] == 'unavailable'
    assert flag_status(rules, 'QEDUC', None) == 'unavailable'
    assert flag_status(rules, 'QAGE', None) == 'unavailable'
    assert flag_status(rules, 'QEMPSTAT', 0, applicable=False) == 'not_applicable'
    assert value_status(rules, 'SEX', 9) == 'not_applicable'
    assert value_status(rules, 'UHRSWORK1', 997) == 'hours_vary'
    assert value_status(rules, 'UHRSWORK1', 40) == 'valid'
    assert value_status(rules, 'AGE', 99) == 'valid'
    assert set(rules['unavailable_features']) == {'DEGFIELD', 'DEGFIELD2', 'WKSWORK2'}
    with aligned_source(selected, profile, tmp_path / 'scratch') as frame:
        assert 'EDUC' in frame.collect_schema()


def test_codebook_field_and_flag_binding(tmp_path):
    profile = 'acs/core'
    selected = select_source(tmp_path, profile)
    rules = feature_rules(profile, selected.deliveries[profile].ddi)
    assert rules['fields']['DEGFIELD2']['flags'] == ['QDEGFIELD']
    assert value_status(rules, 'DEGFIELD2', 0) == 'not_applicable'
    assert value_status(rules, 'INCWAGE_CPIU_2010', 999998) == 'unavailable'
    assert value_status(rules, 'INCWAGE_CPIU_2010', 999999) == 'not_applicable'
    assert value_status(rules, 'INCWAGE_CPIU_2010', 0) == 'valid'
    assert value_status(rules, 'EDUCD', 0) == 'ambiguous'
    assert value_status(rules, 'EDUCD', 2) == 'valid'
    assert rules['fields']['WKSWORK2']['categories']['6'] == '50-52 weeks'
    assert rules['fields']['UHRSWORK']['categories']['99'] == '99 (Topcode)'
    assert flag_status(rules, 'QAGE', 4) == 'allocated'
    assert flag_status(rules, 'QAGE', 2) == 'unavailable'
    assert flag_status(rules, 'QEDUC', 4) == 'edited'
    assert 'QDEGFIELD' in rules['flags']['QDEGFIELD']['locator']


def test_earner_and_migration_rules_bind_different_flag_domains(tmp_path):
    selected = select_source(tmp_path, 'cps/monthly')
    rules = feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)
    assert rules['fields']['HOURWAGE2']['flags'] == ['QHOURWAG', 'QPAIDHOU']
    assert [flag_status(rules, 'QPAIDHOU', code) for code in (-1, 0, 1, 2, 3, 4)] == [
        'nonallocation', 'nonallocation', 'unavailable', 'unavailable', 'unavailable', 'allocated']
    assert flag_status(rules, 'QEDUC', 6) == 'longitudinal'
    assert flag_status(rules, 'QEARNWEE', 4) == 'allocated'
    assert value_status(rules, 'HOURWAGE2', 99999) == 'not_applicable'
    assert value_status(rules, 'EARNWEEK2', 99999999) == 'not_applicable'
    asec = feature_rules('cps/asec', selected.deliveries['cps/asec'].ddi)
    assert asec['migration']['job_reasons'] == [4, 5, 6, 8]
    assert asec['flags']['QSTATEFIP']['availability'] == 'unavailable'
    assert [flag_status(asec, 'QMIGRAT1G', i) for i in range(6)] == [
        'nonallocation', 'allocated', *['substate_only'] * 4]
    assert asec['fields']['MIGSTA1']['categories']['91'] == 'Abroad'
    assert asec['fields']['WHYMOVE']['categories']['07'] == 'Retired'


@pytest.mark.parametrize(('profile', 'name', 'part'), [
    ('acs/core', 'QDEGFIELD', 'label'), ('cps/monthly', 'QAGE', 'categories'),
    ('cps/monthly', 'EDUC', 'categories'), ('cps/monthly', 'HOURWAGE2', 'implied_decimals'),
    ('cps/monthly', 'EARNWEEK2', 'instructions'), ('acs/core', 'INCWAGE', 'instructions'),
    ('cps/asec', 'QMIGRAT1G', 'categories'), ('cps/asec', 'WHYMOVE', 'categories')])
def test_contrary_codebook_evidence_refused(tmp_path, profile, name, part):
    selected = select_source(tmp_path, profile)
    ddi = deepcopy(selected.deliveries[profile].ddi)
    item = next(v for v in ddi['variables'] if v['name'] == name)
    if part == 'categories':
        item[part][-1]['label'] = 'Contrary documented meaning'
    elif part == 'instructions':
        item[part] = ['Codes1234 = Not in universe']
    else:
        item[part] = 0 if part == 'implied_decimals' else 'Only the first degree slot'
    with pytest.raises(ValueError):
        feature_rules(profile, ddi)


def test_unknown_flag_fails_even_on_inapplicable_row(tmp_path):
    def alter(rows):
        rows[0].update(QHOURWAG=7, PAIDHOUR=1)

    selected = select_source(tmp_path, 'cps/monthly', rows=alter)
    with pytest.raises(ValueError, match='flag'):
        with aligned_source(selected, 'cps/monthly', tmp_path / 'scratch'):
            pytest.fail('unknown nonmissing evidence code')


def test_registered_earnings_periods_and_released_topcodes(tmp_path):
    selected = select_source(tmp_path, 'cps/monthly')
    fields = feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)['fields']
    assert fields['EARNWEEK2']['period'] == 'usual week at current job'
    assert fields['EARNWEEK2']['topcode'] == 'released monthly topcode'
    assert fields['HOURWAGE2']['topcode'] == 'minimum of full-delivery monthly non-NIU maxima'
    assert fields['HOURWAGE2']['value_field'] == 'HOURWAGE2_cents'
    assert fields['HOURWAGE2']['applicability_field'] == 'HOURWAGE2_cents'
    acs = select_source(tmp_path / 'acs', 'acs/core')
    fields = feature_rules('acs/core', acs.deliveries['acs/core'].ddi)['fields']
    assert fields['INCWAGE_CPIU_2010']['period'] == 'past 12 months'
    assert fields['INCWAGE_CPIU_2010']['applicability_field'] == 'INCWAGE'
    assert fields['INCWAGE_CPIU_2010']['topcode'] == 'released state-specific income edit'


def test_alignment_rechecks_inputs_on_context_exit(tmp_path):
    selected = select_source(tmp_path, 'acs/core')
    source = selected.deliveries['acs/core']
    with pytest.raises(ValueError):
        with aligned_source(selected, 'acs/core', tmp_path / 'scratch') as frame:
            assert frame.select(pl.len()).collect().item() == 3
            with source.xml.open('ab') as file:
                file.write(b' ')


def test_monthly_hours_use_released_0_through_99_and_documented_specials(tmp_path):
    selected = select_source(tmp_path, 'cps/monthly')
    rules = feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)
    values = [-1, 0, 40, 99, 100, 996, 997, 998, 999, 1000, None]
    assert [value_status(rules, 'UHRSWORK1', v) for v in values] == [
        'unavailable', 'valid', 'valid', 'valid', 'unavailable', 'unavailable', 'hours_vary',
        'unavailable', 'not_applicable_or_missing', 'unavailable', 'unavailable']
    assert rules['fields']['UHRSWORK1']['topcode'] == '99 = 99 hours per week or more'


@pytest.mark.parametrize(('profile', 'field', 'bad'), [
    ('acs/core', 'INCWAGE', 'bad'), ('acs/core', 'INCWAGE_CPIU_2010', 'NaN'),
    ('cps/monthly', 'HOURWAGE2', '9876543210123456789.33')])
def test_malformed_money_refuses_before_yield(tmp_path, profile, field, bad):
    def alter(rows):
        rows[0][field] = bad

    selected = select_source(tmp_path, profile, rows=alter)
    with pytest.raises(ValueError, match='wage|earnings'):
        with aligned_source(selected, profile, tmp_path / 'scratch'):
            pytest.fail('yielded a malformed amount')


@pytest.mark.parametrize('profile', ['acs/core', 'cps/monthly', 'cps/asec'])
def test_truncated_raw_conversion_refused(tmp_path, profile):
    selected = select_source(tmp_path, profile, raw_after_conversion=lambda rows: rows.pop())
    with pytest.raises(ValueError, match='ordered|row count'):
        with aligned_source(selected, profile, tmp_path / 'scratch'):
            pytest.fail('accepted a truncated raw delivery')


@pytest.mark.parametrize('alteration', ['extra_replicate', 'missing_weight'])
def test_required_weight_domain_is_complete(tmp_path, alteration):
    def alter(rows):
        if alteration == 'missing_weight':
            rows[0]['PERWT'] = None
        else:
            for row in rows:
                row['REPWTP81'] = '0.10'

    selected = select_source(tmp_path, 'acs/core', rows=alter)
    with pytest.raises(ValueError, match='weight|replicate'):
        with aligned_source(selected, 'acs/core', tmp_path / 'scratch'):
            pytest.fail('accepted a different design or absent row weight')


def test_nonstate_category_and_household_state_evidence(tmp_path):
    selected = select_source(tmp_path, 'cps/asec')
    ddi = selected.deliveries['cps/asec'].ddi
    rules = feature_rules('cps/asec', ddi)
    assert value_status(rules, 'STATEFIP', 11) == 'valid'
    assert value_status(rules, 'STATEFIP', 88) == 'nonstate'
    assert value_status(rules, 'STATEFIP', 99) == 'unavailable'
    assert value_status(rules, 'MIGSTA1', 91) == 'abroad'
    modified = deepcopy(ddi)
    modified['variables'].append({'name': 'QSTATEFIP', 'categories': []})
    with pytest.raises(ValueError, match='household state'):
        feature_rules('cps/asec', modified)


def test_flag_lookup_rejects_undocumented_spelling(tmp_path):
    selected = select_source(tmp_path, 'cps/monthly')
    rules = feature_rules('cps/monthly', selected.deliveries['cps/monthly'].ddi)
    for code in [' 0', '00000', '+0', '13.0']:
        with pytest.raises(ValueError, match='flag'):
            flag_status(rules, 'QPAIDHOU', code)
    assert flag_status(rules, 'QPAIDHOU', '00') == 'nonallocation'


@pytest.mark.parametrize('change', ['swapped_ids', 'different_count', 'missing', 'duplicate',
                                    'raw_dimension', 'wrong_delivery', 'wrong_source'])
def test_reconciles_measured_stage7_samples(tmp_path, change):
    def alter(table):
        if change == 'swapped_ids':
            ids = SAMPLES['cps/monthly'][:2]
            return table.with_columns(pl.col('sample_id').replace(ids, ids[::-1]))
        if change == 'different_count':
            return table.with_columns(rows=pl.col('rows').reverse())
        if change == 'missing':
            return table.slice(1)
        if change == 'duplicate':
            return pl.concat([table, table.head(1)])
        field, value = {'raw_dimension': ('multyear', 2025), 'wrong_source': ('source', 'acs'),
                        'wrong_delivery': ('delivery_id', 'cps_2')}[change]
        return table.with_columns(pl.lit(value, dtype=table.schema[field]).alias(field))

    selected = select_source(tmp_path, 'cps/monthly', sample_counts=alter)
    with pytest.raises(ValueError, match='sample count'):
        with aligned_source(selected, 'cps/monthly', tmp_path / 'scratch'):
            pytest.fail('accepted contradictory Stage 7 sample counts')


@pytest.mark.parametrize('damage', ['bytes', 'schema'])
def test_selected_sample_count_inventory_and_schema(tmp_path, damage):
    def alter(table):
        return table.select(reversed(table.columns)) if damage == 'schema' else table

    fixture = seed_profiles(tmp_path, source_cases={}, sample_count_table=alter)
    if damage == 'bytes':
        file = fixture.dirs['ipums'] / 'sample_counts.parquet'
        pl.read_parquet(file).with_columns(rows=pl.col('rows') + 1).write_parquet(file)
    with pytest.raises(ValueError, match='input_member'):
        select_inputs(fixture.root, 'acs', fixture.acs)


@pytest.mark.parametrize('bad', [-1, 10_000_000])
def test_raw_acs_wage_must_fit_seven_digits_before_yield(tmp_path, bad):
    def alter(rows):
        rows[0]['INCWAGE'] = bad

    selected = select_source(tmp_path, 'acs/core', rows=alter)
    with pytest.raises(ValueError, match='raw wage'):
        with aligned_source(selected, 'acs/core', tmp_path / 'scratch'):
            pytest.fail('yielded an out-of-range ACS raw wage')


def test_wage_encoding_binds_documentation_and_preserves_boundaries(tmp_path):
    def alter(rows):
        rows.extend(dict(rows[0], INCWAGE=value) for value in (0, 999998, 999999, 9_999_999))

    selected = select_source(tmp_path, 'acs/core', rows=alter)
    ddi = selected.deliveries['acs/core'].ddi
    rules = feature_rules('acs/core', ddi)
    field = 'INCWAGE_CPIU_2010'
    assert rules['fields'][field]['applicability_range'] == [0, 9_999_999]
    with aligned_source(selected, 'acs/core', tmp_path / 'scratch') as frame:
        values = frame.select('INCWAGE').tail(4).collect().to_series().to_list()
        assert [value_status(rules, field, v) for v in values] == [
            'valid', 'unavailable', 'not_applicable', 'valid']
    modified = deepcopy(ddi)
    wage = next(v for v in modified['variables'] if v['name'] == 'INCWAGE')
    wage['instructions'] = [text.replace('7-digit', '8-digit') for text in wage['instructions']]
    with pytest.raises(ValueError, match='DDI instructions'):
        feature_rules('acs/core', modified)
