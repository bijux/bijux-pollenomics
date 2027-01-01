"""Keep paired REVEALS repeat identity and host consumers on a small CI route."""

from fnmatch import fnmatchcase
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/reveals-repeat-identity.yml"
TESTS = (
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_real_measurements.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/uncertainty/test_covariance_correction_domain.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/normalization/test_reveals_coordinate_precision.py",
    "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_laminar_construction.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_covariance_precision.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_covariance_precision_consumers.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_joint_fixed_site_covariance.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/uncertainty/test_joint_aliquot_covariance.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/uncertainty/test_fixed_site_covariance.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/method_certification/test_native_r_comparison.py",
    "packages/bijux-pollenomics-dev/tests/source_completion/method_certification/test_covariance_clis.py",
    "packages/bijux-pollenomics-dev/tests/lra_validation/native_reference/test_reader_source_replay.py",
    "packages/bijux-pollenomics-lra/tests/unit/dispersal/test_dispersal.py",
    "packages/bijux-pollenomics-lra/tests/unit/dispersal/test_loess_neighborhoods.py",
    "packages/bijux-pollenomics-dev/tests/ci/report_rebuild/scientific_captures/source_roles/test_loess_neighborhoods.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_ppe_normal_rejection_law.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/likelihood/test_shared_ppe_likelihood.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_maher_score_law.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_pollen_percentage_contract.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_paired_pollen_contracts.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_supplied_pollen_contract.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_reveals_repeat_identity.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_reveals_nested_draw_labels.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_reveals_owned_inputs.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_forward.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_forward_result_ownership.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_forward_underflow.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_checked_two_taxon_forward.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/normalization/test_forward_normalization.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_forward.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_forward_taxon_identity.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_joint_ppe_draws.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_regional_draw_source_custody.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_model_identity_strings.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_pair_coordinate_identity.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_regional_draw_love.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_joint_prerequisite_admission.py",
    "packages/bijux-pollenomics-lra/tests/unit/provenance/test_typed_identity.py",
    "packages/bijux-pollenomics-lra/tests/unit/provenance/test_manifest_parameters.py",
    "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_optimized_output_precision.py",
    "packages/bijux-pollenomics-lra/tests/unit/provenance/test_provenance.py",
    "packages/bijux-pollenomics-lra/tests/unit/models/test_seed_contract.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_multisite.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_multisite_content_custody.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_paired_handoff_integrity.py",
    "packages/bijux-pollenomics-lra/tests/unit/workflows/test_series_coordinate_contract.py",
    "packages/bijux-pollenomics-lra/tests/unit/outputs/test_result_bundle_custody.py",
    "packages/bijux-pollenomics-lra/tests/unit/outputs/test_json_values.py",
    "packages/bijux-pollenomics-lra/tests/unit/outputs/test_auxiliary_json.py",
    "packages/bijux-pollenomics-lra/tests/unit/outputs/test_atomic_result_publication.py",
    "packages/bijux-pollenomics-lra/tests/unit/outputs/test_checksum_inventory.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_paired_pollen_contracts.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_radial_support.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_reveals_numeric_configuration.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_reveals_content_identity.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_effective_options.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_point_request_contract.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_paired_regional_execution.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/outputs/test_point_source_readback.py",
    "packages/bijux-pollenomics/tests/unit/reporting/lra_products/test_point_contract_projection.py",
    "packages/bijux-pollenomics/tests/unit/reporting/lra_products/test_workflow.py",
    "packages/bijux-pollenomics/tests/unit/reporting/lra_products/joint/test_workflow.py",
    "packages/bijux-pollenomics-dev/tests/ci/test_reveals_repeat_identity_workflow.py",
)

OWNED_ROOT_TESTS = (
    "packages/bijux-pollenomics/tests/unit/core/filesystem/test_owned_writes.py",
    "packages/bijux-pollenomics/tests/unit/core/filesystem/test_regular_inputs.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/test_root_ownership.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/batches/test_execution.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_cache.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_reservation.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/materialization/test_paths.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/materialization/test_workflow.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/materialization/sead/test_workflow.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/regional_components/test_workflow.py",
    "packages/bijux-pollenomics/tests/unit/analysis/lra/regional_components/test_publication.py",
)


def test_repeat_identity_route_and_consumers() -> None:
    document = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = document["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/method_certification/native_r_comparison.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/method_certification/fixed_site_covariance.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/method_certification/writer_execution.py",
        "docs/report/method-certification/fixed-site-covariance/replay.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/loess.py",
        "packages/bijux-pollenomics-lra/tests/reference/loess/native.R",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/scientific_captures/source_correspondence.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/scientific_captures/source_roles/loess_neighborhoods.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/supplied_pollen.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/draws.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/analytical.py",
        "docs/development/ppe-normal-rejection-law.md",
        "reports/science/english-lra-pollen-prediction.md",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/english_shared_ppe.py",
        "docs/development/maher-pollen-score-law.md",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/regional.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/provenance/typed_identity.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/configuration.py",
        "packages/bijux-pollenomics-lra/tests/conftest.py",
        "packages/bijux-pollenomics-lra/tests/unit/conftest.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/owned_tree.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/__init__.py",
        "docs/public/pollenomics/architecture/lra-engine.md",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/errors/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/execution/adapter.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/command_line/runtime/lra.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/lra_products/joint/estimands.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/lra_products/workflow.py",
        "packages/bijux-pollenomics/tests/unit/reporting/lra_products/joint/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/model.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra/support.py",
        "packages/bijux-pollenomics/pyproject.toml",
        "packages/bijux-pollenomics-lra/pyproject.toml",
        "packages/bijux-pollenomics-dev/pyproject.toml",
        "configs/pytest.ini",
        "pyproject.toml",
        "uv.lock",
        WORKFLOW,
        *TESTS,
        *OWNED_ROOT_TESTS,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    job = document["jobs"]["repeat-identity"]
    steps = job["steps"]
    install = next(
        step for step in steps if step.get("name") == "Install locked test dependencies"
    )
    assert "uv sync --frozen" in install["run"]
    test = next(
        step
        for step in steps
        if step.get("name") == "Check repeat identity and consumers"
    )
    command = test["run"]
    assert all(path in command for path in TESTS)
    assert "-m pytest" in command and "--basetemp=artifacts/" in command
    assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in command
    owned_job = document["jobs"]["owned-roots"]
    assert 0 < int(owned_job["timeout-minutes"]) <= 5
    assert "unverified dependency / " in owned_job["name"]
    assert owned_job["if"] == job["if"]
    owned = next(
        step
        for step in owned_job["steps"]
        if step.get("name") == "Check LRA owned roots and filesystem custody"
    )
    assert all(path in owned["run"] for path in OWNED_ROOT_TESTS)
    assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in owned["run"]
    assert "--basetemp=artifacts/" in owned["run"]
