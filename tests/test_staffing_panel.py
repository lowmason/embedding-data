import math
import random

import pytest
import staffing_fixtures
from staffing_fixtures import StaffingFixture, typed, unit_row

from embedding_data.acs_target_contract import REPLICATES, STAT_KEY_COLUMNS
from embedding_data.staffing_evidence import PRODUCT_ID, StaffingRefused
from embedding_data.staffing_panel import read_replicates, read_staffing_panel

def test_screen_preserves_published_denominator(tmp_path):
    fixture = StaffingFixture()
    fixture.cell()
    fixture.cell(occupation='22', count=0)
    fixture.cell(occupation='23', se=0.0)
    fixture.cell(occupation='24', se=None)
    fixture.cell(industry='12', se=math.nextafter(0.15, math.inf))
    fixture.cell(occupation='25', value=0.0)
    fixture.targets.append(fixture.targets[0] | {'measure': 'annual_average_total'})
    with fixture.open(tmp_path) as evidence:
        panel = read_staffing_panel(evidence)
    assert panel.published_industries == frozenset(
        typed(unit_row('industry', c)) for c in ['11', '12']
    )
    kept = typed(unit_row('occupation', '21'))
    assert [(r.occupation, r.value, r.denominator_mass) for r in panel.retained] == [
        (kept, 0.5, 200.0)
    ]
    (row,) = panel.retained
    assert (row.se, row.n_unweighted, row.denominator_n_unweighted) == (0.15, 1, 10)
    assert row.flags == ('size_gate_pending',)
    assert panel.units[kept].source_token == '21'
    assert typed(unit_row('occupation', '26')) not in panel.units
    assert panel.screen_exclusions == dict(
        nonpositive_share=1, insufficient_count=1, undefined_se=1, zero_se=1, relative_se=1
    )


@pytest.mark.parametrize(
    'change',
    [
        dict(component_year=2023),
        dict(measure='annual_average_total'),
        dict(view='canonical'),
        dict(n_unweighted=2),
        dict(pool_divisor=1),
        dict(product_id='other'),
        dict(flags=[]),
        dict(se_status='undefined_replicates'),
        dict(denominator_mass=0),
        dict(point_status='undefined'),
    ],
)
def test_pooled_point_requires_the_exact_statistic_key(tmp_path, change):
    fixture = StaffingFixture()
    fixture.cell()
    fixture.support[0].update(change)
    with fixture.open(tmp_path) as evidence, pytest.raises(StaffingRefused) as refusal:
        read_staffing_panel(evidence)
    assert refusal.value.reason == 'point_support'


@pytest.mark.parametrize(
    'which', ['point', 'support', 'undefined_duplicate', 'orphan', 'industry_denominator']
)
def test_one_to_one_point_support_and_shared_denominator(tmp_path, which):
    fixture = StaffingFixture()
    fixture.cell()
    fixture.cell(occupation='22')
    if which == 'point':
        fixture.targets.append(fixture.targets[0])
    elif which == 'orphan':
        fixture.targets.pop()
    elif which == 'industry_denominator':
        fixture.support[1]['denominator_n_unweighted'] += 1
    else:
        extra = fixture.support[0].copy()
        if which == 'undefined_duplicate':
            extra['point_status'] = 'no_positive_cell_mass'
        fixture.support.append(extra)
    with fixture.open(tmp_path) as evidence, pytest.raises(StaffingRefused) as refusal:
        read_staffing_panel(evidence)
    assert refusal.value.reason == 'point_support'


@pytest.mark.parametrize(
    'mutate',
    [
        lambda r: r.update(run_id='wrong'),
        lambda r: r.update(schema_version='wrong'),
        lambda r: r['products'][0]['product'].update(years=[2024]),
        lambda r: r['products'][0].update(target_rows=2),
        lambda r: r['products'].append(r['products'][0]),
    ],
)
def test_report_conflicts_refused(tmp_path, mutate):
    fixture = StaffingFixture()
    fixture.cell()
    with fixture.open(tmp_path, mutate) as evidence, pytest.raises(StaffingRefused) as refusal:
        read_staffing_panel(evidence)
    assert refusal.value.reason == 'product_scope'


@pytest.mark.parametrize('change', ['missing', 'duplicate', 'scheme', 'role', 'natural_key'])
def test_registry_requires_typed_endpoints(tmp_path, change):
    fixture = StaffingFixture()
    fixture.cell()
    key = typed(unit_row('occupation', '21'))
    unit = fixture.units[key]
    if change == 'missing':
        del fixture.units[key]
    elif change == 'duplicate':
        fixture.units['duplicate'] = unit
    else:
        unit.update(
            {
                'scheme': dict(code_source_scheme='naics2022'),
                'role': dict(code_system='naics'),
                'natural_key': dict(code_source_token='other'),
            }[change]
        )
    with fixture.open(tmp_path) as evidence, pytest.raises(StaffingRefused) as refusal:
        read_staffing_panel(evidence)
    assert refusal.value.reason == 'unit_registry'


def replicate_fixture():
    fixture = StaffingFixture()
    key = fixture.cell()
    fixture.replicates = [
        dict(
            **key,
            product_id=PRODUCT_ID,
            pool_divisor=2,
            replicate=n,
            status='defined',
            estimate=(n - 2.0) / 10,
        )
        for n in REPLICATES
    ]
    sample = fixture.replicates[0]
    fixture.replicates.extend(
        [sample | dict(view='canonical'), sample | dict(measure='annual_average_total')]
    )
    return fixture, tuple(key[c] for c in STAT_KEY_COLUMNS)


def test_replicates_join_by_exact_key_and_number(tmp_path):
    fixture, key = replicate_fixture()
    random.Random(42).shuffle(fixture.replicates)
    with fixture.open(tmp_path) as evidence:
        assert read_replicates(evidence, frozenset([key])) == {
            key: tuple((n - 2.0) / 10 for n in REPLICATES)
        }


@pytest.mark.parametrize(
    'change',
    [
        'missing',
        'duplicate',
        dict(status='undefined'),
        dict(reason='undefined'),
        dict(estimate=None),
        dict(estimate=math.inf),
        dict(replicate=81),
        dict(product_id='near'),
        dict(pool_divisor=1),
    ],
)
def test_required_replicate_cannot_be_repaired(tmp_path, change):
    fixture, key = replicate_fixture()
    if change == 'missing':
        fixture.replicates.pop(0)
    elif change == 'duplicate':
        fixture.replicates.append(fixture.replicates[0])
    else:
        fixture.replicates[0].update(change)
    with fixture.open(tmp_path) as evidence, pytest.raises(StaffingRefused) as refusal:
        read_replicates(evidence, frozenset([key]))
    assert refusal.value.reason == 'replicate_integrity'


@pytest.mark.parametrize('endpoint', ['unit_a', 'unit_b'])
@pytest.mark.parametrize('invalid', [None, ''])
def test_mixed_missing_and_valid_endpoint_ids(tmp_path, endpoint, invalid):
    fixture = StaffingFixture()
    fixture.cell()
    fixture.cell(occupation='22')
    fixture.targets[1][endpoint] = invalid
    fixture.support[1][endpoint] = invalid
    with fixture.open(tmp_path) as evidence, pytest.raises(StaffingRefused) as refusal:
        read_staffing_panel(evidence)
    assert refusal.value.reason == 'unit_registry'


@pytest.mark.parametrize(('schema_name', 'column', 'reason'), [
    ('TARGET_SCHEMA', 'unit_b', 'product_scope'),
    ('SUPPORT_SCHEMA', 'unit_b', 'point_support'),
    ('REPLICATE_SCHEMA', 'unit_b', 'replicate_integrity'),
    ('UNIT_SCHEMA', 'code_source_token', 'unit_registry'),
])
def test_missing_required_column_refuses_authenticated_table(
    tmp_path, monkeypatch, schema_name, column, reason
):
    schema = getattr(staffing_fixtures, schema_name).copy()
    del schema[column]
    monkeypatch.setattr(staffing_fixtures, schema_name, schema)
    fixture, key = replicate_fixture()
    with fixture.open(tmp_path) as evidence, pytest.raises(StaffingRefused) as refusal:
        if schema_name == 'REPLICATE_SCHEMA':
            read_replicates(evidence, frozenset([key]))
        else:
            read_staffing_panel(evidence)
    assert refusal.value.reason == reason
