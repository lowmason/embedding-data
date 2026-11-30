'''Exercise the standalone CPS support reader with synthetic frozen-format bundles.'''

import hashlib
import importlib.util
import json
from pathlib import Path

import polars as pl
import pytest

from embedding_data.cps_flow_bundle import ASEC_PERIODS, CONTRACTS, LINK_MONTHS, POLICIES
from embedding_data.cps_flow_estimation import SUPPORT_SCHEMA

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'measure_cps_minimum_count.py'
REPORT = 'report.json'
SUPPORT = 'cps_flow_support.parquet'
GROUP = 'monthly_ee:industry:strict'
FOUR = {
    'cells': 4, 'min': 0, 'max': 25, 'p10': 0, 'p25': 0, 'p50': 2, 'p75': 5, 'p90': 25,
    'at_least': {'1': 3, '2': 3, '5': 2, '10': 1, '20': 1, '30': 0, '50': 0, '100': 0},
}
ONE = {
    'cells': 1, 'min': 1, 'max': 1, 'p10': 1, 'p25': 1, 'p50': 1, 'p75': 1, 'p90': 1,
    'at_least': {'1': 1, '2': 0, '5': 0, '10': 0, '20': 0, '30': 0, '50': 0, '100': 0},
}


@pytest.fixture
def script():
    spec = importlib.util.spec_from_file_location('measure_cps_minimum_count', SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def record(path):
    data = path.read_bytes()
    return {'size': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def repin(bundle, inventory):
    path = bundle / 'outputs.json'
    path.write_text(json.dumps(inventory))
    return record(path)['sha256']


def publish(data_dir: Path, rows: list[dict], distributions: dict[str, dict]):
    run_id = 'synthetic'
    bundle = data_dir / 'derived/cps/job-flows' / run_id
    bundle.mkdir(parents=True)
    pl.DataFrame(rows, schema=SUPPORT_SCHEMA).write_parquet(bundle / SUPPORT)
    (bundle / REPORT).write_text(json.dumps({
        'schema_version': CONTRACTS['bundle'], 'contracts': CONTRACTS, 'run_id': run_id,
        'n_unweighted_distribution': distributions,
    }))
    inventory = {name: record(bundle / name) for name in (REPORT, SUPPORT)}
    inventory['cps_linked_pairs.parquet'] = {'size': 0, 'sha256': '0' * 64}
    return data_dir, run_id, repin(bundle, inventory)


@pytest.fixture
def tiny(tmp_path):
    rows = []
    distributions = {}
    for product, policies in POLICIES.items():
        for dimension in ('industry', 'occupation'):
            for policy in policies:
                base = dict(product=product, dimension=dimension, policy=policy, kind='cell')
                group = ':'.join((product, dimension, policy))
                distributions[group] = FOUR if group == GROUP else ONE
                periods = ASEC_PERIODS if product == 'asec_retro' else LINK_MONTHS
                cells = [('a', 'b', 0, 1)]
                if group == GROUP:
                    cells += [('a', 'b', 7, 2), ('a', 'b', 8, 7), ('a', 'b', 9, 11),
                              ('a', 'b', 17, 4), ('b', 'a', 0, 2), ('a', 'a', 7, 0),
                              ('c', 'd', 10, 5)]
                    rows.extend([dict(base, kind='denominator', unit_a='a', unit_b=None,
                                      period=periods[0], n_unweighted=999),
                                 dict(base, kind='undefined_share', period='all',
                                      n_unweighted=999)])
                rows.extend(dict(base, unit_a=a, unit_b=b, period=periods[i], n_unweighted=n)
                            for a, b, i, n in cells)
    return publish(tmp_path, rows, distributions)


def test_reconciles_pooled_cells(script, tiny):
    checked = script.load_counts(*tiny)
    group = checked.pooled.filter(
        (pl.col('product') == 'monthly_ee') & (pl.col('dimension') == 'industry')
        & (pl.col('policy') == 'strict')
    )
    assert set(group.select('unit_a', 'unit_b', 'pooled').iter_rows()) == {
        ('a', 'b', 25), ('b', 'a', 2), ('a', 'a', 0), ('c', 'd', 5),
    }
    assert checked.support.height == 17
    assert len(checked.distributions) == 10
    assert checked.distributions[GROUP] == FOUR
    assert checked.run_id == tiny[1] and checked.outputs_sha256 == tiny[2]
    bundle = tiny[0] / 'derived/cps/job-flows' / tiny[1]
    assert checked.file_sha256 == {name: record(bundle / name)['sha256']
                                   for name in (REPORT, SUPPORT)}


@pytest.mark.parametrize(('mutation', 'reason'), [
    ('pin', 'authenticity'), ('missing_record', 'authenticity'),
    (REPORT, 'authenticity'), (SUPPORT, 'authenticity'), ('parse_order', 'authenticity'),
    ('run_id', 'report_contract'), ('schema_version', 'report_contract'),
    ('contract', 'report_contract'), ('mass', 'support_schema'),
    ('duplicate', 'support_cells'), ('null', 'support_cells'), ('period', 'support_cells'),
    ('threshold', 'distribution_mismatch'), ('float', 'distribution_mismatch'),
    ('group', 'distribution_mismatch'),
])
def test_refuses_untrusted_or_unreconciled_bundle(script, tiny, mutation, reason):
    root, run_id, pin = tiny
    bundle = root / 'derived/cps/job-flows' / run_id
    inventory = json.loads((bundle / 'outputs.json').read_bytes())
    if mutation == 'pin':
        pin = '0' * 64
    elif mutation in (REPORT, SUPPORT):
        path = bundle / mutation
        path.write_bytes(b'x' + path.read_bytes()[1:])
    elif mutation == 'missing_record':
        del inventory[SUPPORT]
        pin = repin(bundle, inventory)
    elif mutation == 'parse_order':
        (bundle / REPORT).write_bytes(b'{')
        inventory[REPORT] = record(bundle / REPORT)
        inventory[SUPPORT]['size'] += 1
        pin = repin(bundle, inventory)
    elif mutation in ('mass', 'duplicate', 'null', 'period'):
        frame = pl.read_parquet(bundle / SUPPORT)
        if mutation == 'mass':
            frame = frame.cast({'mass': pl.Float32})
        elif mutation == 'duplicate':
            frame = frame.vstack(frame.filter(pl.col('n_unweighted') == 0))
        elif mutation == 'null':
            frame = frame.with_columns(pl.lit(None, dtype=pl.UInt64).alias('n_unweighted'))
        else:
            frame = frame.with_columns(pl.lit('2025-09>2025-11').alias('period'))
        frame.write_parquet(bundle / SUPPORT)
        inventory[SUPPORT] = record(bundle / SUPPORT)
        pin = repin(bundle, inventory)
    else:
        report = json.loads((bundle / REPORT).read_bytes())
        if mutation == 'contract':
            report['contracts']['references'] = 'different'
        elif mutation in ('run_id', 'schema_version'):
            report[mutation] = 'different'
        elif mutation == 'group':
            del report['n_unweighted_distribution'][GROUP]
        else:
            report['n_unweighted_distribution'][GROUP]['at_least']['10'] = (
                1.0 if mutation == 'float' else 0)
        (bundle / REPORT).write_text(json.dumps(report))
        inventory[REPORT] = record(bundle / REPORT)
        pin = repin(bundle, inventory)
    with pytest.raises(script.Refused, match=f'^{reason}$'):
        script.load_counts(root, run_id, pin)


def test_frozen_reader_contract(script):
    assert list(script.SUPPORT_SCHEMA.items()) == list(SUPPORT_SCHEMA.items())
    assert script.LINK_MONTHS == LINK_MONTHS
    assert script.ASEC_PERIODS == ASEC_PERIODS
    assert script.POLICIES == POLICIES
    assert script.CONTRACTS == CONTRACTS
