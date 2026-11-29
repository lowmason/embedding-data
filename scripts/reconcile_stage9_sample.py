'''Stage 26 sampled reconciliation of the r5 ACS targets; independent of `embedding_data`.

This module holds the constants, the refusal rule, the identity checks, the sample draw, the
subset calculation, the group census, the comparison with r5, the result files, the parent's
`run` and the CLI. `reconcile` runs the parent, which supervises this file's hidden `_child`
command through `scripts/reconcile_stage9_sample_supervisor.py`. It loads the Stage 9
reconciliation scripts and the supervisor as siblings, and none of them imports a production
module.
'''

import copy
import hashlib
import importlib.util
import json
import math
import platform
import re
import resource
import shutil
import sys
import time
from collections import defaultdict
from collections.abc import Callable, Sequence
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
supervisor = sibling('reconcile_stage9_sample_supervisor')
# `run` calls the module global, so a test can replace it.
Outcome, supervise = supervisor.Outcome, supervisor.supervise

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SEED = 20261128
MIN_K = 5
MEMORY_LIMIT_BYTES = 16 * 2**30
WALL_LIMIT_SECONDS = 14_400
MISMATCH_CAP = 10_000
# The most origins in one read of r5's `allocation_residuals`. `compare_residuals` reads and
# compares the residual rows one chunk of sorted origins at a time, so the child holds one
# chunk's rows, not the product's. Full run r1 (2026-11-29) stopped at the memory limit while
# it held every sampled group's r5 rows and the residuals of all their origins at once.
RESIDUAL_ORIGIN_CHUNK = 50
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
    'footprint_probe',
    'wall_limit',
    'interrupted',
    'input',
)
# The child's only outputs, in scratch. The body is written last.
CHILD_BODY = 'child-body.json'
CHILD_VALUES = 'child-values.json'
CHILD_REFUSAL = 'child-refusal.json'
# The child's phase markers, also in scratch: one line at the start of each phase, which the
# parent reads while the child runs.
CHILD_PHASES = supervisor.PHASE_FILE
# A product step's phase name starts with this many hex digits of the product ID.
SHORT_ID = 8
# The reasons that a child may report. The parent owns every other check.
CHILD_REASONS = frozenset({'products', 'product_mapping', 'input'})
# The allocated-to-observed match of `reconcile_stage9.calculate`, where it is a local tuple.
COMPARISON_FIELDS = (
    'family',
    'dimension',
    'base_universe',
    'evidence_policy',
    'years',
    'sample_set',
    'pool_divisor',
)
AGGREGATE_COLUMNS = (*estimates.PAIR, 'YEAR', *estimates.WEIGHTS, '_flags')
ALLOCATED_VIEWS = ('allocated_county', 'allocated_msa')
# The observed `unit_a` type of the products that the allocated products allocate.
ORIGIN_TYPE = 'work_migration_puma'
PRODUCT_COUNT = 50
# The scratch subdirectory of the core frame's Parquet parts, and the rows in each part. A part
# is one slice of the core frame, collected, written and freed before the next, so the child's
# footprint follows the part size, not the row count. On synthetic data shaped like the core
# join (2026-11-29), the peak stayed near 2.0 GiB at 100,000 rows a part and 3.3 GiB at 250,000
# for 1M and 2M rows, while one sink of the frame grew from 4.7 to 8.5 GiB.
CORE_PARTS = 'core-parts'
CORE_PART_ROWS = 100_000
# The keys of `reconcile_stage9.reconcile`. Targets drop `se_method`, so a change of it is a
# `value` mismatch.
COMPARISON_KEYS = {
    'target_support': tuple(reconcile_stage9.KEYS['target_support']),
    'replicate_estimates': tuple(reconcile_stage9.KEYS['replicate_estimates']),
    'targets': tuple(n for n in reconcile_stage9.TARGET_KEYS if n != 'se_method'),
    'allocation_residuals': tuple(reconcile_stage9.KEYS['allocation_residuals']),
}
# The only numbers that `result.json` may hold outside `NUMERIC_SECTIONS` and the leaves of
# `phases_profile`.
NUMERIC_FIELDS = frozenset({
    'seed',
    'k',
    'mismatch_count',
    'census_size_independent',
    'census_size_r5',
    'wall_seconds',
    'max_footprint_bytes',
    'software_files_checked',
    'component_year',
    'replicate',
})
NUMERIC_SECTIONS = frozenset({'rows_compared', 'phases', 'finalize_seconds'})
# The fields of each phase in `phases_profile`, the only numbers allowed under it.
PROFILE_FIELDS = frozenset({'seconds', 'max_footprint_bytes'})
DECIMAL_TEXT = re.compile(r'-?[0-9]+(\.[0-9]+)?')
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
    phases_profile: dict | None = None,
) -> int:
    '''Print the fixed line and leave the one refused `result.json`; return exit code 2.

    A `control_dir` refusal writes nothing, because the directory is not ours. The result has
    the five keys of the refusal rule, plus `phases_profile` when the parent saw the child in at
    least one phase and the profile holds no value.
    '''
    if error.reason != 'control_dir':
        result = {
            'status': 'refused',
            'reason': error.reason,
            'run_id': run_id,
            'wall_seconds': wall_seconds,
            'max_footprint_bytes': max_footprint_bytes,
        }
        if phases_profile and not value_leaks({'phases_profile': phases_profile}):
            result['phases_profile'] = phases_profile
        with (control_dir / 'result.json').open('x', encoding='utf-8') as stream:
            stream.write(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + '\n')
    typer.echo(diagnostic(error, run_id), err=True)
    return 2


def no_mark(name: str) -> None:
    '''The phase marker of a call outside the child: it marks nothing.'''


def phase_marker(scratch: Path) -> Callable[[str], None]:
    '''Return `mark(name)`, which appends the phase `name` and the time to the marker file.

    Each line is written and closed at once, so the parent can read it while the child runs.
    The child marks phases, never rows, so this costs nothing measurable.
    '''
    file = Path(scratch) / CHILD_PHASES

    def mark(name: str) -> None:
        with file.open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({'phase': name, 'at': time.monotonic()}) + '\n')

    return mark


def product_phase(product_id: str, step: str) -> str:
    '''A product step's phase name: `SHORT_ID` hex digits of the product ID, then the step.'''
    return f'{product_id[:SHORT_ID]}:{step}'


def phase_profile(phases: Sequence[supervisor.Phase]) -> dict[str, dict]:
    '''For each phase seen, the seconds from its first to its last sample and its largest sample.

    The JSON writers sort keys, so `result.json` lists the phases by name, not in their order.
    '''
    return {
        p.name: {
            'seconds': p.last_seen - p.first_seen,
            'max_footprint_bytes': p.max_footprint_bytes,
        }
        for p in phases
    }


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


def scratch_for(control_dir: Path) -> Path:
    '''The scratch directory beside the control directory.'''
    return control_dir.with_name(control_dir.name + '.scratch')


def confined(control_dir: Path, data_dir: Path) -> bool:
    '''Whether the control directory is strictly inside `data_dir/derived/acs/target-controls`.'''
    root = data_dir.resolve() / 'derived' / 'acs' / 'target-controls'
    return root in control_dir.resolve().parents


def make_parents(control_dir: Path) -> list[Path]:
    '''Create the missing parents of the control directory, topmost first.

    Return the directories this call made. A parent that another process made first is not ours.
    On a failure, remove the ones made here and raise `OSError`.
    '''
    made: list[Path] = []
    for path in reversed([p for p in control_dir.parents if not p.exists()]):
        try:
            path.mkdir()
        except FileExistsError:
            continue
        except OSError:
            remove_all(made)
            raise
        made.append(path)
    return made


def remove_all(made: list[Path]) -> None:
    '''Remove the empty directories made here, deepest first, and stop at the first failure.'''
    for path in reversed(made):
        try:
            path.rmdir()
        except OSError:
            break


def new_control_dir(control_dir: Path, data_dir: Path | None = None) -> Path:
    '''Create the control directory and its scratch directory exclusively.

    Refuse an existing path, a symlink at or above the control directory (below `data_dir`, when
    given), an existing scratch directory, and (with `data_dir`) a control directory that is not
    inside `data_dir/derived/acs/target-controls`. A failing `mkdir` is a refusal too. A refusal
    changes nothing that existed and removes the directories this call made, except a control
    directory that another process made first.
    '''
    control_dir = Path(control_dir)
    scratch = scratch_for(control_dir)
    stop = Path(data_dir) if data_dir is not None else None
    if stop is not None and not confined(control_dir, stop):
        raise Refusal('control_dir', control_dir)
    for path in (control_dir, *control_dir.parents):
        if path == stop or (stop is None and path != control_dir):
            break
        if path.is_symlink():
            raise Refusal('control_dir', control_dir)
    if control_dir.exists() or scratch.exists() or scratch.is_symlink():
        raise Refusal('control_dir', control_dir)
    made: list[Path] = []
    try:
        made = make_parents(control_dir)
        control_dir.mkdir()
    except FileExistsError:
        raise Refusal('control_dir', control_dir) from None
    except OSError:
        remove_all(made)
        raise Refusal('control_dir', control_dir) from None
    try:
        scratch.mkdir()
    except OSError:
        remove_all([*made, control_dir])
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


def core_only(mapping_inputs: dict) -> dict:
    '''Return a deep copy of the Stage 8 inputs whose `sources` holds only `acs/core`.'''
    sources = mapping_inputs.get('sources')
    if not isinstance(sources, dict) or 'acs/core' not in sources:
        raise Refusal('input', Path('sources/acs/core'))
    copied = copy.deepcopy(mapping_inputs)
    copied['sources'] = {'acs/core': copied['sources']['acs/core']}
    return copied


def write_slice(frame: pl.LazyFrame, offset: int, length: int, file: Path) -> int:
    '''Collect one slice of `frame`, write it to `file` and return its height.

    The slice is a local, so it is freed on return, before the next one is collected.
    '''
    part = frame.slice(offset, length).collect()
    part.write_parquet(file)
    return part.height


def write_parts(
    frame: pl.LazyFrame, rows: int, directory: Path, *, part_rows: int = CORE_PART_ROWS
) -> pl.LazyFrame:
    '''Write the `rows` rows of `frame` as ordered Parquet parts and scan the parts in order.

    The new `directory` holds `part-000000.parquet` and on, each a slice of `part_rows` rows
    but the last. A slice reaches both scans of the core frame's horizontal concat, so each part
    reads only its own rows. Each part must hold the rows that its slice expects. A frame with
    no rows still writes one part, so the scan keeps the schema.
    '''
    io.require(part_rows > 0, 'part size is not positive')
    directory.mkdir()
    files = []
    for offset in range(0, max(rows, 1), part_rows):
        file = directory / f'part-{len(files):06d}.parquet'
        height = write_slice(frame, offset, part_rows, file)
        io.require(height == min(part_rows, rows - offset), 'core part row count differs')
        files.append(file)
    return pl.scan_parquet(files)


def prepare_core(
    data_dir: Path,
    mapping: Path,
    mapping_inputs: dict,
    scratch: Path,
    *,
    mark: Callable[[str], None] = no_mark,
    part_rows: int = CORE_PART_ROWS,
) -> tuple[tuple, dict]:
    '''Prepare the core source with every existing check, then scan a Parquet copy of it.

    The joined core frame is a horizontal concat, so a later filter reaches neither of its
    scans, and one sink of it holds every row in memory. It is written in parts of `part_rows`
    rows to `scratch / CORE_PARTS`, a person-level copy that stays in scratch, and the copy
    reads as the joined frame: the same rows, columns, dtypes and order. The row count is the
    one that `prepare_sources` checked. `mark` starts the phases `prepare_core:sources` and
    `prepare_core:sink`.
    '''
    mark('prepare_core:sources')
    core, summaries = estimates.prepare_sources(
        data_dir, mapping, core_only(mapping_inputs), scratch
    )
    mark('prepare_core:sink')
    materialized = write_parts(
        core[0], summaries['acs/core']['rows'], scratch / CORE_PARTS, part_rows=part_rows
    )
    return (materialized, *core[1:]), summaries


def observed_for(allocated: dict, registry: list[dict]) -> dict:
    '''Return the one observed product whose native cells the allocated product allocates.'''
    matches = [
        p
        for p in registry
        if p['view'] == 'observed' and all(p[n] == allocated[n] for n in COMPARISON_FIELDS)
    ]
    if len(matches) != 1:
        raise Refusal('product_mapping', Path(allocated['product_id']))
    return matches[0]


def in_groups(frame: pl.LazyFrame, groups: set[Group]) -> pl.LazyFrame:
    '''Keep the rows whose `(unit_a_type, unit_a)` pair is a group; never `unit_a` alone.'''
    ordered = sorted(groups)
    keys = pl.LazyFrame(
        {'unit_a_type': [g.unit_a_type for g in ordered], 'unit_a': [g.unit_a for g in ordered]},
        schema={'unit_a_type': pl.String, 'unit_a': pl.String},
    )
    return frame.join(keys, on=['unit_a_type', 'unit_a'], how='semi')


def native_subset(
    base, core, product: dict, nodes, codes, usable, groups: set[Group]
) -> tuple[dict, dict, set[Group]]:
    '''Build the cells and the canonical coverage of the groups, and the product's census.

    The cells and the coverage are those of `expected_native`, from the eligible and baseline
    frames of `_native_plans` limited to the groups, without diagnostics. The filter acts on the
    final `unit_a`, so canonical staffing products filter on the re-keyed industry node. The
    census and the subsets are collected together, so they share one scan, and the subsets keep
    only the columns that `aggregate` reads.
    '''
    eligible, baseline, _ = estimates._native_plans(base, core, product, nodes, codes, usable)
    plans = [
        eligible.select('unit_a_type', 'unit_a').unique(),
        in_groups(eligible, groups).select(*AGGREGATE_COLUMNS),
    ]
    if baseline is not None:
        plans.append(in_groups(baseline, groups).select(*AGGREGATE_COLUMNS))
    census, subset, *covered = pl.collect_all(plans)
    cells = estimates.complete_components(estimates.aggregate(subset.lazy()), product)
    coverage = (
        estimates.denominator_groups(
            estimates.complete_components(estimates.aggregate(covered[0].lazy()), product)
        )
        if covered
        else {}
    )
    return cells, coverage, {Group(*pair) for pair in census.iter_rows()}


def destinations(origin: str, view: str, factors: dict, counties: dict) -> set[Group]:
    '''Return the groups that one origin reaches by the rule of `allocation`.

    Only a positive factor routes mass, and a county routes to its CBSA only when it is
    metropolitan.
    '''
    io.require(view in ALLOCATED_VIEWS, 'not an allocated view')
    reached = set()
    for county_id, factor in factors.get(origin, []):
        if factor <= 0:
            continue
        facts = counties[county_id]
        if view == 'allocated_county':
            reached.add(Group('county', county_id))
        elif facts['cbsa_type'] == 'metropolitan':
            reached.add(Group('cbsa', facts['cbsa_id']))
    return reached


def origins_for(view: str, groups: set[Group], factors: dict, counties: dict) -> set[str]:
    '''Every work PUMA (the observed `unit_a`) with a positive factor into a sampled group.'''
    return {o for o in factors if destinations(o, view, factors, counties) & groups}


def allocated_census(
    observed_census: set[Group], view: str, factors: dict, counties: dict
) -> set[Group]:
    '''The destination groups of every observed origin with eligible persons.

    Each origin must be covered by its factors, as `allocation` requires of every native origin.
    '''
    reached = set()
    for group in observed_census:
        origin_factors = factors.get(group.unit_a, [])
        io.require(
            origin_factors and estimates.close_share(sum(f for _, f in origin_factors), 1.0),
            'workplace factors do not cover native origin',
        )
        reached |= destinations(group.unit_a, view, factors, counties)
    return reached


def allocated_subset(
    observed_cells: dict, product: dict, factors, counties, groups: set[Group], origins: set[str]
) -> tuple[dict, list[dict]]:
    '''Allocate whole origins and keep the sampled destinations and the origins' residuals.

    `observed_cells` hold every origin with a positive factor into a sampled destination, so the
    sampled destinations are complete. Other destinations are partial and are dropped. The
    conservation checks of `allocation_checks` only record a status, so a failed one is raised
    here.
    '''
    measurements = []
    cells, residuals = estimates.allocation(
        observed_cells, product, factors, counties, measurements=measurements
    )
    io.require(
        all(m['status'] == 'pass' for m in measurements),
        'sampled allocation does not conserve its origins',
    )
    sampled = {key: value for key, value in cells.items() if Group(*key[:2]) in groups}
    return sampled, [r for r in residuals if r['workplace_unit'] in origins]


def expect_size_gate_on_empty_cells(support: list[dict]) -> list[dict]:
    '''Add `size_gate_pending` to every independent support row with no persons.

    Owner ruling, 2026-11-29: r5 is right. A component-year cell with no persons, whose pooled
    point is defined, is a support row that the independent calculation fills with `zero()` and
    empty flags. The spec says every target keeps `size_gate_pending`, so r5 keeps it on that
    row and the reconciler expects it. Rows with persons, and the other tables, are unchanged.
    The flags stay sorted and distinct.
    '''
    return [
        row | {'flags': sorted({*row['flags'], 'size_gate_pending'})}
        if row['n_unweighted'] == 0
        else row
        for row in support
    ]


def expected_rows(cells: dict, coverage: dict, product: dict) -> dict[str, list[dict]]:
    '''The independent rows of the cells, by table.'''
    support, replicates, targets = estimates.finalize(cells, coverage, product)
    support = expect_size_gate_on_empty_cells(support)
    return {'target_support': support, 'replicate_estimates': replicates, 'targets': targets}


def by_group(facts: dict) -> dict[Group, dict]:
    '''Split cells or coverage, whose keys start with the pair, into one dict for each group.'''
    parts = defaultdict(dict)
    for key, value in facts.items():
        parts[Group(*key[:2])][key] = value
    return parts


class Subset(NamedTuple):
    '''One product's recomputed facts on its sampled groups, and its full independent census.'''

    cells: dict
    coverage: dict
    census: set[Group]
    residuals: list[dict]
    origins: set[str]


def product_subset(
    product: dict,
    groups: set[Group],
    registry: list[dict],
    *,
    base,
    core,
    codes,
    usable,
    nodes,
    counties,
    factors,
    mark: Callable[[str], None] = no_mark,
) -> Subset:
    '''Recompute one product on its sampled groups.

    An allocated product allocates whole origins: every work PUMA with a positive factor into a
    sampled group, which is the `unit_a` of the observed product it allocates. Its census holds
    the destinations of every observed origin with eligible persons. Only `allocated_msa` has
    residual rows. A native product has no origins. `mark` starts the product's phases
    `native_subset` and, for an allocated product, `allocated_subset`.
    '''
    view = product['view']
    mark(product_phase(product['product_id'], 'native_subset'))
    if view not in ALLOCATED_VIEWS:
        cells, coverage, census = native_subset(base, core, product, nodes, codes, usable, groups)
        return Subset(cells, coverage, census, [], set())
    origins = origins_for(view, groups, factors, counties)
    native, _, observed_census = native_subset(
        base,
        core,
        observed_for(product, registry),
        nodes,
        codes,
        usable,
        {Group(ORIGIN_TYPE, origin) for origin in origins},
    )
    mark(product_phase(product['product_id'], 'allocated_subset'))
    cells, residuals = allocated_subset(native, product, factors, counties, groups, origins)
    census = allocated_census(observed_census, view, factors, counties)
    return Subset(cells, {}, census, residuals, origins)


def target_selector(registry: list[dict]) -> dict[str, tuple[str, dict[str, str]]]:
    '''Map each product to its target table and the fields that select its rows there.

    The target tables have no `product_id`, and both allocated views share one table. Refuse
    unless the map is one-to-one across the 50 products.
    '''
    selector, owners = {}, set()
    for product in registry:
        view = product['view']
        table = 'targets_allocated_area_mix' if view in ALLOCATED_VIEWS else 'targets_' + view
        fields = {
            'family': product['family'],
            'vintage': product['vintage'],
            'sample_set': product['sample_set'],
            'universe': product['base_universe'] + ':' + product['evidence_policy'],
        }
        identity = (table, *fields.values())
        if identity in owners or product['product_id'] in selector:
            raise Refusal('product_mapping', Path(product['product_id']))
        owners.add(identity)
        selector[product['product_id']] = (table, fields)
    if len(selector) != PRODUCT_COUNT:
        raise Refusal('product_mapping', Path('products'))
    return selector


def in_sampled(frame: pl.LazyFrame, groups: set[Group]) -> pl.LazyFrame:
    '''Plain `is_in` predicates that the Parquet scan can prune on, then the exact pair match.

    The values are Python lists: Polars 2.0 deprecates `is_in` with a Series of the column's type.
    '''
    types = sorted({g.unit_a_type for g in groups})
    units = sorted({g.unit_a for g in groups})
    return in_groups(
        frame.filter(pl.col('unit_a_type').is_in(types) & pl.col('unit_a').is_in(units)), groups
    )


def read_r5_rows(
    directory: Path,
    product: dict,
    groups: set[Group],
    selector: dict[str, tuple[str, dict[str, str]]],
) -> dict[str, list[dict]]:
    '''Read r5's rows of one product's groups, through filters the scan can prune on.

    Support and replicate rows filter on `view` and `product_id`, target rows on the product's
    selector fields, and all three on the groups. `compare_product` reads one group at a time.
    The residuals are read by `read_r5_residuals`.
    '''
    product_id, view = product['product_id'], product['view']
    table, fields = selector[product_id]

    def scan(name):
        return pl.scan_parquet(directory / (name + '.parquet'))

    own = (pl.col('view') == view) & (pl.col('product_id') == product_id)
    plans = {
        'target_support': in_sampled(scan('target_support').filter(own), groups),
        'replicate_estimates': in_sampled(scan('replicate_estimates').filter(own), groups),
        'targets': in_sampled(
            scan(table).filter(pl.all_horizontal([pl.col(n) == v for n, v in fields.items()])),
            groups,
        ),
    }
    frames = pl.collect_all(list(plans.values()))
    return {name: frame.to_dicts() for name, frame in zip(plans, frames, strict=True)}


def read_r5_residuals(directory: Path, product_id: str, origins: Sequence[str]) -> list[dict]:
    '''Read r5's residual rows of one product whose `workplace_unit` is one of the origins.'''
    return (
        pl.scan_parquet(directory / 'allocation_residuals.parquet')
        .filter(
            (pl.col('product_id') == product_id) & pl.col('workplace_unit').is_in(list(origins))
        )
        .collect()
        .to_dicts()
    )


def origin_chunks(origins: set[str], size: int) -> list[list[str]]:
    '''The sorted origins, in consecutive chunks of at most `size`.'''
    ordered = sorted(origins)
    return [ordered[at:at + size] for at in range(0, len(ordered), size)]


def json_safe(value):
    '''Non-finite floats become their repr, as in `reconcile_stage9.fail`, so JSON holds them.'''
    if isinstance(value, float) and not math.isfinite(value):
        return repr(value)
    if isinstance(value, dict):
        return {name: json_safe(member) for name, member in value.items()}
    if isinstance(value, (list, tuple)):
        return [json_safe(member) for member in value]
    return value


class Mismatches:
    '''Count every mismatch; keep the first `cap` (all when `cap` is None) with their values.

    The value record of a kept mismatch is the mismatch plus `r5` and `independent`.
    '''

    def __init__(self, cap: int | None):
        self.cap = cap
        self.count = 0
        self.kept: list[dict] = []
        self.values: list[dict] = []

    def add(self, mismatch: dict, r5, independent) -> None:
        self.count += 1
        if self.cap is None or len(self.kept) < self.cap:
            self.kept.append(mismatch)
            self.values.append(json_safe({**mismatch, 'r5': r5, 'independent': independent}))


def compare_into(
    found: Mismatches,
    table: str,
    product_id: str,
    actual: list[dict],
    expected: list[dict],
    keys: Sequence[str],
) -> int:
    '''Add every difference between r5's rows (`actual`) and the independent rows to `found`.

    A key is the full key with its null fields kept. A key held twice on either side is one
    `duplicate_key`, and its fields are not compared. Fields compare through
    `reconcile_stage9._field_equal` with `table` as the name and the independent row, whose
    `view` selects the allocated tolerance. A `targets_*` table is named `targets` in the
    records. Return the number of distinct keys compared.
    '''
    name = 'targets' if table.startswith('targets_') else table
    r5, independent = defaultdict(list), defaultdict(list)
    for rows, index in ((actual, r5), (expected, independent)):
        for row in rows:
            index[tuple(row[n] for n in keys)].append(row)
    union = set(r5) | set(independent)

    def mismatch(key, kind, field=None):
        return {
            'table': name,
            'product_id': product_id,
            'key': dict(zip(keys, key, strict=True)),
            'field': field,
            'kind': kind,
        }

    for key in sorted(union, key=reconcile_stage9.sort_key):
        a, e = r5.get(key, []), independent.get(key, [])
        if len(a) > 1 or len(e) > 1:
            found.add(mismatch(key, 'duplicate_key'), a, e)
        elif not a:
            found.add(mismatch(key, 'missing_in_r5'), None, e[0])
        elif not e:
            found.add(mismatch(key, 'extra_in_r5'), a[0], None)
        else:
            for field in sorted(set(a[0]) | set(e[0])):
                r5_value, value = a[0].get(field), e[0].get(field)
                if not reconcile_stage9._field_equal(table, field, r5_value, value, e[0], False):
                    found.add(mismatch(key, 'value', field), r5_value, value)
    return len(union)


def compare_table(
    table: str, product_id: str, actual: list[dict], expected: list[dict], keys: Sequence[str]
) -> tuple[list[dict], list[dict], int]:
    '''Return every mismatch of one table, the value record of each, and the keys compared.'''
    found = Mismatches(None)
    rows = compare_into(found, table, product_id, actual, expected, keys)
    return found.kept, found.values, rows


def census_mismatches(product_id: str, independent: set[Group], r5: set[Group]) -> list[dict]:
    '''Every group in one census and not in the other, in both directions.'''
    return [
        {
            'table': 'census',
            'product_id': product_id,
            'key': {'unit_a_type': group.unit_a_type, 'unit_a': group.unit_a},
            'field': None,
            'kind': 'missing_in_r5' if group in independent else 'extra_in_r5',
        }
        for group in sorted(independent ^ r5, key=reconcile_stage9.sort_key)
    ]


def compare_residuals(
    found: Mismatches,
    r5_directory: Path,
    product_id: str,
    residuals: list[dict],
    origins: set[str],
    read: Callable,
) -> int:
    '''Add the differences between r5's residual rows of the origins and `residuals` to `found`.

    The rows are read and compared one chunk of `RESIDUAL_ORIGIN_CHUNK` sorted origins at a
    time. Within one product the key fields before `workplace_unit` are constant, so the
    mismatches come in the order of one comparison of all the rows. `allocated_subset` keeps
    only the origins' residuals. Any other independent residual is chunked by its origin too,
    but r5 is read only for the origins, so it is missing in r5. `read(reader, *args)` runs each
    read, so the caller can time it. Return the number of distinct keys compared.
    '''
    expected = defaultdict(list)
    for row in residuals:
        expected[row['workplace_unit']].append(row)
    compared = 0
    for chunk in origin_chunks(origins | set(expected), RESIDUAL_ORIGIN_CHUNK):
        # Both sides are arguments, so neither outlives this chunk's comparison.
        compared += compare_into(
            found,
            'allocation_residuals',
            product_id,
            read(read_r5_residuals, r5_directory, product_id, [o for o in chunk if o in origins]),
            [row for origin in chunk for row in expected.pop(origin, [])],
            COMPARISON_KEYS['allocation_residuals'],
        )
    return compared


def compare_product(
    product: dict,
    sampled: list[SampledGroup],
    r5_census: set[Group],
    found: Mismatches,
    *,
    registry: list[dict],
    selector: dict,
    r5_directory: Path,
    context: dict,
    mark: Callable[[str], None] = no_mark,
) -> tuple[dict, dict]:
    '''Recompute one product's sampled groups and add its census and row differences to `found`.

    r5's rows are read and compared one part at a time, so the child holds r5's rows of one
    part: for `allocated_msa` first each chunk of residual origins (`compare_residuals`), then
    each sampled group's rows of the other three tables. The independent residuals are held
    until they are compared, and each group's cells until it is finalized. Each group is
    finalized and compared on its own, so the child holds one group's expected rows, and its
    finalize time is measured alone. Return the product's record and its phase times:
    `read_r5` sums the reads, and `compare` is the rest after `calculate`. `mark` starts the
    product's phases: those of `product_subset`, then `read_r5` before the first read and
    `compare` right after it, which compares the census first. Reads, finalizing and
    comparisons then alternate from part to part, so the later reads fall in the `compare`
    phase too.
    '''
    product_id, view = product['product_id'], product['view']
    groups = {s.group for s in sampled}
    started = time.monotonic()
    subset = product_subset(product, groups, registry, mark=mark, **context)
    calculated = time.monotonic()
    census, residuals, origins = subset.census, subset.residuals, subset.origins
    cells, coverage = by_group(subset.cells), by_group(subset.coverage)
    # Without the subset, the residuals are freed once compared and each group's cells once
    # finalized.
    del subset
    reading = 0.0
    comparing = False

    def start_compare():
        '''Start the `compare` phase with the census, once.'''
        nonlocal comparing
        if comparing:
            return
        comparing = True
        mark(product_phase(product_id, 'compare'))
        for mismatch in census_mismatches(product_id, census, r5_census):
            found.add(
                mismatch, mismatch['kind'] == 'extra_in_r5', mismatch['kind'] == 'missing_in_r5'
            )

    def read(reader, *args):
        '''Run one read of r5 and add its time to `reading`. The first read ends `read_r5`.'''
        nonlocal reading
        before = time.monotonic()
        rows = reader(*args)
        reading += time.monotonic() - before
        start_compare()
        return rows

    mark(product_phase(product_id, 'read_r5'))
    tables = {
        'target_support': 'target_support',
        'replicate_estimates': 'replicate_estimates',
        'targets': selector[product_id][0],
    }
    compared = dict.fromkeys(tables, 0)
    if view == 'allocated_msa':
        compared['allocation_residuals'] = compare_residuals(
            found, r5_directory, product_id, residuals, origins, read
        )
    del residuals
    finalize_seconds = []
    for drawn in sampled:
        group = drawn.group
        actual = read(read_r5_rows, r5_directory, product, {group}, selector)
        before = time.monotonic()
        expected = expected_rows(cells.pop(group, {}), coverage.pop(group, {}), product)
        finalize_seconds.append(
            {
                'unit_a_type': group.unit_a_type,
                'unit_a': group.unit_a,
                'seconds': time.monotonic() - before,
            }
        )
        # Each table is popped, so this group's rows are freed before the next group's read.
        for name, table in tables.items():
            compared[name] += compare_into(
                found,
                table,
                product_id,
                actual.pop(name),
                expected.pop(name),
                COMPARISON_KEYS[name],
            )
    # A product with nothing to read still compares its census.
    start_compare()
    record = {
        'sampled': [
            {'unit_a_type': s.group.unit_a_type, 'unit_a': s.group.unit_a, 'roles': list(s.roles)}
            for s in sampled
        ],
        'census_size_independent': len(census),
        'census_size_r5': len(r5_census),
        'rows_compared': compared,
        'finalize_seconds': finalize_seconds,
    }
    phases = {
        'calculate': calculated - started,
        'read_r5': reading,
        'compare': time.monotonic() - calculated - reading,
    }
    return record, phases


def product_scope(registry: list[dict], products: Sequence[str] | None) -> list[dict]:
    '''The registry entries that `products` names, all of them for `None`.

    Unknown or no product IDs refuse, naming the first unknown ID.
    '''
    known = {p['product_id'] for p in registry}
    named = known if products is None else set(products)
    unknown = sorted(named - known)
    if unknown or not named:
        raise Refusal('products', Path(unknown[0] if unknown else 'products'))
    return [p for p in registry if p['product_id'] in named]


def calculate_and_compare(
    data_dir: Path,
    r5_directory: Path,
    scratch: Path,
    *,
    mapping_run: str,
    mapping_outputs_sha256: str,
    request: dict,
    seed: int,
    k: int,
    products: Sequence[str] | None = None,
) -> tuple[dict, list[dict]]:
    '''The child's whole job: recompute the sampled groups, then compare them and the census.

    It runs no identity check and writes only under `scratch`. Unknown or no product IDs refuse
    before any read. A failed check of the existing calculation, such as a conservation check of
    the sampled allocation, raises `ValueError`, which propagates. At the start of each phase it
    appends a line to `scratch / CHILD_PHASES`, from which the parent profiles the phases.
    '''
    registry = estimates.products()
    selector = target_selector(registry)
    scope = product_scope(registry, products)
    mark = phase_marker(scratch)
    phases = {}
    clock = time.monotonic()

    def lap(name):
        nonlocal clock
        now = time.monotonic()
        phases[name] = now - clock
        clock = now

    mark('selected_mapping')
    mapping, mapping_inputs, *_ = io.selected_mapping(
        data_dir, mapping_run, mapping_outputs_sha256, request
    )
    lap('selected_mapping')
    core, _ = prepare_core(data_dir, mapping, mapping_inputs, scratch, mark=mark)
    base, codes, usable = estimates.semantic_frame(core)
    lap('prepare_core')
    mark('reference_facts')
    nodes, counties, factors, _, _ = reconcile_stage9.reference_facts(
        data_dir, {'request': request}, mapping
    )
    lap('reference_facts')
    mark('sample:group_summary')
    summary = group_summary(
        pl.scan_parquet(r5_directory / 'target_support.parquet'),
        [p['product_id'] for p in scope],
    )
    mark('sample:draw')
    drawn = draw_sample(summary, seed=seed, k=k)
    # The summary holds each product's distinct pairs, so it is r5's census too.
    r5_census = defaultdict(set)
    for product_id, unit_a_type, unit_a in summary.select(
        'product_id', 'unit_a_type', 'unit_a'
    ).iter_rows():
        r5_census[product_id].add(Group(unit_a_type, unit_a))
    lap('sample')
    context = dict(
        base=base,
        core=core,
        codes=codes,
        usable=usable,
        nodes=nodes,
        counties=counties,
        factors=factors,
    )
    found = Mismatches(MISMATCH_CAP)
    records = {}
    phases['products'] = {}
    for product in scope:
        product_id = product['product_id']
        records[product_id], phases['products'][product_id] = compare_product(
            product,
            drawn.get(product_id, []),
            r5_census.get(product_id, set()),
            found,
            registry=registry,
            selector=selector,
            r5_directory=r5_directory,
            context=context,
            mark=mark,
        )
    body = {
        'status': 'equal' if found.count == 0 else 'unequal',
        'scope': 'full' if len(scope) == len(registry) else 'pilot',
        'seed': seed,
        'k': k,
        'products': records,
        'mismatch_count': found.count,
        'mismatches': found.kept,
        'phases': phases,
    }
    return body, found.values


def value_leaks(result: dict) -> list[str]:
    '''Return the dotted paths of the leaves of `result` that may hold a value.

    A number may sit only in a field named in `NUMERIC_FIELDS`, at a `PROFILE_FIELDS` leaf of
    a phase in the top-level `phases_profile`, or anywhere under `rows_compared`, `phases` or
    `finalize_seconds`. A string that reads as a decimal number is a leak anywhere, because
    exact sums are strings. A boolean is not a number here. List items are named by their
    position.
    '''
    leaks = []

    def walk(value, path):
        if isinstance(value, dict):
            for name, member in value.items():
                walk(member, (*path, str(name)))
        elif isinstance(value, (list, tuple)):
            for position, member in enumerate(value):
                walk(member, (*path, str(position)))
        elif isinstance(value, bool):
            return
        elif isinstance(value, (int, float)):
            named = bool(path) and path[-1] in NUMERIC_FIELDS
            profiled = len(path) == 3 and path[0] == 'phases_profile' and path[2] in PROFILE_FIELDS
            if not (named or profiled) and NUMERIC_SECTIONS.isdisjoint(path):
                leaks.append('.'.join(path))
        elif isinstance(value, str) and DECIMAL_TEXT.fullmatch(value):
            leaks.append('.'.join(path))

    walk(result, ())
    return leaks


def write_outputs(control_dir: Path, result: dict, values: list[dict]) -> None:
    '''Refuse a result that leaks a value, else write both files, each exclusively.

    `mismatch-values.json` is written first. If `result.json` then fails, the values file is
    removed again, so a later refusal leaves only its own `result.json`.
    '''
    if value_leaks(result):
        raise Refusal('value_leak', control_dir)
    values_file = control_dir / 'mismatch-values.json'
    io.write_exclusive(values_file, json_safe(values))
    try:
        io.write_exclusive(control_dir / 'result.json', result)
    except BaseException:
        values_file.unlink()
        raise


def peak_footprint_bytes() -> int:
    '''Peak resident size of this process (bytes on macOS), for a refusal before the child runs.

    Once the child has run, a result or refusal carries the child's sampled footprint instead.
    '''
    return int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def read_request(request_file: Path) -> dict:
    '''The request file's JSON object; anything else refuses as `input`.'''
    try:
        request = json.loads(Path(request_file).read_text(encoding='utf-8'))
    except (OSError, ValueError):
        raise Refusal('input', request_file) from None
    if not isinstance(request, dict):
        raise Refusal('input', request_file)
    return request


def checked_options(k: int, products: Sequence[str] | None, request: dict | Path) -> dict:
    '''Refuse `k < MIN_K` and unknown products before any read, then return the request.

    A request given as a file is read here, after the control directory exists, so a bad file
    leaves a refused `result.json`.
    '''
    if k < MIN_K:
        raise Refusal('input', Path(f'k={k}'))
    if products is not None:
        product_scope(estimates.products(), products)
    return read_request(request) if isinstance(request, Path) else request


def product_list(value: str | None) -> list[str] | None:
    '''The product IDs of a `--products` value; `None` names every product.'''
    if value is None:
        return None
    return [p.strip() for p in value.split(',') if p.strip()]


def child_command(
    data_dir: Path,
    run_id: str,
    scratch: Path,
    *,
    mapping_run: str,
    mapping_outputs_sha256: str,
    request: dict,
    seed: int,
    k: int,
    products: Sequence[str] | None,
) -> list[str]:
    '''The `_child` command line. It runs this file, so it holds `reconcile_stage9` for `pgrep`.

    The paths are absolute, because the child runs in scratch.
    '''
    argv = [
        sys.executable,
        str(Path(__file__).absolute()),
        '_child',
        run_id,
        '--data-dir', str(Path(data_dir).absolute()),
        '--scratch', str(Path(scratch).absolute()),
        '--mapping-run', mapping_run,
        '--mapping-outputs-sha256', mapping_outputs_sha256,
        '--request-json', json.dumps(request, sort_keys=True),
        '--seed', str(seed),
        '--random-groups', str(k),
    ]  # fmt: skip
    if products is not None:
        argv += ['--products', ','.join(products)]
    return argv


def child_outputs(scratch: Path, outcome: Outcome, control_dir: Path) -> tuple[dict, list]:
    '''Return the child's body and values, or raise the refusal that the child's end calls for.

    A stop comes first. Then comes the child's own refusal, whose reason must be one that a
    child may report, else `input`. Then an exit other than 0, or a body or values file that is
    missing or malformed, is `input`. Each names `control_dir`, because scratch does not
    outlive the run.
    '''
    if outcome.stop is not None:
        raise Refusal(outcome.stop, control_dir)

    def read(name):
        try:
            return json.loads((scratch / name).read_text(encoding='utf-8'))
        except (OSError, ValueError):
            raise Refusal('input', control_dir) from None

    if (scratch / CHILD_REFUSAL).exists():
        refusal = read(CHILD_REFUSAL)
        reason = refusal.get('reason') if isinstance(refusal, dict) else None
        known = isinstance(reason, str) and reason in CHILD_REASONS
        raise Refusal(reason if known else 'input', control_dir)
    if outcome.returncode != 0:
        raise Refusal('input', control_dir)
    body, values = read(CHILD_BODY), read(CHILD_VALUES)
    if not (
        isinstance(body, dict)
        and body.get('status') in ('equal', 'unequal')
        and isinstance(body.get('phases'), dict)
        and isinstance(values, list)
    ):
        raise Refusal('input', control_dir)
    return body, values


def post_checks(
    r5_directory: Path, outputs_sha256: str, recorded: dict[str, dict], checkout_root: Path
) -> dict:
    '''Authenticate r5's pin again and rerun the software check, so a change in the run fails.'''
    try:
        io.stage8.authenticate_bundle(r5_directory, outputs_sha256)
    except (ValueError, OSError):
        raise Refusal('pin', r5_directory) from None
    differing = software_check(recorded, checkout_root)
    if differing:
        raise Refusal('software', checkout_root)
    return {'pin': 'pass', 'software_differing': differing}


def as_refusal(error: BaseException, control_dir: Path) -> Refusal:
    '''A refusal as it is, a stop signal as `interrupted` and any other failure as `input`.'''
    if isinstance(error, Refusal):
        return error
    reason = 'interrupted' if isinstance(error, supervisor.Interrupted) else 'input'
    return Refusal(reason, control_dir)


def run(
    data_dir: Path,
    run_id: str,
    outputs_sha256: str,
    control_dir: Path,
    *,
    mapping_run: str,
    mapping_outputs_sha256: str,
    request: dict[str, str] | Path,
    seed: int,
    k: int,
    products: Sequence[str] | None,
    memory_limit_bytes: int,
    wall_limit_seconds: float,
    checkout_root: Path = ROOT,
) -> int:
    '''The parent's whole job; return the exit code (0 equal, 1 unequal, 2 refused).

    It makes the control directory, checks the options, runs the identity checks, supervises
    the `_child` command for what is left of the wall limit, reads the child's files, then
    authenticates r5 again and reruns the software check. Only then does it write `result.json`
    and `mismatch-values.json`. A `control_dir` refusal writes nothing. Every later refusal
    leaves only the refused `result.json`, and scratch is removed on every exit. A stop signal
    before the outputs is refused as `interrupted`, any other failure as `input`. Stop signals
    are caught on the main thread only. Once the child has run, the result and any refusal
    carry the profile of the phases the parent saw it in (`phase_profile`).
    '''
    started = time.monotonic()
    data_dir, control_dir = Path(data_dir), Path(control_dir)
    try:
        new_control_dir(control_dir, data_dir)
    except Refusal as error:
        return refuse(control_dir, error, run_id, wall_seconds=0.0, max_footprint_bytes=0)
    scratch = scratch_for(control_dir)
    stops = supervisor.StopSignals()
    footprint = profile = None
    with supervisor.stop_signals(stops):
        try:
            try:
                request = checked_options(k, products, request)
                r5_directory, inputs, identity = identity_checks(
                    data_dir,
                    run_id,
                    outputs_sha256,
                    mapping_run=mapping_run,
                    mapping_outputs_sha256=mapping_outputs_sha256,
                    request=request,
                    checkout_root=checkout_root,
                )
                identified = time.monotonic()
                argv = child_command(
                    data_dir,
                    run_id,
                    scratch,
                    mapping_run=mapping_run,
                    mapping_outputs_sha256=mapping_outputs_sha256,
                    request=request,
                    seed=seed,
                    k=k,
                    products=products,
                )
                outcome = supervise(
                    argv,
                    scratch=scratch,
                    memory_limit_bytes=memory_limit_bytes,
                    wall_limit_seconds=wall_limit_seconds - (identified - started),
                )
                footprint = outcome.max_footprint_bytes
                profile = phase_profile(outcome.phases)
                body, values = child_outputs(scratch, outcome, control_dir)
                calculated = time.monotonic()
                post = post_checks(
                    r5_directory, outputs_sha256, inputs['software']['files'], checkout_root
                )
                finished = time.monotonic()
                phases = body['phases'] | {
                    'identity': identified - started,
                    'child': outcome.wall_seconds,
                    'post_checks': finished - calculated,
                }
                result = body | {
                    'run_id': run_id,
                    'outputs_sha256': outputs_sha256,
                    'identity': identity,
                    'post_checks': post,
                    'phases': phases,
                    'phases_profile': profile,
                    'wall_seconds': finished - started,
                    'max_footprint_bytes': footprint,
                }
            finally:
                # A late signal must not cut the outputs or the cleanup short.
                stops.disarm()
            write_outputs(control_dir, result, values)
            code = 0 if result['status'] == 'equal' else 1
        except (Exception, supervisor.Interrupted) as error:
            code = refuse(
                control_dir,
                as_refusal(error, control_dir),
                run_id,
                wall_seconds=time.monotonic() - started,
                max_footprint_bytes=peak_footprint_bytes() if footprint is None else footprint,
                phases_profile=profile,
            )
        finally:
            shutil.rmtree(scratch, ignore_errors=True)
    return code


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
    random_groups: Annotated[int, typer.Option('--random-groups')] = 30,
    products: Annotated[str | None, typer.Option('--products')] = None,
    memory_limit_gib: Annotated[
        float, typer.Option('--memory-limit-gib')
    ] = MEMORY_LIMIT_BYTES / 2**30,
    wall_limit_seconds: Annotated[
        float, typer.Option('--wall-limit-seconds')
    ] = WALL_LIMIT_SECONDS,
) -> None:
    '''Recompute a seeded sample of r5's target groups and compare it with r5.

    `run` refuses a `--random-groups` below the minimum, so the refusal has the fixed form.
    '''
    raise typer.Exit(
        run(
            data_dir,
            run_id,
            outputs_sha256,
            control_dir,
            mapping_run=mapping_run,
            mapping_outputs_sha256=mapping_outputs_sha256,
            request=request_file,
            seed=seed,
            k=random_groups,
            products=product_list(products),
            memory_limit_bytes=int(memory_limit_gib * 2**30),
            wall_limit_seconds=wall_limit_seconds,
        )
    )


@app.command('_child', hidden=True)
def child(
    run_id: Annotated[str, typer.Argument()],
    data_dir: Annotated[Path, typer.Option('--data-dir')],
    scratch: Annotated[Path, typer.Option('--scratch')],
    mapping_run: Annotated[str, typer.Option('--mapping-run')],
    mapping_outputs_sha256: Annotated[str, typer.Option('--mapping-outputs-sha256')],
    request_json: Annotated[str, typer.Option('--request-json')],
    seed: Annotated[int, typer.Option('--seed')],
    random_groups: Annotated[int, typer.Option('--random-groups')],
    products: Annotated[str | None, typer.Option('--products')] = None,
) -> None:
    '''Calculate and compare under the parent's supervision; write only the child files.

    The child files are the body, the values or the refusal, and the phase markers that
    `calculate_and_compare` appends.

    A refusal, or any other failure, becomes `child-refusal.json` with its reason (`input` for
    an unexplained one) and exit 2. Nothing goes to stderr: the parent owns every diagnostic.
    '''
    try:
        body, values = calculate_and_compare(
            data_dir,
            io.target_directory(data_dir, run_id),
            scratch,
            mapping_run=mapping_run,
            mapping_outputs_sha256=mapping_outputs_sha256,
            request=json.loads(request_json),
            seed=seed,
            k=random_groups,
            products=product_list(products),
        )
        io.write_exclusive(scratch / CHILD_VALUES, values)
        io.write_exclusive(scratch / CHILD_BODY, body)
    except Exception as error:
        reason = error.reason if isinstance(error, Refusal) else 'input'
        io.write_exclusive(scratch / CHILD_REFUSAL, {'reason': reason})
        raise typer.Exit(2) from None


if __name__ == '__main__':
    app()
