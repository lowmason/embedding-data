import os
from unittest.mock import patch

import pytest
from hypothesis import settings
from typer.testing import CliRunner

pytest.register_assert_rewrite('acs_mapping_fixtures')

# The parallel pre-commit hooks select this profile (--hypothesis-profile=parallel). Their
# workers share the CPU, so a wall-clock deadline measures contention, not the code: under
# load, test_enrichment_preserves_current_order_and_multiplicity took 209-303 ms against
# the default 200 ms. Other runs keep the default profile and its deadline.
settings.register_profile('parallel', deadline=None)

# Tests that build a full upstream chain (raw delivery through Stage 4/5/7/8 bundles, then
# Stage 9 or reconciliation work), each at least 60 s in the 2026-11-14 serial coverage run.
# Together they were 70% of its summed test time. The pre-commit hook deselects them with
# -m 'not slow' and the pre-push / pre-merge-commit hook runs them. They are marked here,
# not in their files, because Stage 8 freezes some test files and Stage 9 owns others.
# An ID that stops matching only makes that test run at commit time again.
SLOW_TESTS = frozenset({
    'tests/test_acs_target_bundle.py::'
    'test_authenticated_bundle_lifecycle_and_adversarial_reconstruction',
    'tests/test_acs_targets_reconciliation.py::'
    'test_genuine_before_build_freeze_independent_reconciliation_and_mutations',
    'tests/test_acs_target_v12.py::test_raw_to_all_four_acs_families_is_offline_and_replayable',
    'tests/test_acs_targets_reconciliation_spill.py::'
    'test_genuine_disk_oracle_lifetimes_unknown_views_and_late_drift',
    'tests/test_acs_target_tables.py::'
    'test_complete_assembly_and_adversarial_cross_table_invariants',
    'tests/test_acs_target_assembly_spill.py::'
    'test_real_fifty_product_derive_write_and_source_independent_lifetimes',
    'tests/test_acs_target_weights.py::'
    'test_exact_weights_keep_positions_duplicates_and_literal_units',
    'tests/test_acs_ct_population.py::'
    'test_v2_national_raw_to_bundle_replay_and_independent_reconciliation',
    # Stage 9 branch only: 78.7 s (59.0 s call, 19.7 s chain fixture setup) in a 2026-11-14
    # serial coverage run of the 51 test functions that main does not have.
    'tests/test_acs_target_assembly_spill.py::'
    'test_complete_write_validates_assembled_tables_from_single_files',
    # Stage 9 guard dry run: the real build, and verify, in a guarded child on the synthetic V12
    # chain, which the module seeds once (7.9 s). Serially on 2026-11-25: 108 s for the build
    # and verify, about 12 s for each of the four forced stops, 179 s for all five. The forced
    # stops are under 60 s, but each runs a real build. Parametrized tests are listed by base
    # name.
    'tests/test_stage9_guard.py::test_dry_run_guarded_build_and_verify',
    'tests/test_stage9_guard.py::test_dry_run_soft_stop_leaves_no_scratch',
    'tests/test_stage9_guard.py::test_dry_run_hard_stop_leaves_only_sigkill_paths',
    # Stage 26 sampled reconciliation: the module-scoped `chain` fixture builds the synthetic
    # V12 chain with the first and replay Stage 9 builds. 453 s of setup (charged to the first
    # test that asks for it) in a serial run on 2026-11-28; each test below needs it.
    'tests/test_acs_targets_sampled_reconciliation.py::test_identity_checks_pass_on_the_fixture',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_identity_refusals_exit_2_before_calculation',
    'tests/test_acs_targets_sampled_reconciliation.py::test_changed_software_is_refused',
    # Task 3 tests need the same `chain` (470 s of setup in a serial run on 2026-11-28). Their
    # calls take under 2 s each, and the module-scoped full independent calculation takes 2.7 s.
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_core_only_keeps_core_and_refuses_without_it',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_materialized_core_equals_the_joined_frame',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_sampled_rows_equal_the_full_independent_calculation',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_census_equals_the_full_calculation_group_keys',
    # Task 4 tests need the same `chain` (452 s of setup in a serial run on 2026-11-28). Each
    # call runs the whole sampled calculation and comparison on the fixture in about 1.2 s.
    'tests/test_acs_targets_sampled_reconciliation.py::test_fixture_reconciles_equal',
    'tests/test_acs_targets_sampled_reconciliation.py::test_mutation_is_named_by_field',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_removed_group_is_caught_by_the_census',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_result_holds_no_value_and_values_file_holds_both',
    # Task 5 tests need the same `chain` (453 s of setup in a serial run on 2026-11-28). The
    # command and pgrep calls run the supervised reconciliation in about 2.3 s each. The
    # supervisor, parent and child tests without the chain take under 1 s and are not listed.
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_limit_stop_removes_scratch_and_records_refusal',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_command_exits_0_on_the_fixture_and_leaves_no_scratch',
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_running_child_is_visible_to_the_host_pgrep',
    # Task 5b needs the same `chain` (453 s of setup in a serial run on 2026-11-28). Its call
    # takes 2.8 s: the sampled calculation directly, then once more under the parent.
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_child_marks_each_phase_and_the_parent_profiles_them',
    # The one-group-at-a-time test needs the same `chain` (about 450 s of setup in a serial run
    # on 2026-11-29). Its own call reads r5 once per sampled group on the fixture, in seconds.
    'tests/test_acs_targets_sampled_reconciliation.py::'
    'test_r5_rows_are_read_one_sampled_group_at_a_time',
})


def pytest_configure(config):
    config.addinivalue_line(
        'markers', 'slow: builds a full upstream bundle chain; deselected by the pre-commit '
        'hook, run by the pre-push and pre-merge-commit hook')


def pytest_collection_modifyitems(config, items):
    for item in items:
        if item.nodeid.partition('[')[0] in SLOW_TESTS:
            item.add_marker(pytest.mark.slow)

@pytest.fixture
def cli_runner():
    with patch.dict(os.environ):
        os.environ.pop('IPUMS_API_KEY', None)
        os.environ.pop('PYTHON_DOTENV_DISABLED', None)
        yield CliRunner()


@pytest.fixture
def dotenv_path(tmp_path):
    return tmp_path / '.env'


@pytest.fixture
def data_directory(tmp_path):
    return tmp_path / 'data'
