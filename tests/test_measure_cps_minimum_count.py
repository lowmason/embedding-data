'''Exercise the standalone CPS support reader with synthetic frozen-format bundles.'''

import hashlib
import importlib.util
import json
import subprocess
import sys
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


def mutated(tiny, mutation):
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
    return root, run_id, pin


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
    with pytest.raises(script.Refused, match=f'^{reason}$'):
        script.load_counts(*mutated(tiny, mutation))


def test_frozen_reader_contract(script):
    assert list(script.SUPPORT_SCHEMA.items()) == list(SUPPORT_SCHEMA.items())
    assert script.LINK_MONTHS == LINK_MONTHS
    assert script.ASEC_PERIODS == ASEC_PERIODS
    assert script.POLICIES == POLICIES
    assert script.CONTRACTS == CONTRACTS


STRICT = [f'{product}:{dimension}:strict' for product in ('monthly_ee', 'monthly_ue')
          for dimension in ('industry', 'occupation')]


def strict_cells(common, exception):
    rows = []
    for group in STRICT:
        triples = exception if group == 'monthly_ue:industry:strict' else common
        for count, cells, recurring in triples:
            rows.extend((*group.split(':'), f'a{count}-{i}', 'b', count, int(i < recurring))
                        for i in range(cells))
    return pl.DataFrame(rows, orient='row', schema={
        'product': pl.String, 'dimension': pl.String, 'policy': pl.String,
        'unit_a': pl.String, 'unit_b': pl.String, 'base': pl.UInt64, 'followup': pl.UInt64,
    })


def test_common_bands_select_trailing_passes(script):
    middle = [(2, 1, 1), (3, 50, 44), (4, 50, 45)]
    cells = strict_cells([(1, 50, 45), *middle, (12, 50, 45)],
                         [(1, 49, 44), *middle, (12, 1, 1)])
    result = script.select_cutoff(cells)
    assert [(b['low'], b['high']) for b in result['initial_bands']] == [
        *((n, n) for n in range(1, 10)), (10, None)]
    key = 'monthly_ue:industry:strict'
    assert result['initial_bands'][4]['groups'][key] == {
        'base_cells': 0, 'recurring_cells': 0, 'rate': None}
    bands = result['merged_bands']
    assert [(b['low'], b['high'], b['qualifies']) for b in bands] == [
        (1, 2, True), (3, 3, False), (4, None, True)]
    assert bands[0]['groups'][key] == {'base_cells': 50, 'recurring_cells': 45, 'rate': 0.90}
    assert bands[2]['groups'][key] == {'base_cells': 51, 'recurring_cells': 46, 'rate': 46 / 51}
    assert result['cutoff'] == 4


@pytest.mark.parametrize(('common', 'exception', 'expected'), [
    ([(1, 50, 45)], [(1, 50, 45)], (1, None)),
    ([(1, 50, 45)], [(1, 49, 49)], (None, 'insufficient_base_cells')),
    ([(1, 50, 50), (10, 50, 45)], [(1, 50, 50), (10, 50, 44)], (None, 'top_band_below_level')),
])
def test_cutoff_and_stopping_reasons(script, common, exception, expected):
    result = script.select_cutoff(strict_cells(common, exception))
    assert (result['cutoff'], result['reason']) == expected
    if expected[1] == 'insufficient_base_cells':
        assert len(result['initial_bands']) == 10
        assert result['merged_bands'] == []


@pytest.fixture
def cutoff_bundle(tmp_path):
    rows = []
    distributions = {}
    for product, policies in POLICIES.items():
        for dimension in ('industry', 'occupation'):
            for policy in policies:
                group = ':'.join((product, dimension, policy))
                periods = ASEC_PERIODS if product == 'asec_retro' else LINK_MONTHS
                cells = []
                if group in STRICT:
                    for i in range(50):
                        cells.append((f'a{i}', 'b', 0, 1))
                        cells.extend((f'c{i}', 'd', j, n)
                                     for j, n in enumerate((1, 1, 1, 1, 1, 1, 1, 3)))
                        if i < (44 if group == GROUP else 45):
                            cells.append((f'a{i}', 'b', 10 + i % 8, 1))
                        if i < 45:
                            cells.append((f'c{i}', 'd', 10 + i % 8, 1))
                    histogram = {1: 5, 2: 45, 10: 5, 11: 45}
                    if group == GROUP:
                        cells.extend([('b', 'a49', 10, 2), ('e', 'f', 8, 1), ('e', 'f', 9, 1),
                                      ('synthetic_unit_for_leak_check', 'h', 0, 0)])
                        histogram = {0: 1, 1: 6, 2: 46, 10: 5, 11: 45}
                else:
                    cells.append(('e', 'f', 0, 0))
                    histogram = {0: 1}
                rows.extend(dict(product=product, dimension=dimension, policy=policy, kind='cell',
                                 unit_a=a, unit_b=b, period=periods[j], n_unweighted=n)
                            for a, b, j, n in cells)
                distributions[group] = {
                    'cells': sum(histogram.values()), 'min': min(histogram), 'max': max(histogram),
                    **{f'p{p}': (2 if p <= 50 else 11) if group in STRICT else 0
                       for p in (10, 25, 50, 75, 90)},
                    'at_least': {str(t): sum(v for n, v in histogram.items() if n >= t)
                                 for t in (1, 2, 5, 10, 20, 30, 50, 100)},
                }
    return publish(tmp_path, rows, distributions)


def command(script, bundle, capsys):
    root, run_id, pin = bundle
    status = script.main(['--data-dir', str(root), '--run', run_id, '--outputs-sha256', pin])
    return status, capsys.readouterr().out


def test_cli_cutoff_uses_pooled_counts(script, cutoff_bundle, capsys):
    data_dir, run_id, pin = cutoff_bundle

    def snapshot():
        return {p.relative_to(data_dir): record(p) for p in data_dir.rglob('*') if p.is_file()}

    before = snapshot()
    status, line = command(script, cutoff_bundle, capsys)
    result = json.loads(line)
    assert (status, result['status'], result['cutoff'], result['reason']) == (0, 'cutoff', 2, None)
    assert result['initial_bands'][0]['groups'][GROUP] == {
        'base_cells': 50, 'recurring_cells': 44, 'rate': 0.88}
    assert result['coverage'][GROUP] == {
        'scope': 'headline', 'total_cells': 103, 'kept_cells': 96, 'cell_fraction': 96 / 103,
        'total_count': 643, 'kept_count': 637, 'count_fraction': 637 / 643, 'matched_windows': {
            'below_base': {'cells': 46, 'fraction': 46 / 96},
            'below_both': {'cells': 45, 'fraction': 45 / 96},
            'present_both': {'cells': 89, 'fraction': 89 / 96}}}
    assert len(result['coverage']) == 10
    assert sum(c['scope'] == 'descriptive' for c in result['coverage'].values()) == 6
    assert result['coverage']['asec_retro:occupation:sensitivity'] == {
        'scope': 'descriptive', 'total_cells': 1, 'kept_cells': 0, 'cell_fraction': 0.0,
        'total_count': 0, 'kept_count': 0, 'count_fraction': None, 'matched_windows': None}
    assert result['rule'] == {
        'level': 0.90, 'top_band': 10, 'min_band_cells': 50,
        'base_periods': [f'2025-{m:02d}>2025-{m + 1:02d}' for m in range(1, 9)],
        'followup_periods': [f'2026-{m:02d}>2026-{m + 1:02d}' for m in range(1, 9)]}
    directory = data_dir / 'derived/cps/job-flows' / run_id
    assert result['inputs'] == {'run_id': run_id, 'outputs_sha256': pin, 'file_sha256': {
        name: record(directory / name)['sha256'] for name in (REPORT, SUPPORT)}}
    assert 'synthetic_unit_for_leak_check' not in line
    rerun = subprocess.run([sys.executable, str(SCRIPT), '--data-dir', str(data_dir),
                            '--run', run_id, '--outputs-sha256', pin], capture_output=True,
                           text=True, check=False)
    assert (rerun.returncode, rerun.stdout, rerun.stderr) == (status, line, '')
    assert snapshot() == before


@pytest.mark.parametrize(('mutation', 'reason'), [
    (None, 'insufficient_base_cells'), (SUPPORT, 'authenticity'), ('parse_order', 'authenticity'),
    ('duplicate', 'support_cells'), ('threshold', 'distribution_mismatch')])
def test_cli_distinguishes_no_cutoff_and_refusal(script, tiny, mutation, reason, capsys):
    status, line = command(script, mutated(tiny, mutation) if mutation else tiny, capsys)
    result = json.loads(line)
    if reason == 'insufficient_base_cells':
        assert (status, result['status'], result['reason']) == (1, 'no_cutoff', reason)
        assert result['cutoff'] is result['coverage'] is None
        assert len(result['distributions']) == len(result['initial_bands']) == 10
    else:
        assert status == 2
        assert result == {'status': 'refused', 'reason': reason}
