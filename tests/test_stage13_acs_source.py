import json
import shutil
from decimal import Decimal

import polars as pl
import pytest
from acs_target_fixtures import authenticated_mapping, prepare_target_delivery

from embedding_data import stage13_acs_source as source
from embedding_data import stage13_inputs as inputs

def prepare(profile, ddi, frame):
    ddi, frame = prepare_target_delivery(profile, ddi, frame)
    if profile == 'five_year':
        next(v for v in ddi['variables'] if v['name'] == 'SAMPLE')['categories'][0][
            'value'] = '202403'
        frame = frame.with_columns(pl.lit(202403).alias('SAMPLE'),
                                   (pl.col('MULTYEAR') - 2025).alias('REPWTP37'),
                                   pl.when(pl.col('MULTYEAR') == 2020).then(110)
                                   .otherwise(1).alias('MIGPLAC1'),
                                   pl.when(pl.col('MULTYEAR') == 2020).then(2)
                                   .otherwise(100).alias('MIGPUMA1'))
        frame = pl.concat([frame, frame.head(1)])
    return ddi, frame


@pytest.fixture(scope='module')
def selection(tmp_path_factory):
    with pytest.MonkeyPatch.context() as patch:
        fixture = authenticated_mapping(tmp_path_factory.mktemp('mapping'), patch, prepare)
        root, req = fixture['data_dir'], fixture['request']
        runs = []
        for key, name, pin in [('ipums', req.ipums_run, req.ipums_outputs_sha256),
                               ('mapping', 'mapping', fixture['mapping_outputs_sha256'])]:
            patch.setitem(inputs.APPROVED, key, (name, pin))
            runs.append(inputs.open_run(root, key, dict(id=name, sha256=pin), members=frozenset()))
        yield root, *runs


def test_metadata_before_observations(selection, monkeypatch):
    root, ipums, mapping = selection
    original = inputs._bytes

    def guard(path, record):
        assert 'canonical' not in path.name and not path.name.endswith('.csv.gz')
        assert path.parent.name != 'five_year' or path.suffix != '.parquet'
        return original(path, record)

    monkeypatch.setattr(inputs, '_bytes', guard)
    metadata = source.five_year_metadata(ipums, mapping, root)
    assert metadata['sample_id'] == 'us2024c'
    assert metadata['delivery_id'] == ipums.inputs['deliveries'][source.PROFILE]['delivery_id']
    assert metadata['parquet_sha256'] == (
        ipums.inputs['deliveries'][source.PROFILE]['parquet_record']['sha256'])
    assert list(metadata['component_years']) == list(range(2020, 2025))
    assert set(metadata['registry_paths']) == {
        'acs_code_lookup', 'acs_area_lookup', 'puma_county_factors', 'county_reference'}


def test_positional_signed_weights_and_recodes(selection, tmp_path):
    root, ipums, mapping = selection
    with source.open_five_year(root, ipums, mapping, tmp_path) as lazy:
        plan = lazy.show_graph(plan_stage='physical', engine='streaming', raw_output=True)
        assert 'in-memory-join' not in plan
        assert 'zip-strict' in plan
        rows = lazy.collect(engine='streaming')
        assert rows['source_row'].dtype == pl.UInt64
        assert rows['source_row'].to_list() == list(range(6))
        assert rows['MULTYEAR'].to_list() == [2020, 2021, 2022, 2023, 2024, 2020]
        assert rows['YEAR'].to_list() == [2024] * 6
        assert rows['SAMPLE'].to_list() == [202403] * 6
        assert rows['PERWT'].to_list() == [Decimal('100.25')] * 6
        assert rows['REPWTP37'].to_list() == [Decimal(v) for v in (-5, -4, -3, -2, -1, -5)]
        assert rows['flag_source_industry_recoded'].to_list() == [True] * 3 + [False] * 2 + [True]
        assert rows['workplace_flag_source_geography_recoded'].to_list() == [
            True, True, False, False, False, True]
        assert rows['migration_flag_source_geography_recoded'].to_list() == [
            False, True, False, False, False, False]
        assert rows['migration_source_allocation_status'].unique().to_list() == [
            'not_allocated_or_niu']
        assert rows['industry_native_finest_candidates'].dtype == pl.List(pl.String)
        assert set(source.WEIGHT_NAMES) <= set(rows.columns)
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize(('field', 'reason'), [
    ('migration_flag_source_geography_recoded', 'annotations contradict'),
    ('REPWTP37', 'original source values'),
])
def test_authenticated_shift_refused(selection, tmp_path, monkeypatch, field, reason):
    from embedding_data import manifest, target_io

    old_root, old_ipums, old_mapping = selection
    root = tmp_path / 'data'
    shutil.copytree(old_root, root)
    directory = root / inputs.ROOTS['mapping'] / old_mapping.run_id
    file = directory / source.COMPANION
    rows = pl.read_parquet(file)
    shifted = rows.with_columns(pl.col(field).shift(1, fill_value=rows[field][-1]))
    assert not shifted[field].equals(rows[field])
    shifted.write_parquet(file)
    inventory = directory / 'outputs.json'
    records = json.loads(inventory.read_bytes())
    records[file.name] = target_io.file_record(file)
    target_io.write_json(inventory, records)
    pin = manifest.sha256_file(inventory)
    monkeypatch.setitem(inputs.APPROVED, 'mapping', (old_mapping.run_id, pin))
    mapping = inputs.open_run(root, 'mapping', dict(id=old_mapping.run_id, sha256=pin),
                              members=frozenset())
    ipums = inputs.open_run(root, 'ipums', dict(id=old_ipums.run_id, sha256=old_ipums.pin),
                            members=frozenset())
    with pytest.raises(ValueError, match=reason), source.open_five_year(root, ipums, mapping,
                                                                       tmp_path / 'scratch'):
        pytest.fail('shifted companion yielded')


def test_missing_last_replicate(tmp_path):
    from acs_target_fixtures import weights

    row = weights('1')
    del row['REPWTP80']
    file = tmp_path / 'weights.csv'
    pl.DataFrame([row]).write_csv(file)
    ddi = {'variables': [{'name': name, 'implied_decimals': 0} for name in row]}
    with pytest.raises(ValueError, match='replicate'):
        source._weights(file, ddi)


def test_context_reauthenticates_original_on_exit(selection, tmp_path):
    old_root, old_ipums, old_mapping = selection
    root = tmp_path / 'copy'
    shutil.copytree(old_root, root)
    ipums, mapping = (inputs.open_run(root, r.key, dict(id=r.run_id, sha256=r.pin),
                                     members=frozenset()) for r in (old_ipums, old_mapping))
    original = root / ipums.inputs['deliveries'][source.PROFILE]['parquet']
    scratch = tmp_path / 'scratch'
    with pytest.raises(ValueError, match='selected file changed'):
        with source.open_five_year(root, ipums, mapping, scratch) as rows:
            assert rows.select(pl.len()).collect().item() == 6
            with original.open('ab') as stream:
                stream.write(b'changed')
    assert not list(scratch.iterdir())



def test_component_counts_reject_redistributed_mass(selection, tmp_path, monkeypatch):
    root, ipums, mapping = selection
    select = source._selection

    def redistribute(*args, **kwargs):
        first, second, delivery, counts, paths = select(*args, **kwargs)
        counts = counts.with_columns(
            pl.when(pl.col('multyear') == 2020).then(1)
            .when(pl.col('multyear') == 2023).then(2)
            .otherwise(pl.col('rows')).cast(pl.UInt64).alias('rows'))
        assert counts['rows'].sum() == delivery.parquet_record['rows']
        return first, second, delivery, counts, paths

    monkeypatch.setattr(source, '_selection', redistribute)
    with pytest.raises(ValueError, match='component counts differ'), source.open_five_year(
            root, ipums, mapping, tmp_path):
        pytest.fail('incorrect component counts yielded')


def test_metadata_rejects_substituted_geography_inventory(selection, tmp_path):
    old_root, old_ipums, old_mapping = selection
    root = tmp_path / 'copy'
    shutil.copytree(old_root, root)
    ipums, mapping = (inputs.open_run(root, r.key, dict(id=r.run_id, sha256=r.pin),
                                     members=frozenset()) for r in (old_ipums, old_mapping))
    geo = mapping.inputs['selected_upstreams']['provenance']['geography']
    inventory = root / 'derived/geography' / geo['run_id'] / 'outputs.json'
    with inventory.open('ab') as stream:
        stream.write(b' ')
    with pytest.raises(ValueError, match='Stage 5 detached inventory pin'):
        source.five_year_metadata(ipums, mapping, root)


@pytest.mark.parametrize('change', ['identical_original', 'restore_companion', 'before_yield'])
def test_file_identity_survives_selection_and_collect(selection, tmp_path, monkeypatch, change):
    old_root, old_ipums, old_mapping = selection
    root = tmp_path / 'copy'
    shutil.copytree(old_root, root)
    ipums, mapping = (inputs.open_run(root, r.key, dict(id=r.run_id, sha256=r.pin),
                                     members=frozenset()) for r in (old_ipums, old_mapping))
    original = root / ipums.inputs['deliveries'][source.PROFILE]['parquet']
    companion = mapping.members['inputs.json'].parent / source.COMPANION
    temp = tmp_path / 'replacement'
    if change == 'before_yield':
        align = source._ordered_weights

        def replace_after_alignment(*args):
            align(*args)
            shutil.copyfile(original, temp)
            temp.replace(original)

        monkeypatch.setattr(source, '_ordered_weights', replace_after_alignment)
    collected_years = None
    yielded = False
    with pytest.raises(ValueError, match='selected file changed'):
        with source.open_five_year(root, ipums, mapping, tmp_path / 'scratch') as rows:
            yielded = True
            if change == 'identical_original':
                shutil.copyfile(original, temp)
                temp.replace(original)
            elif change == 'restore_companion':
                companion.rename(temp)
                try:
                    pl.scan_parquet(temp).with_columns(pl.lit(1999, dtype=pl.Int64).alias(
                        'YEAR')).sink_parquet(companion, maintain_order=True)
                    collected_years = rows.select('YEAR').collect()['YEAR'].unique().to_list()
                finally:
                    temp.replace(companion)
    assert yielded == (change != 'before_yield')
    if change == 'restore_companion':
        assert collected_years == [1999]


@pytest.mark.parametrize('change', ['shifted', 'missing', 'duplicate'])
def test_invalid_exact_weight_ordinals_refused(selection, tmp_path, monkeypatch, change):
    root, ipums, mapping = selection
    weights = source._weights

    def changed_ordinals(*args):
        exact, diagnostics = weights(*args)
        position = pl.col('source_row')
        if change == 'missing':
            exact = exact.filter(position != 2)
        else:
            ordinal = position + 1 if change == 'shifted' else position.replace(2, 1)
            exact = exact.with_columns(ordinal.alias('source_row'))
        return exact, diagnostics

    monkeypatch.setattr(source, '_weights', changed_ordinals)
    with pytest.raises(ValueError, match='ordered source values or row counts'):
        with source.open_five_year(root, ipums, mapping, tmp_path):
            pytest.fail('yielded weights with incorrect ordinals')
