'''Exercise the synthetic Stage 15 chain through the offline CLI.'''

import json

import polars as pl
from bea_fixtures import V12_RUNS, V12_SNAPSHOT, run_bea_v12

from embedding_data import bea_io_layout

def test_v12_chain_is_offline_verified_and_replay_equal(tmp_path, monkeypatch, cli_runner):
    result = run_bea_v12(tmp_path, monkeypatch, cli_runner)

    assert result['comparison']['equal'] is True
    assert result['comparison']['trust_established'] is False
    for name, run_id in zip(('first', 'second'), V12_RUNS, strict=True):
        verification = result[name + '_verification']
        assert verification['outputs_sha256'] == result[name + '_pin']
        assert verification['snapshot'] == V12_SNAPSHOT.isoformat()
        assert verification['run_id'] == run_id
        assert verification['rows']['bea_io_use_targets'] == 9


def test_v12_fixture_holds_every_required_case(tmp_path, monkeypatch, cli_runner):
    result = run_bea_v12(tmp_path, monkeypatch, cli_runner)
    codes = pl.read_parquet(result['first'] / 'bea_io_codes.parquet')
    targets = pl.read_parquet(result['first'] / 'bea_io_use_targets.parquet')
    totals = pl.read_parquet(result['first'] / 'bea_io_totals.parquet')
    report = json.loads((result['first'] / 'report.json').read_text())['use']

    code_flags = set(codes['flags'].explode().drop_nulls())
    target_flags = set(targets['flags'].explode())
    assert {'no_naics_member', 'naics_expanded', 'naics_shared', 'naics_partial_member',
            'crosswalk_one_to_many'} <= code_flags
    assert {'diagonal', 'negative_value', 'share_denominator_not_positive',
            'unit_a_no_naics_member'} <= target_flags
    assert report['cell_counts'] == {
        'nonzero': 3, 'zero': 1203, 'blank': 1202, 'printed_zero': 1,
        'negative': 1, 'diagonal': 1,
    }
    assert report['total_gaps']['largest_absolute_gap'] == '1.5'
    assert report['total_gaps']['outside_nonzero_bound'] == [
        {'line': 'commodity', 'code': 'S00101', 'cells': 1, 'numeric_cells': 2,
         'component_sum': '-1.5', 'total': '0', 'gap': '1.5'},
    ]
    assert totals.filter(
        (pl.col('row_code') == 'S00101') & pl.col('column_code').is_in(['T004', 'T007'])
    ).select('column_code', 'value').rows() == [('T004', 7.0), ('T007', 11.0)]

    layout = bea_io_layout.load_layout().use
    assert set(layout.row_roles) <= set(totals['row_code'])
    assert set(layout.column_roles) <= set(totals['column_code'])

    members = dict(codes.select('bea_code', 'naics_2017_published').iter_rows())
    single, = members['111112']
    assert len(single) == 6
    short, = [token for token in members['111111'] if len(token) == 5]
    assert members['111111'] == sorted([short, single + '*'])
    assert members['S00101'] == []

    actual = {
        (commodity.rsplit(':', 1)[-1], industry.rsplit(':', 1)[-1], measure): value
        for commodity, industry, measure, value
        in targets.select('unit_a', 'unit_b', 'measure', 'value').iter_rows()
    }
    assert actual == {
        ('111111', '111111', 'use_value_usd_millions'): 4.0,
        ('111111', '111111', 'input_share'): 1.0,
        ('111111', '111111', 'customer_share'): 4 / 6,
        ('111111', '111112', 'use_value_usd_millions'): 2.0,
        ('111111', '111112', 'input_share'): 4.0,
        ('111111', '111112', 'customer_share'): 2 / 6,
        ('S00101', '111112', 'use_value_usd_millions'): -1.5,
        ('S00101', '111112', 'input_share'): -3.0,
        ('S00101', '111112', 'customer_share'): None,
    }
