'''Build immutable national worker profile aggregates and verify their complete offline replay.'''

import json
import os
import platform
import shutil
import sys
from contextlib import contextmanager
from importlib.metadata import distributions
from itertools import zip_longest
from pathlib import Path
from tempfile import TemporaryDirectory

import polars as pl

from embedding_data import (
    acs_worker_profiles,
    asec_state_migration,
    cps_staffing_comparison,
    cps_worker_profiles,
    manifest,
    paths,
    target_io,
    worker_profile_replicates,
    worker_profile_rules,
)
from embedding_data import (
    worker_profile_contract as contract,
)
from embedding_data.acs_mapping_io import publish_directory, safe_path
from embedding_data.acs_wage_bundle import ordered_compare
from embedding_data.acs_wage_inputs import read_json
from embedding_data.cps_flow_inputs import PIN, RUN_ID
from embedding_data.worker_profile_inputs import InputError, select_inputs

ROOTS = {'acs': 'derived/acs/worker-profiles', 'cps': 'derived/cps/cross-sections'}
# Import closure of the offline module entry point, including helpers bound by upstreams.
MODULES = """
__init__ acs_area_mapping acs_area_references acs_code_mapping acs_code_references
acs_geography_factors acs_mapping_bundle acs_mapping_companions acs_mapping_contract
acs_mapping_inputs acs_mapping_io acs_mapping_references acs_target_contract acs_target_estimation
acs_target_inputs acs_target_membership acs_target_projection acs_target_tables acs_target_rules
acs_target_units acs_target_weights
acs_wage_bundle acs_wage_checks acs_wage_inputs acs_wage_rules acs_worker_profiles
asec_state_migration classification_tables code_build code_references cps_flow_estimation
cps_flow_guards cps_flow_inputs cps_flow_linkage cps_flow_lists cps_flow_references cps_flow_units
cps_flow_weights cps_staffing_comparison cps_worker_profiles filing_rules geography_build
geography_hud geography_parsers geography_references geography_tables ipums_acceptance
ipums_census_access ipums_conversion ipums_ddi ipums_delivery ipums_industry ipums_parity
ipums_references ipums_totals ipums_verification_run ipums_weights ita_catalog ita_naics_mapping
ita_references ita_summary manifest naics_relationships osha_benchmark_download osha_encoding
paths target_contract target_inputs target_io worker_profile_bundle worker_profile_contract
worker_profile_estimation worker_profile_inputs worker_profile_references worker_profile_replicates
worker_profile_rules worker_profile_sources worker_profiles
""".split()
# Documentary identity of the design approved with Plan 33. Retirement can move and
# annotate that document; the executable modules and package resources below remain live inputs.
APPROVED_DESIGN_COMMIT = '42ee6b526eb473d73333c15b16407184fae2a373'
APPROVED_DESIGN_SHA256 = '778fa45e68879a17550f38f42fa97b42b278501b95e321aa486c72c5fc8e882e'
SOFTWARE_FILES = ('pyproject.toml', 'uv.lock',
                  *(f'src/embedding_data/{module}.py' for module in MODULES))


class BundleError(ValueError):
    '''A public refusal reason without paths, record values or identifiers.'''


@contextmanager
def _fixed_errors():
    try:
        yield
    except BundleError:
        raise
    except InputError as exc:
        raise BundleError(exc.reason) from None
    except Exception:
        raise BundleError('bundle_invalid') from None


def run_directory(data_dir, bundle, run_id):
    if bundle not in ROOTS or not isinstance(run_id, str) or not RUN_ID.fullmatch(run_id):
        raise BundleError('unsafe_selection')
    directory = Path(data_dir) / ROOTS[bundle] / run_id
    safe_path(directory)
    return directory


def software():
    return {'files': {f: target_io.file_record(paths.PROJECT_ROOT / f) for f in SOFTWARE_FILES},
            'approved_design': dict(commit=APPROVED_DESIGN_COMMIT, sha256=APPROVED_DESIGN_SHA256),
            'python': sys.version, 'implementation': platform.python_implementation(),
            'dependencies': dict(sorted((d.metadata['Name'], d.version) for d in distributions())),
            'uv_lock_sha256': manifest.sha256_file(paths.PROJECT_ROOT / 'uv.lock')}


def _inputs(run_id, selected, frozen):
    return dict(contract=contract.VERSION, run_id=run_id, bundle=selected.bundle,
                rules=worker_profile_rules.VERSION, software=frozen, **selected.provenance)


def _derive(selected, dest, work):
    design = {}
    if selected.bundle == 'acs':
        fragments = [acs_worker_profiles.write_acs_profiles(selected, work / 'profiles')]
    else:
        monthly = cps_worker_profiles.write_monthly(selected, work / 'monthly')
        migration = asec_state_migration.write_migration(selected, work / 'migration')
        comparison = cps_staffing_comparison.write_staffing_comparison(selected, monthly,
                                                                      work / 'comparison')
        fragments = [monthly, migration, comparison]
        design = {'monthly_design': read_json(monthly['monthly_design']),
                  'staffing_design': read_json(comparison['staffing_design'])}
    write_aggregate_tables(selected.bundle, fragments, dest, work, design)


def write_aggregate_tables(bundle, fragments, dest, work, design):
    from embedding_data.worker_profile_estimation import observe

    observe('phase', name='final_sort')
    contract.write_tables(bundle, fragments, dest, work)
    observe('phase', name='report')
    report = contract.summarize(bundle, dest, design)
    target_io.write_json(dest / 'report.json', report)


def _recheck(selected, frozen):
    selected.verify()
    if frozen != software():
        raise BundleError('software_changed')


def _names(bundle):
    return ['inputs.json', 'report.json', *(n + '.parquet' for n in contract.tables(bundle))]


def _inventory(directory, bundle, names):
    if bundle != 'acs':
        return target_io.inventory(directory, names)
    name = 'replicates.parquet'
    file = target_io.relative_file(directory, name)
    inventory = target_io.inventory(directory, [n for n in names if n != name])
    with worker_profile_replicates.metadata_reader(file, len(contract.SCHEMAS['replicates'])) as r:
        schema = pl.Schema(r.schema_arrow)
        inventory[name] = dict(sha256=manifest.sha256_file(file), size=file.stat().st_size,
                               rows=r.metadata.num_rows, columns=list(schema),
                               schema={k: str(t) for k, t in schema.items()})
    return inventory


def _identity(directory):
    stat = directory.lstat()
    return stat.st_dev, stat.st_ino


def build(data_dir: Path, bundle: str, run_id: str, selection: dict, *,
          prepare_only=False) -> dict:
    with _fixed_errors():
        final = run_directory(data_dir, bundle, run_id)
        _, staging = target_io.stage(final.parent, run_id, Path(data_dir))
        owned = _identity(staging)
        try:
            frozen = software()
            selected = select_inputs(data_dir, bundle, selection)
            with TemporaryDirectory(dir=staging) as work:
                _derive(selected, staging, Path(work))
            target_io.write_json(staging / 'inputs.json', _inputs(run_id, selected, frozen))
            names = _names(bundle)
            if set(p.name for p in staging.iterdir()) != set(names):
                raise BundleError('member_set')
            target_io.write_json(staging / 'outputs.json', _inventory(staging, bundle, names))
            pin = manifest.sha256_file(staging / 'outputs.json')
            _recheck(selected, frozen)
            if _identity(staging) != owned:
                raise BundleError('staging_changed')
            if prepare_only:
                # The supervisor owns the exclusive rename after reaping the monitored child.
                result = dict(run_id=run_id, staging_identity=owned, outputs_sha256=pin)
                owned = None
                return result
            publish_directory(staging, final)
            owned = None
            return dict(run_id=run_id, directory=str(final), outputs_sha256=pin)
        finally:
            if owned is not None and staging.exists() and _identity(staging) == owned:
                safe_path(staging)
                shutil.rmtree(staging)


def check_pin(directory, pin):
    if not isinstance(pin, str) or not PIN.fullmatch(pin):
        raise BundleError('output_pin')
    file = target_io.relative_file(directory, 'outputs.json')
    if not file.is_file() or manifest.sha256_file(file) != pin:
        raise BundleError('output_pin')
    return file


def _same_json(left, right):
    # Python equality aliases true to 1 and integral floats to counts. Compare
    # canonical tokens so object order is immaterial and literal types survive.
    encode = json.JSONEncoder(sort_keys=True, allow_nan=False).iterencode
    return all(a == b for a, b in zip_longest(encode(left), encode(right)))


def _authenticate(directory, bundle, pin):
    file = check_pin(directory, pin)
    names = _names(bundle)
    if set(os.listdir(directory)) != {*names, 'outputs.json'}:
        raise BundleError('member_set')
    if any(not target_io.relative_file(directory, name).is_file() for name in names):
        raise BundleError('member_set')
    if not _same_json(read_json(file), _inventory(directory, bundle, names)):
        raise BundleError('output_inventory')


def verify(data_dir: Path, bundle: str, run_id: str, selection: dict, *, outputs_sha256: str
           ) -> dict:
    with _fixed_errors():
        directory = run_directory(data_dir, bundle, run_id)
        _authenticate(directory, bundle, outputs_sha256)
        frozen = software()
        selected = select_inputs(data_dir, bundle, selection)
        if not _same_json(read_json(directory / 'inputs.json'), _inputs(run_id, selected, frozen)):
            raise BundleError('recorded_inputs')
        with TemporaryDirectory() as tmp:
            # macOS may spell the system temp directory through /var. The source reader
            # requires the physical path even for an exclusively created private directory.
            scratch = Path(tmp).resolve(strict=True)
            replay = scratch / 'replay'
            replay.mkdir()
            _derive(selected, replay, scratch)
            for table in contract.tables(bundle):
                filename = table + '.parquet'
                if bundle == 'acs' and table == 'replicates':
                    from embedding_data.worker_profile_estimation import observe
                    if not worker_profile_replicates.equal(directory / filename, replay / filename,
                                                          contract.SCHEMAS[table], observe):
                        raise BundleError('table_replay')
                    continue
                check = ordered_compare(pl.scan_parquet(directory / filename),
                                        pl.scan_parquet(replay / filename),
                                        chunk_size=contract.BATCH)
                if not check['schema_equal'] or not check['values_equal']:
                    raise BundleError('table_replay')
            if not _same_json(read_json(directory / 'report.json'),
                              read_json(replay / 'report.json')):
                raise BundleError('report_replay')
        _recheck(selected, frozen)
        _authenticate(directory, bundle, outputs_sha256)
        return dict(status='verified', run_id=run_id, outputs_sha256=outputs_sha256)
