'''Authenticate Stage 13 controls, publish aggregate evidence and verify detached releases.'''

import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import time
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from embedding_data import acs_target_contract, acs_target_rules, target_io
from embedding_data import stage13_acs_panels as panels
from embedding_data import stage13_acs_source as sources
from embedding_data import stage13_acs_vintage as vintage
from embedding_data import stage13_inputs as pins
from embedding_data import stage13_selection as selection
from embedding_data import stage13_v9 as v9
from embedding_data.acs_mapping_contract import SourceInput
from embedding_data.acs_mapping_io import publish_directory, safe_path
from embedding_data.stage13_citations import USES, compile_citations
from embedding_data.worker_profile_bundle import _same_json
from embedding_data.worker_profile_estimation import QUARTILES

ROOT = 'derived/stage13/core-verification'
CONTROLS = {
    'selection.parquet',
    'r32_applicability.json',
    'v9_calibration.json',
    'v9_decisions.json',
    'v12.json',
}
MEMBERS = CONTROLS | {
    'inputs.json',
    'report.json',
    'citations.json',
    'vintage_disposition.json',
    'five_year_comparison.parquet',
    'five_year_replicates.parquet',
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def checked_bytes(path, pin):
    safe_path(path)
    raw = pins._RegularFile(path).read_bytes()
    require(digest(raw) == pin, 'detached pin mismatch')
    return raw


def record(raw):
    return {'size': len(raw), 'sha256': digest(raw)}


def bind(identities, *paths):
    for path in paths:
        identity = pins._file_identity(path.lstat())
        require(
            identities.setdefault(path, identity) == identity,
            f'{path.name}: selected file changed',
        )


def open_runs(data_dir, raw, *, annual_tables=True, identities=None):
    if identities is None:
        identities = {}
    with TemporaryDirectory() as tmp:
        selector = Path(tmp) / 'selection.json'
        selector.write_bytes(raw)
        local = {selector: pins._file_identity(selector.lstat())}
        request = pins.load_selection(selector)
        sources._unchanged(local)
    earlier = frozenset(
        {
            'target_units.parquet',
            'target_support.parquet',
            *(f'{n}.parquet' for n in acs_target_contract.TARGET_TABLES),
        }
    )
    runs = {}
    for key, pair in request['runs'].items():
        directory = target_io.relative_file(data_dir, f'{pins.ROOTS[key]}/{pair["id"]}')
        names = set(earlier) if annual_tables and key == 'acs_r5' else set()
        if key in pins.BUNDLES:
            names.update(n + '.parquet' for n in pins.profiles.tables(pins.BUNDLES[key]))
            names.add('report.json')
        bind(
            identities,
            directory,
            *(directory / n for n in ('outputs.json', 'inputs.json', *names)),
        )
        runs[key] = pins.open_run(data_dir, key, pair, members=frozenset(names))
    sources._unchanged(identities)
    pins.validate_lineage(runs)
    return runs


def selected_runs(data_dir, path, *, annual_tables=True, identities=None):
    if identities is None:
        identities = {}
    bind(identities, path)
    safe_path(path)
    raw = pins._RegularFile(path).read_bytes()
    return raw, open_runs(data_dir, raw, annual_tables=annual_tables, identities=identities)


@contextmanager
def new_directory(final):
    safe_path(final)
    require(not os.path.lexists(final), 'control directory occupied')
    staging = final.with_name(final.name + '.part')
    safe_path(staging)
    staging.mkdir()
    owned = directory_identity(staging)
    try:
        yield staging
        require(still_owned(staging, owned), 'staging replaced')
        publish_directory(staging, final)
    finally:
        if still_owned(staging, owned):
            shutil.rmtree(staging)


def directory_identity(path):
    stat = path.lstat()
    return stat.st_dev, stat.st_ino


def still_owned(path, identity):
    return not path.is_symlink() and path.is_dir() and directory_identity(path) == identity


def calibrate(data_dir, selection_file, controls):
    inputs = {}
    raw, runs = selected_runs(data_dir, selection_file, annual_tables=False, identities=inputs)
    receipt = v9.measure_v9(runs['acs_profiles'], runs['cps_sections'])
    with new_directory(controls) as staging:
        path = staging / 'v9_calibration.json'
        created = {}
        pin = write_document(path, receipt, created)
        result = {path.name: record(checked_bytes(path, pin))}
        recheck(runs)
        checked_bytes(selection_file, digest(raw))
        sources._unchanged(inputs)
        require({p.name for p in staging.iterdir()} == result.keys(), 'control publication roster')
        sources._unchanged(created)
    return result


def recheck(runs):
    for run in runs.values():
        run.recheck()


def frozen_selection(data_dir, runs, calibration, decisions, identities=None):
    if identities is None:
        identities = {}
    source = pins._object(calibration)
    adopted = pins._object(decisions)
    require(adopted.get('calibration_sha256') == digest(calibration), 'decision calibration pin')
    require(
        isinstance(adopted.get('approval_reference'), str)
        and adopted['approval_reference'].strip(),
        'owner approval reference',
    )
    selection.validate_calibration_decisions(adopted, source)
    for survey, key in [('acs', 'acs_profiles'), ('cps', 'cps_sections')]:
        run = runs[key]
        require(
            source['publications'][survey] == {'run_id': run.run_id, 'sha256': run.pin},
            'wrong calibration publication',
        )
    ipums, mapping = runs['ipums'], runs['mapping']
    delivered = ipums.inputs['deliveries'][sources.PROFILE]
    geography = mapping.inputs['selected_upstreams']['provenance']['geography']['run_id']
    geographic = target_io.relative_file(data_dir, f'derived/geography/{geography}')
    mapped = mapping.members['inputs.json'].parent
    bind(
        identities,
        geographic,
        geographic / 'outputs.json',
        geographic / 'county_reference.parquet',
        data_dir / 'raw/manifest.jsonl',
        ipums.members['inputs.json'].parent / sources.COUNTS,
        *(mapped / (name + '.parquet') for name in sources.REGISTRIES),
        *(
            target_io.relative_file(data_dir / 'raw', c['path'])
            for c in delivered['raw_citations']
            if not c['path'].endswith('.gz')
        ),
    )
    metadata = sources.five_year_metadata(ipums, mapping, data_dir)
    ledger, applicability = selection.select_comparators(
        (runs['acs_r5'], runs['acs_profiles']), adopted, metadata
    )
    sources._unchanged(identities)
    return ledger, applicability, metadata


def select(
    data_dir,
    selection_file,
    controls,
    *,
    calibration,
    calibration_sha256,
    decisions,
    decisions_sha256,
):
    inputs = {}
    bind(inputs, calibration, decisions)
    measured = checked_bytes(calibration, calibration_sha256)
    adopted = checked_bytes(decisions, decisions_sha256)
    raw, runs = selected_runs(data_dir, selection_file, identities=inputs)
    ledger, applicability, _ = frozen_selection(data_dir, runs, measured, adopted, inputs)
    with new_directory(controls) as staging:
        created = {}
        path = staging / 'selection.parquet'
        with path.open('xb') as stream:
            ledger.write_parquet(stream)
            stream.flush()
            created[path] = pins._file_identity(os.fstat(stream.fileno()))
        write_document(staging / 'r32_applicability.json', applicability, created)
        result = {p.name: record(pins._RegularFile(p).read_bytes()) for p in created}
        checked_bytes(calibration, calibration_sha256)
        checked_bytes(decisions, decisions_sha256)
        checked_bytes(selection_file, digest(raw))
        recheck(runs)
        sources._unchanged(inputs)
        require({p.name for p in staging.iterdir()} == result.keys(), 'control publication roster')
        sources._unchanged(created)
    return result


def control_members(directory, manifest):
    members = pins._object(manifest)
    require(list(members) == sorted(CONTROLS), 'wrong control inventory names or order')
    data = {}
    for name, expected in members.items():
        require(
            isinstance(expected, dict)
            and expected.keys() == {'size', 'sha256'}
            and type(expected['size']) is int,
            'control record schema',
        )
        raw = checked_bytes(directory / name, expected['sha256'])
        require(len(raw) == expected['size'], 'control member size')
        data[name] = raw
    return data


def checkout():
    root = Path(__file__).resolve().parents[2]

    def git(*args):
        return subprocess.check_output(['git', *args], cwd=root, text=True).strip()

    require(not git('status', '--porcelain'), 'V12 requires clean creator checkout')
    return {'commit': git('rev-parse', 'HEAD'), 'tree': git('rev-parse', 'HEAD^{tree}')}


def citations(data_dir, runs):
    profiles = {p for roles in USES.values() for values in roles.values() for p in values}
    deliveries = {
        p: pins.open_delivery(data_dir, runs['ipums'], p, data_members=False)
        for p in sorted(profiles)
    }
    return compile_citations(runs, deliveries)


FIXTURES = [
    'tests/test_target_contract_v12.py::test_ita_raw_to_target_contract_offline',
    'tests/test_ita_establishment_v12.py::test_ita_establishment_raw_to_target_offline',
    'tests/test_acs_target_v12.py::test_raw_to_all_four_acs_families_is_offline_and_replayable',
    'tests/test_cps_flow_v12.py::test_raw_to_job_flows_is_offline_and_replayable',
    'tests/test_worker_profile_bundles.py::test_offline_stage12_chain',
]
V12_COMMAND = [
    'uv',
    'run',
    '--offline',
    '--locked',
    '--no-env-file',
    'pytest',
    '-q',
    '-p',
    'no:cacheprovider',
    *FIXTURES,
]
FAMILIES = {
    'text_code_pairs',
    'co_ownership',
    'area_mix',
    'staffing_pattern',
    'commuting_flow',
    'migration_flow',
    'job_change_flow',
    'worker_profile',
}


def validate_controls(data_dir, runs, data, creator, identities=None):
    receipt = pins._object(data['v12.json'])
    attempts = receipt.get('external_attempts')
    require(
        isinstance(attempts, dict)
        and set(attempts) == {'network', 'environment_file', 'live_client'}
        and all(type(n) is int and n == 0 for n in attempts.values()),
        'invalid V12 fixture receipt',
    )

    require(
        receipt.get('schema') == 'stage13-v12-v1'
        and receipt.get('checkout') == creator
        and receipt.get('command') == V12_COMMAND
        and receipt.get('passes') == len(FIXTURES)
        and type(receipt.get('passes')) is int
        and type(receipt.get('elapsed_seconds')) in (int, float)
        and receipt.get('credential_stripped') is True
        and receipt.get('elapsed_seconds', -1) > 0
        and isinstance(receipt.get('environment'), dict)
        and receipt['environment']
        and set(receipt.get('family_counts', {})) == FAMILIES
        and all(type(n) is int and n > 0 for n in receipt['family_counts'].values()),
        'invalid V12 fixture receipt',
    )
    ledger, applicability, metadata = frozen_selection(
        data_dir, runs, data['v9_calibration.json'], data['v9_decisions.json'], identities
    )
    frozen = pl.read_parquet(io.BytesIO(data['selection.parquet']))
    require(frozen.schema == ledger.schema and frozen.equals(ledger), 'wrong exact selection')
    require(
        _same_json(pins._object(data['r32_applicability.json']), applicability),
        'wrong applicability',
    )
    return ledger, applicability, metadata


def comparator_identities(data_dir, runs, metadata, *, observations):
    '''Retain authenticated dependency identities through the final release rename.'''
    ipums, mapping = runs['ipums'], runs['mapping']
    paths = set(metadata['registry_paths'].values())
    paths.add(ipums.members['inputs.json'].parent / sources.COUNTS)
    mapped = mapping.members['inputs.json'].parent
    paths.add(mapped / vintage.COMPANION)
    if observations:
        paths.update(
            mapped / n
            for n in (sources.COMPANION, 'puma_msa_factors.parquet', 'puma_msa_coverage.parquet')
        )
        delivery = ipums.inputs['deliveries'][sources.PROFILE]
        paths.add(target_io.relative_file(data_dir, delivery['parquet']))
        paths.update(
            target_io.relative_file(data_dir / 'raw', c['path']) for c in delivery['raw_citations']
        )
    identities = {}
    sources._remember(identities, *paths)
    vintage._node_paths(data_dir, mapping.inputs['selected_upstreams'], identities)
    sources._county_reference(data_dir, mapping.inputs['selected_upstreams'], identities)
    return identities


def panel_files(data_dir, runs, ledger, metadata, scratch):
    if ledger.is_empty():
        return panels.estimate_panels(pl.LazyFrame(), ledger.lazy(), metadata, scratch)
    with sources.open_five_year(data_dir, runs['ipums'], runs['mapping'], scratch) as source:
        delivery = pins.open_delivery(data_dir, runs['ipums'], sources.PROFILE, data_members=False)
        original = SourceInput(
            delivery.profile,
            delivery.delivery_id,
            target_io.relative_file(
                data_dir, runs['ipums'].inputs['deliveries'][sources.PROFILE]['parquet']
            ),
            delivery.parquet_record,
            delivery.raw_citations,
            delivery.definition,
            delivery.ddi,
        )
        enriched = {
            **metadata,
            'flag_rules': acs_target_rules.read_rules(original),
            'node_paths': vintage.authenticated_node_paths(data_dir, runs['mapping']),
        }
        files = panels.estimate_panels(source, ledger.lazy(), enriched, scratch)
    return files


def undefined_reason(family, measure):
    if family == 'worker_profile' and measure in QUARTILES:
        return 'nonpositive_total'
    if measure == 'annual_average_total':
        return 'inapplicable_total_weight_interpretation'
    return 'zero_denominator'


def validate_side_reason(side, reason):
    expected = reason if side['estimate'] is None else None
    require(side['reason'] == expected, 'panel estimate reason')


def validate_tables(directory, ledger):
    comparisons = pl.scan_parquet(directory / 'five_year_comparison.parquet')
    draws = pl.scan_parquet(directory / 'five_year_replicates.parquet')
    require(
        list(comparisons.collect_schema().items()) == list(panels.COMPARISON.items())
        and list(draws.collect_schema().items()) == list(panels.REPLICATES.items()),
        'unexpected aggregate schema',
    )
    draw_rows = iter(v9.ordered_rows(draws))
    for selected, row in zip(
        ledger.iter_rows(named=True), v9.ordered_rows(comparisons), strict=True
    ):
        require(
            all(row[k] == v for k, v in selected.items()) and row['sample_id'] == 'us2024c',
            'comparison selection key or evidence',
        )
        reason = undefined_reason(row['family'], row['measure'])
        series = {s: [row[s]['estimate']] for s in ('full', 'recent')}
        for side in series:
            validate_side_reason(row[side], reason)
        for i in panels.IDS:
            draw = next(draw_rows, None)
            require(
                draw
                and draw['replicate'] == i
                and draw['sample_id'] == 'us2024c'
                and all(draw[k] == row[k] for k in panels.KEY),
                'replicate key or ID',
            )
            for s in series:
                validate_side_reason(draw[s], reason)
                series[s].append(draw[s]['estimate'])
            a, b = series['full'][-1], series['recent'][-1]
            difference = None if a is None or b is None else a - b
            require(
                draw['paired_difference'] == difference
                and draw['paired_reason'] == paired_reason(draw),
                'replicate difference',
            )
        for side, values in series.items():
            detail = row[side]
            missing = [i for i in panels.IDS if values[i] is None]
            se = None if values[0] is None else panels.replicate_se(values[0], tuple(values[1:]))
            se_reason = (
                'undefined_point'
                if values[0] is None
                else 'undefined_replicate'
                if missing
                else None
            )
            require(
                detail['se'] == se
                and detail['undefined_replicates'] == missing
                and detail['se_status'] == ('undefined' if se is None else 'defined')
                and detail['se_reason'] == se_reason
                and detail['point_status'] == ('undefined' if values[0] is None else 'defined'),
                'panel uncertainty or status',
            )
        diff, se, missing = panels._paired(series['full'], series['recent'])
        for side, requested in (('full', list(panels.YEARS)), ('recent', [2023, 2024])):
            detail = row[side]
            components = detail['components']
            component_years = [c['component_year'] for c in components]
            require(
                detail['requested_years'] == requested
                and component_years == sorted(set(component_years))
                and set(component_years) <= set(requested)
                and detail['component_years']
                == [c['component_year'] for c in components if c['denominator_n_unweighted']]
                and detail['cell_component_years']
                == [c['component_year'] for c in components if c['n_unweighted']]
                and all(
                    detail[n] == sum(c[n] for c in components)
                    for n in ('n_unweighted', 'denominator_n_unweighted')
                ),
                'panel component support',
            )
        require(
            row['no_additional_component_support']
            == (
                row['universe'].endswith(':strict')
                and row['full']['component_years'] == row['recent']['component_years']
            ),
            'additional component support',
        )
        reason = paired_reason(row) or ('undefined_replicate' if missing else None)
        require(
            row['paired_difference'] == diff[0]
            and row['paired_se'] == se
            and row['undefined_paired_replicates'] == missing
            and row['paired_reason'] == reason,
            'paired uncertainty or status',
        )
    require(next(draw_rows, None) is None, 'excess replicate rows')


def paired_reason(row):
    return (
        ','.join(s + ':' + row[s]['reason'] for s in ('full', 'recent') if row[s]['reason'])
        or None
    )


def publication_roster(directory):
    require(
        {p.name for p in directory.iterdir()} == MEMBERS | {'outputs.json'}, 'wrong output roster'
    )


def authenticate_members(directory, inventory):
    publication_roster(directory)
    require(list(inventory) == sorted(MEMBERS), 'wrong output roster or order')
    identities = {
        directory / name: pins._bytes(directory / name, item) for name, item in inventory.items()
    }
    for name, item in inventory.items():
        path = directory / name
        if path.suffix == '.parquet':
            pins._check_table(path, item, identities[path])
        else:
            require(item.keys() == {'sha256', 'size'}, 'JSON member inventory schema')
    return identities


def coverage(directory):
    comparisons = pl.scan_parquet(directory / 'five_year_comparison.parquet')
    return (
        comparisons.group_by('family', 'universe')
        .agg(
            pl.len().alias('selected'),
            pl.col('paired_difference').is_not_null().sum().alias('defined_differences'),
            pl.col('paired_se').is_not_null().sum().alias('defined_paired_se'),
        )
        .sort('family', 'universe')
        .collect(engine='streaming')
        .to_dicts()
    )


def write_member(path, raw, identities):
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        identities[path] = pins._file_identity(os.fstat(stream.fileno()))
    pins._still_selected(path, identities[path])


def write_document(path, value, identities):
    raw = (
        json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    ).encode()
    write_member(path, raw, identities)
    return digest(raw)


def build(
    data_dir: Path, run_id: str, selection_file: Path, controls: Path, *, controls_sha256: str
) -> dict:
    start = time.monotonic()
    inputs = {}
    bind(inputs, controls / 'controls.json')
    manifest = checked_bytes(controls / 'controls.json', controls_sha256)
    bind(inputs, *(controls / n for n in CONTROLS))
    data = control_members(controls, manifest)
    selector, runs = selected_runs(data_dir, selection_file, identities=inputs)
    creator = checkout()
    ledger, applicability, metadata = validate_controls(data_dir, runs, data, creator, inputs)
    final, stage = target_io.stage(data_dir / ROOT, run_id, data_dir)
    owned = directory_identity(stage)
    try:
        identities = comparator_identities(
            data_dir, runs, metadata, observations=not ledger.is_empty()
        )
        staged = {}
        for name, raw in data.items():
            path = stage / name
            write_member(path, raw, staged)
            require(pins._bytes(path, record(raw)) == staged[path], 'staged control changed')
        with TemporaryDirectory(dir=stage) as tmp:
            for path in panel_files(data_dir, runs, ledger, metadata, Path(tmp)).values():
                output = path.rename(stage / path.name)
                sources._remember(staged, output)
        validate_tables(stage, ledger)
        disposition = vintage.vintage_dispositions(
            data_dir, runs['ipums'], runs['mapping'], applicability
        )
        write_document(stage / 'vintage_disposition.json', disposition, staged)
        attribution = citations(data_dir, runs)
        write_document(stage / 'citations.json', attribution, staged)
        write_document(
            stage / 'inputs.json',
            {
                'schema': 'stage13-inputs-v1',
                'run_id': run_id,
                'checkout': creator,
                'execution': {
                    'python': platform.python_version(),
                    'package': version('embedding-data'),
                    'polars': pl.__version__,
                },
                'selector': selector.decode(),
                'selector_sha256': digest(selector),
                'controls': manifest.decode(),
                'controls_sha256': controls_sha256,
            },
            staged,
        )
        write_document(
            stage / 'report.json',
            {
                'schema': 'stage13-report-v1',
                'run_id': run_id,
                'coverage': coverage(stage),
                'selected_rows': ledger.height,
                'replicates': ledger.height * 80,
                'elapsed_seconds': time.monotonic() - start,
            },
            staged,
        )
        inventory = target_io.inventory(stage, sorted(MEMBERS))
        output_pin = write_document(stage / 'outputs.json', inventory, staged)
        checked_bytes(controls / 'controls.json', controls_sha256)
        control_members(controls, manifest)
        checked_bytes(selection_file, digest(selector))
        recheck(runs)
        require(citations(data_dir, runs) == attribution and checkout() == creator, 'source drift')
        authenticated = authenticate_members(stage, inventory)
        checked_bytes(stage / 'outputs.json', output_pin)
        sources._unchanged(identities)
        sources._unchanged(inputs)
        sources._unchanged(authenticated)
        sources._unchanged(staged)
        require(still_owned(stage, owned), 'staging replaced')
        publish_directory(stage, final)
    finally:
        if still_owned(stage, owned):
            shutil.rmtree(stage)
    return {'run_id': run_id, 'path': str(final), 'outputs_sha256': output_pin}


def verify(data_dir: Path, run_id: str, *, outputs_sha256: str) -> dict:
    require(pins.RUN_ID.fullmatch(run_id), 'unsafe run ID')
    directory = data_dir / ROOT / run_id
    raw = checked_bytes(directory / 'outputs.json', outputs_sha256)
    inventory = pins._object(raw)
    identities = authenticate_members(directory, inventory)
    inputs = pins._json_member(directory / 'inputs.json', inventory['inputs.json'])
    require(inputs['run_id'] == run_id and inputs['schema'] == 'stage13-inputs-v1', 'run identity')
    require(
        inputs.keys()
        == {
            'schema',
            'run_id',
            'checkout',
            'execution',
            'selector',
            'selector_sha256',
            'controls',
            'controls_sha256',
        },
        'unexpected input fields',
    )
    creator = inputs['checkout']
    require(
        isinstance(creator, dict)
        and creator.keys() == {'commit', 'tree'}
        and all(isinstance(v, str) and re.fullmatch(r'[a-f0-9]{40}', v) for v in creator.values()),
        'creator identity',
    )
    require(
        isinstance(inputs['execution'], dict)
        and inputs['execution'].keys() == {'python', 'package', 'polars'}
        and all(isinstance(v, str) and v.strip() for v in inputs['execution'].values()),
        'execution identity',
    )
    selector, manifest = inputs['selector'].encode(), inputs['controls'].encode()
    require(
        digest(selector) == inputs['selector_sha256']
        and digest(manifest) == inputs['controls_sha256'],
        'embedded selector or controls pin',
    )
    upstream = {}
    runs = open_runs(data_dir, selector, identities=upstream)
    data = control_members(directory, manifest)
    ledger, applicability, _ = validate_controls(
        data_dir, runs, data, inputs['checkout'], upstream
    )
    validate_tables(directory, ledger)
    require(
        _same_json(
            citations(data_dir, runs),
            pins._json_member(directory / 'citations.json', inventory['citations.json']),
        ),
        'citation lineage',
    )
    disposition = vintage.vintage_dispositions(
        data_dir, runs['ipums'], runs['mapping'], applicability
    )
    require(
        _same_json(
            disposition,
            pins._json_member(
                directory / 'vintage_disposition.json', inventory['vintage_disposition.json']
            ),
        ),
        'vintage disposition',
    )
    report = pins._json_member(directory / 'report.json', inventory['report.json'])
    require(
        report['schema'] == 'stage13-report-v1'
        and report['run_id'] == run_id
        and _same_json(report['coverage'], coverage(directory))
        and type(report['selected_rows']) is int
        and type(report['replicates']) is int
        and report['selected_rows'] == ledger.height
        and report['replicates'] == ledger.height * 80
        and report['elapsed_seconds'] >= 0,
        'bundle report',
    )
    recheck(runs)
    publication_roster(directory)
    sources._unchanged(upstream)
    sources._unchanged(identities)
    checked_bytes(directory / 'outputs.json', outputs_sha256)
    return {'status': 'verified', 'run_id': run_id, 'outputs_sha256': outputs_sha256}
