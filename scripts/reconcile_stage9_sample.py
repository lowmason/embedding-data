'''Stage 26 sampled reconciliation of the r5 ACS targets; independent of `embedding_data`.

This module holds the constants, the refusal rule, the identity checks and the CLI shell. It
loads the Stage 9 reconciliation scripts as siblings, and none of them imports a production
module.
'''

import hashlib
import importlib.util
import json
import platform
import resource
import shutil
import time
from collections.abc import Sequence
from importlib.metadata import distributions
from pathlib import Path
from typing import Annotated, NamedTuple

import polars as pl
import typer

def sibling(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


io = sibling('stage9_independent_io')
estimates = sibling('stage9_independent_estimates')
reconcile_stage9 = sibling('reconcile_stage9')

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED = 20261128
MIN_K = 5
MEMORY_LIMIT_BYTES = 16 * 2**30
WALL_LIMIT_SECONDS = 14_400
MISMATCH_CAP = 10_000
TABLES_COMPARED = (
    'target_support',
    'replicate_estimates',
    'targets',
    'allocation_residuals',
)
REASONS = (
    'control_dir',
    'pin',
    'membership',
    'run_identity',
    'mapping_identity',
    'request_identity',
    'software',
    'product_mapping',
    'products',
    'value_leak',
    'memory_limit',
    'wall_limit',
    'input',
)
app = typer.Typer(pretty_exceptions_show_locals=False)


class Refusal(Exception):
    '''A fixed-reason refusal; `path` is the file or directory the diagnostic names.'''

    def __init__(self, reason: str, path: Path):
        assert reason in REASONS, reason
        super().__init__(reason)
        self.reason = reason
        self.path = Path(path)


def diagnostic(error: Refusal, run_id: str) -> str:
    return (
        f'Stage 26 sampled reconciliation failed: {error.reason}; run {run_id}; '
        f'path {error.path}'
    )


def refuse(
    control_dir: Path,
    error: Refusal,
    run_id: str,
    *,
    wall_seconds: float,
    max_footprint_bytes: int,
) -> int:
    '''Print the fixed line and leave the one refused `result.json`; return exit code 2.

    A `control_dir` refusal writes nothing, because the directory is not ours.
    '''
    if error.reason != 'control_dir':
        result = {
            'status': 'refused',
            'reason': error.reason,
            'run_id': run_id,
            'wall_seconds': wall_seconds,
            'max_footprint_bytes': max_footprint_bytes,
        }
        with (control_dir / 'result.json').open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n')
    typer.echo(diagnostic(error, run_id), err=True)
    return 2


def software_check(recorded: dict[str, dict], checkout_root: Path) -> list[str]:
    '''Return the sorted recorded names whose file is missing or differs in SHA-256 or size.'''
    differing = []
    for name, expected in recorded.items():
        try:
            actual = io.record(io.relative(checkout_root, name))
        except (ValueError, OSError):
            differing.append(name)
            continue
        if actual['sha256'] != expected.get('sha256') or actual['size'] != expected.get('size'):
            differing.append(name)
    return sorted(differing)


def environment_report(software: dict) -> dict:
    '''Compare the Python build and the installed distributions with r5's record (information).'''
    installed = {d.metadata['Name']: d.version for d in distributions()}
    recorded = software.get('dependencies', {})
    return {
        'python_matches': software.get('python') == platform.python_version()
        and software.get('implementation') == platform.python_implementation(),
        'distributions_differing': sorted(
            name
            for name in set(recorded) | set(installed)
            if recorded.get(name) != installed.get(name)
        ),
    }


def identity_checks(
    data_dir: Path,
    run_id: str,
    outputs_sha256: str,
    *,
    mapping_run: str,
    mapping_outputs_sha256: str,
    request: dict[str, str],
    checkout_root: Path = ROOT,
) -> tuple[Path, dict, dict]:
    '''Run the spec's identity checks in order; raise `Refusal` on the first failure.'''
    try:
        directory = io.target_directory(data_dir, run_id)
    except ValueError:
        raise Refusal('run_identity', data_dir) from None
    try:
        inputs = io.stage8.authenticate_bundle(directory, outputs_sha256)
    except (ValueError, OSError):
        raise Refusal('pin', directory) from None
    if {f.name for f in directory.iterdir()} != io.MEMBERS:
        raise Refusal('membership', directory)
    if inputs.get('run_id') != run_id:
        raise Refusal('run_identity', directory)

    try:
        mapping_directory = io.relative(
            data_dir, 'derived/acs/mapping/' + io.identifier(mapping_run)
        )
    except ValueError:
        raise Refusal('mapping_identity', data_dir) from None
    if inputs.get('mapping') != {'run_id': mapping_run, 'outputs_sha256': mapping_outputs_sha256}:
        raise Refusal('mapping_identity', mapping_directory)
    if inputs.get('selected_upstreams', {}).get('request') != request:
        raise Refusal('request_identity', mapping_directory)
    try:
        io.selected_mapping(data_dir, mapping_run, mapping_outputs_sha256, request)
    except (ValueError, OSError):
        raise Refusal('mapping_identity', mapping_directory) from None

    software = inputs.get('software', {})
    recorded = software.get('files')
    if not isinstance(recorded, dict) or software_check(recorded, checkout_root):
        raise Refusal('software', checkout_root)
    record = {
        'pin': 'pass',
        'membership': 'pass',
        'run_identity': 'pass',
        'mapping_identity': 'pass',
        'request_identity': 'pass',
        'software_files_checked': len(recorded),
        'environment': environment_report(software),
    }
    return directory, inputs, record


def new_control_dir(control_dir: Path, data_dir: Path | None = None) -> Path:
    '''Create the control directory and its scratch directory exclusively.

    Refuse an existing path, a symlink at or above the control directory (below `data_dir`, when
    given) and an existing scratch directory. A refusal creates and changes nothing.
    '''
    control_dir = Path(control_dir)
    scratch = control_dir.with_name(control_dir.name + '.scratch')
    stop = Path(data_dir) if data_dir is not None else None
    for path in (control_dir, *control_dir.parents):
        if path == stop or (stop is None and path != control_dir):
            break
        if path.is_symlink():
            raise Refusal('control_dir', control_dir)
    if control_dir.exists() or scratch.exists() or scratch.is_symlink():
        raise Refusal('control_dir', control_dir)
    control_dir.mkdir(parents=True)
    try:
        scratch.mkdir()
    except OSError:
        control_dir.rmdir()
        raise Refusal('control_dir', control_dir) from None
    return control_dir


class Group(NamedTuple):
    '''A denominator group inside one product; the pair is the key, never `unit_a` alone.'''

    unit_a_type: str
    unit_a: str


class SampledGroup(NamedTuple):
    '''A drawn group and the sorted roles that drew it.'''

    group: Group
    roles: tuple[str, ...]


def group_rank(seed: int, product_id: str, group: Group) -> str:
    '''Return the hash rank; it does not depend on the Polars random generator.'''
    key = f'{seed}:{product_id}:{group.unit_a_type}:{group.unit_a}'
    return hashlib.sha256(key.encode()).hexdigest()


def group_summary(support: pl.LazyFrame, product_ids: Sequence[str]) -> pl.DataFrame:
    '''Return one row for each group: the pooled denominator and whether any SE is undefined.'''
    return (
        support.filter(pl.col('product_id').is_in(list(product_ids)))
        .select(
            'product_id',
            'unit_a_type',
            'unit_a',
            'component_year',
            'denominator_n_unweighted',
            'se_status',
        )
        .group_by('product_id', 'unit_a_type', 'unit_a')
        .agg(
            pl.col('denominator_n_unweighted')
            .filter(pl.col('component_year') == 0)
            .max()
            .alias('pooled_denominator_n'),
            (pl.col('se_status') != 'defined').any().alias('undefined'),
        )
        .sort('product_id', 'unit_a_type', 'unit_a')
        .collect()
    )


def draw_sample(
    summary: pl.DataFrame, *, seed: int, k: int
) -> dict[str, list[SampledGroup]]:
    '''Draw the `k` lowest-ranked groups of each product plus its edge groups.

    The edge groups are the largest and the smallest pooled denominator (ties go to the lowest
    rank) and the lowest-ranked undefined group. A group drawn twice merges its roles. A
    product with at most `k + 3` groups is drawn in full, each group with the roles it earns.
    Each product depends only on its own groups and the seed.
    '''
    if k < MIN_K:
        raise Refusal('input', Path(f'k={k}'))
    drawn = {}
    for product_id in sorted(summary['product_id'].unique().to_list()):
        rows = summary.filter(pl.col('product_id') == product_id).to_dicts()
        ranked = sorted(
            (
                group_rank(seed, product_id, Group(r['unit_a_type'], r['unit_a'])),
                Group(r['unit_a_type'], r['unit_a']),
                r['pooled_denominator_n'],
                r['undefined'],
            )
            for r in rows
        )
        roles = {group: set() for _, group, _, _ in ranked}
        for _, group, _, _ in ranked[:k]:
            roles[group].add('random')
        sized = [(n, rank, group) for rank, group, n, _ in ranked if n is not None]
        if sized:
            roles[min(sized, key=lambda t: (-t[0], t[1]))[2]].add('largest')
            roles[min(sized, key=lambda t: (t[0], t[1]))[2]].add('smallest')
        undefined = [group for _, group, _, flag in ranked if flag]
        if undefined:
            roles[undefined[0]].add('undefined')
        in_full = len(ranked) <= k + 3
        drawn[product_id] = [
            SampledGroup(group, tuple(sorted(roles[group])))
            for _, group, _, _ in ranked
            if in_full or roles[group]
        ]
    return drawn


def peak_footprint_bytes() -> int:
    '''Peak resident size of this process (bytes on macOS); the child's figure comes later.'''
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


@app.command()
def reconcile(
    run_id: Annotated[str, typer.Argument()],
    data_dir: Annotated[Path, typer.Option('--data-dir')],
    control_dir: Annotated[Path, typer.Option('--control-dir')],
    outputs_sha256: Annotated[str, typer.Option('--outputs-sha256')],
    mapping_run: Annotated[str, typer.Option('--mapping-run')],
    mapping_outputs_sha256: Annotated[str, typer.Option('--mapping-outputs-sha256')],
    request_file: Annotated[Path, typer.Option('--request')],
    seed: Annotated[int, typer.Option('--seed')] = DEFAULT_SEED,
    random_groups: Annotated[int, typer.Option('--random-groups', min=MIN_K)] = 30,
    products: Annotated[str | None, typer.Option('--products')] = None,
    memory_limit_gib: Annotated[float, typer.Option('--memory-limit-gib')] = 16,
    wall_limit_seconds: Annotated[
        float, typer.Option('--wall-limit-seconds')
    ] = WALL_LIMIT_SECONDS,
) -> None:
    '''Recompute a seeded sample of r5's target groups and compare it with r5.'''
    started = time.monotonic()
    scratch = control_dir.with_name(control_dir.name + '.scratch')
    try:
        new_control_dir(control_dir, data_dir)
    except Refusal as error:
        raise typer.Exit(
            refuse(control_dir, error, run_id, wall_seconds=0.0, max_footprint_bytes=0)
        )
    try:
        try:
            request = json.loads(request_file.read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise Refusal('input', request_file) from None
        if not isinstance(request, dict):
            raise Refusal('input', request_file)
        identity_checks(
            data_dir,
            run_id,
            outputs_sha256,
            mapping_run=mapping_run,
            mapping_outputs_sha256=mapping_outputs_sha256,
            request=request,
        )
        # Task 5 wires the sample, the calculation and the comparison here.
        raise Refusal('input', control_dir)
    except Refusal as error:
        code = refuse(
            control_dir,
            error,
            run_id,
            wall_seconds=time.monotonic() - started,
            max_footprint_bytes=peak_footprint_bytes(),
        )
        raise typer.Exit(code)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


if __name__ == '__main__':
    app()
