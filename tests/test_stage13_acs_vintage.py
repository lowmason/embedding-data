import pytest

@pytest.mark.parametrize(('candidates', 'sectors', 'scalar', 'status', 'sector'), [
    (['311111'], ['31-33'], 'n1', 'exact_reversible', '31-33'),
    (['311111', '321111'], ['31-33', '31-33'], None, 'common_sector', '31-33'),
    (['311111', '441111'], ['31-33', '44-45'], None, 'cross_sector', None),
    ([], [], None, 'unmapped', None),
])
def test_common_frame_preserves_every_candidate(candidates, sectors, scalar, status, sector):
    from embedding_data.stage13_acs_vintage import classify_industry

    paths = [[s, f'n{i}'] for i, s in enumerate(sectors, 1)]
    row = dict(canonical_finest_candidates=candidates, canonical_candidate_paths=paths,
               canonical_scalar_node_id=scalar)
    actual = classify_industry(row, {'31-33', '44-45'})
    assert actual == dict(status=status, sector_node_id=sector, candidates=candidates,
                          candidate_paths=paths, scalar_node_id=scalar)


def test_detached_codes_inventory_precedes_node_read(tmp_path):
    from embedding_data.stage13_acs_vintage import _node_paths

    directory = tmp_path / 'derived/codes/fixture'
    directory.mkdir(parents=True)
    (directory / 'outputs.json').write_bytes(b'{}')
    pin = '0' * 64
    upstream = {'request': {'codes_run': 'fixture', 'codes_outputs_sha256': pin},
                'provenance': {'codes': {'run_id': 'fixture', 'outputs_sha256': pin}}}
    with pytest.raises(ValueError, match='Stage 4 detached'):
        _node_paths(tmp_path, upstream, {})


def test_grouped_coverage_keeps_typed_units_and_counts_once_per_position():
    import polars as pl

    from embedding_data.stage13_acs_vintage import _coverage

    groups = pl.DataFrame({'industry_code_lookup_id': ['a', 'b', 'c', None],
                           'positions': [4, 3, 2, 1]})
    codes = {'a': {'status': 'exact_reversible'}, 'b': {'status': 'common_sector'},
             'c': {'status': 'cross_sector'}}
    counts = _coverage(groups, codes)
    assert counts['positions'] == 10
    assert counts['typed_units'] == 3
    assert counts['by_status'] == {
        'exact_reversible': {'positions': 4, 'typed_units': 1},
        'common_sector': {'positions': 3, 'typed_units': 1},
        'cross_sector': {'positions': 2, 'typed_units': 1},
        'unmapped': {'positions': 1, 'typed_units': 0}}


def test_annual_migration_quality_and_five_year_suppression_are_distinct():
    from embedding_data.stage13_acs_vintage import COMPONENT_LIMIT, _missing_reason

    scope = {'family': 'migration_flow', 'universe': 'civilian_employed:strict'}
    assert _missing_reason(scope, {'QMIGRAT1'}) == 'annual_missing_strict_migration_quality'
    assert _missing_reason(scope, {'MIGRATE1'}) == 'missing_delivered_field'
    assert COMPONENT_LIMIT['sample_id'] == 'us2024c'
    assert COMPONENT_LIMIT['component_year'] == 2022


def test_vintage_dispositions_requires_annual_scope_receipt(tmp_path):
    from embedding_data.stage13_acs_vintage import vintage_dispositions

    with pytest.raises(ValueError, match='annual scope receipt'):
        vintage_dispositions(tmp_path, None, None, {'scopes': []})


def test_pinned_annual_delivery_and_scoped_membership(tmp_path, monkeypatch):
    import polars as pl
    from acs_target_fixtures import authenticated_mapping, prepare_target_delivery

    from embedding_data import acs_target_contract as contract
    from embedding_data import stage13_inputs as inputs
    from embedding_data.stage13_acs_vintage import vintage_dispositions

    def prepare(profile, ddi, frame):
        ddi, frame = prepare_target_delivery(profile, ddi, frame)
        if profile == 'vintage':
            sample = next(v for v in ddi['variables'] if v['name'] == 'SAMPLE')
            sample['categories'][0]['value'] = '202201'
            frame = frame.head(1).with_columns(pl.lit(202201).alias('SAMPLE'))
            ddi['variables'] = [v for v in ddi['variables'] if v['name'] != 'QMIGRAT1']
            frame = frame.drop('QMIGRAT1')
            frame = pl.concat([frame, frame.with_columns(pl.lit(80).alias('TRANWORK')),
                               frame.with_columns(pl.lit(1).alias('MIGRATE1'))])
        return ddi, frame

    fixture = authenticated_mapping(tmp_path, monkeypatch, prepare)
    req, root = fixture['request'], fixture['data_dir']
    runs = []
    for key, name, pin in [('ipums', req.ipums_run, req.ipums_outputs_sha256),
                           ('mapping', 'mapping', fixture['mapping_outputs_sha256'])]:
        monkeypatch.setitem(inputs.APPROVED, key, (name, pin))
        runs.append(inputs.open_run(root, key, dict(id=name, sha256=pin), members=frozenset()))
    scopes = []
    for p in contract.PRODUCTS:
        if p.base_universe != 'civilian_employed':
            continue
        a, b = contract._endpoint_types(p)
        scopes.append(dict(source='acs', family=p.family, frame=None, sample_set=p.sample_set,
                           vintage=p.vintage, universe=f'{p.base_universe}:{p.evidence_policy}',
                           unit_a_type=a, unit_b_type=b, measure='forward_share',
                           product_id=p.product_id, view=p.view, annual_run_id='annual',
                           annual_sha256='f' * 64, decision_id='rule'))
    scopes.append(dict(source='acs', family='worker_profile', frame='native',
                       sample_set='annual-core-2023-2024', vintage='acs-soc2018',
                       universe='civilian_employed:sensitivity',
                       unit_a_type='acs_occupation_category',
                       unit_b_type='acs_age', measure='category_share', product_id=None, view=None,
                       annual_run_id='profiles', annual_sha256='e' * 64, decision_id='rule'))
    receipt = dict(schema='stage13-r32-applicability-v1', scopes=scopes)
    result = vintage_dispositions(root, *runs, receipt)
    assert result['sample_counts'][0]['sample_id'] == 'us2022a'
    assert result['industry_coverage']['positions'] == result['sample_counts'][0]['rows']
    assert result['sample_counts'][0]['rows'] == 3
    assert result['weights']['signed_replicates'] == 80
    for row, scope in zip(result['scopes'], scopes, strict=True):
        assert scope.items() <= row.items()
        if row['family'] == 'staffing_pattern':
            assert row['eligible_positions'] > 0
            assert row['contributing_positions'] == 0
            assert row['common_naics2022_sector']['positions'] == row['eligible_positions']
        if row['family'] == 'commuting_flow':
            assert row['eligible_positions'] == row['contributing_positions'] == 2
        if row['family'] == 'migration_flow':
            if row['universe'].endswith(':strict'):
                assert row['reasons'] == ['annual_missing_strict_migration_quality']
            else:
                assert row['eligible_positions'] == row['contributing_positions'] == 2
        if row['family'] == 'worker_profile':
            assert row['disposition'] == 'inapplicable'
            assert row['reasons'] == ['incompatible_profile_ddi']
        assert 'estimate' not in row
    assert result['puma_roles']['residence']['positions'] == result['sample_counts'][0]['rows']
    assert result['soc2018']['positions'] == result['sample_counts'][0]['rows']


def test_allocated_frame_counts_each_workplace_position_once():
    import polars as pl

    from embedding_data.stage13_acs_vintage import _frame_summary

    groups = pl.DataFrame({'workplace_unit': ['work-a', 'work-b'],
                           'occupation_code_lookup_id': ['occ', 'occ'],
                           'positions': [7, 11]})
    reach = {'allocated_county': {'work-a': ['c1', 'c2'], 'work-b': ['c2']},
             'allocated_msa': {'work-a': ['m1']}, 'detail': {}}
    result = _frame_summary(groups, ['occupation'], {}, 'allocated_county', 'sensitivity', reach)
    assert result['contributing_positions'] == 18
    assert result['typed_endpoint_groups'] == 2
    msa = _frame_summary(groups, ['occupation'], {}, 'allocated_msa', 'sensitivity', reach)
    assert (msa['contributing_positions'], msa['typed_endpoint_groups']) == (7, 1)


def test_profile_native_soc_support_obeys_axis_feature_and_private_gates():
    import polars as pl

    from embedding_data.stage13_acs_vintage import _profile_members

    flags = ('QEMPSTAT', 'QOCC', 'QCLASSWK', 'QSEX')
    rules = dict(fields={'SEX': dict(categories={'1': 'A', '2': 'B'}, sentinels={},
                                     applicability_field='SEX', flags=['QSEX'])},
                 flags={k: {'statuses': {'0': 'nonallocation', '4': 'allocated'}} for k in flags})
    rows = pl.DataFrame({'EMPSTATD': [10] * 5, 'CLASSWKRD': [22, 22, 22, 22, 13],
                         'OCCSOC': ['111021'] * 5, 'occupation_unit': ['occupation'] * 5,
                         'occupation_mapping_status': ['mapped'] * 4 + ['documented_special'],
                         'SEX': [1, 2, 9, 2, 1], 'QSEX': [0, 4, 0, 0, 0], 'QOCC': [0] * 5,
                         'QEMPSTAT': [0] * 5, 'QCLASSWK': [0, 0, 0, 4, 0]}).lazy()
    def count(policy):
        members = _profile_members(rows, rules, 'occupation', 'private_wage_salary', policy, 'SEX')
        return members.select(pl.len()).collect().item()

    assert count('strict') == 1
    assert count('sensitivity') == 3


def test_scope_frame_requires_joint_supported_endpoints():
    import polars as pl

    from embedding_data.stage13_acs_vintage import _frame_summary

    groups = pl.DataFrame({'industry_code_lookup_id': ['a', 'a', 'b', 'c'],
                           'occupation_code_lookup_id': ['s', 'ambiguous', 's', 's'],
                           'positions': [5, 7, 11, 13]})
    codes = {'a': dict(status='exact_reversible', scalar_node_id='n1', sector_node_id='31-33'),
             'b': dict(status='common_sector', scalar_node_id=None, sector_node_id='31-33'),
             'c': dict(status='cross_sector', scalar_node_id=None, sector_node_id=None)}
    def project(policy, common=False):
        return _frame_summary(groups, ['industry', 'occupation'], codes, 'canonical', policy,
                              {'detail': {'s': 'soc-node'}}, common_sector=common)
    assert project('sensitivity')['contributing_positions'] == 5
    assert project('strict')['contributing_positions'] == 0
    assert project('strict')['reasons'][0] == 'strict_canonical_excludes_vintage_crosswalk'
    common = project('strict', True)
    assert (common['contributing_positions'], common['typed_endpoint_groups']) == (16, 1)


@pytest.mark.parametrize(('axis', 'field', 'values', 'endpoints'), [
    ('occupation', 'SEX', [1, 2, 2], 2),
    ('industry', 'SEX', [1, 2, 2], 2),
    ('occupation', 'AGE', [20, 21, 50], 2),
    ('occupation', 'UHRSWORK', [20, 35, 40], 1),
])
def test_profile_scope_counts_released_endpoints(monkeypatch, axis, field, values, endpoints):
    import polars as pl

    from embedding_data import stage13_acs_vintage as vintage

    # This fixture supplies the already checked synthetic DDI feature domain.
    rules = dict(fields={field: dict(categories={str(v): str(v) for v in values},
                                     sentinels={}, applicability_field=field, flags=[])}, flags={})
    monkeypatch.setattr(vintage, '_profile_rules', lambda *_: rules)
    code = 'OCCSOC' if axis == 'occupation' else 'INDNAICS'
    rows = pl.LazyFrame({'EMPSTATD': [10] * 3, field: values, code: ['coded'] * 3,
                         axis + '_unit': ['unit'] * 3, axis + '_code_lookup_id': ['k'] * 3,
                         axis + '_mapping_status': ['mapped'] * 3})
    fields = set(rows.collect_schema()) | set(vintage.WEIGHT_NAMES)
    codes = {'k': dict(status='common_sector', scalar_node_id=None, sector_node_id='31-33')}
    scope = dict(family='worker_profile', universe='civilian_employed:sensitivity',
                 frame='native', view=None, product_id=None, unit_a_type=f'acs_{axis}_category',
                 unit_b_type='acs_' + field.lower(), measure='quantile_50' if field == 'UHRSWORK'
                 else 'share')
    result = vintage._assess(scope, (fields, rows, None, {}, codes, {}), {})
    if axis == 'industry':
        assert result['contributing_positions'] == 0
        result = result['common_naics2022_sector']
        assert result['typed_units'] == 1
    assert result['contributing_positions'] == len(values)
    assert result['typed_endpoint_groups'] == endpoints
