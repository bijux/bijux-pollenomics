"""Keep optional Parquet support isolated and its source tests exercised."""

from fnmatch import fnmatchcase
import os
from pathlib import Path
import subprocess
import sys
import tomllib

import yaml

ROOT = Path(__file__).resolve().parents[4]
WORKFLOW = ".github/workflows/swedish-source-register.yml"
REGISTER_TESTS = (
    "packages/bijux-pollenomics-dev/tests/source_completion/swedish_register"
)


def test_replay_acceptance_route_exercises_actual_optimized_producers() -> None:
    """Run both interpreter modes rather than relying on formal input triggers."""
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    prefix = "packages/bijux-pollenomics-dev/"
    controls = (
        prefix + "tests/lra_validation/test_optimized_replay_gates.py",
        prefix
        + "tests/ci/report_rebuild/scientific_captures/source_roles/test_replay_acceptance.py",
    )
    for changed in (
        *controls,
        prefix + "tests/lra_validation/replay_gate_process.py",
        prefix + "src/bijux_pollenomics_dev/lra_validation/counting_coverage.py",
        prefix
        + "src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_parameter_transfer/reconstruction.py",
        prefix
        + "src/bijux_pollenomics_dev/ci/report_rebuild/scientific_captures/source_roles/replay_acceptance.py",
        prefix
        + "tests/ci/report_rebuild/scientific_captures/source_roles/fixtures/transfer_acceptance_historical.py.txt",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    job = workflow["jobs"]["optimized-replay"]
    assert job["timeout-minutes"] == "5"
    assert job["steps"][-1]["env"]["UV_CACHE_DIR"].startswith(
        "${{ github.workspace }}/artifacts/"
    )
    assert job["strategy"]["matrix"]["include"] == [
        {
            "replay": "counting",
            "selector": "(counting or numerical_refusal) and not transfer",
        },
        {
            "replay": "transfer-reference",
            "selector": "transfer and (unchanged or reference)",
        },
        {
            "replay": "transfer-covariance",
            "selector": "transfer and (components or finite or closure)",
        },
        {
            "replay": "transfer-domain",
            "selector": "transfer and not (unchanged or reference or components or finite or closure)",
        },
    ]
    command = job["steps"][-1]["run"]
    selected = [line for line in command.splitlines() if controls[0] in line]
    assert len(selected) == 1
    assert '-k "$REPLAY_SELECTOR"' in selected[0]
    assert "--basetemp=artifacts/optimized-replay-$REPLAY_FAMILY-tests" in selected[0]
    assert controls[1] in command
    assert 'if [ "$REPLAY_FAMILY" = counting ]' in command
    assert controls[0] not in workflow["jobs"]["source-register"]["steps"][-1]["run"]


def test_replay_matrix_is_a_disjoint_complete_actual_collection() -> None:
    """Keep family selectors from duplicating or omitting parameterized controls."""
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    matrix = workflow["jobs"]["optimized-replay"]["strategy"]["matrix"]["include"]
    environment = os.environ.copy()
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join(
        str(ROOT / "packages" / package / "src")
        for package in (
            "bijux-pollenomics-dev",
            "bijux-pollenomics",
            "bijux-pollenomics-lra",
        )
    )

    def collect(selector: str | None) -> set[str]:
        command = [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            "configs/pytest.ini",
            "-q",
            "-p",
            "no:cacheprovider",
            "--collect-only",
            "packages/bijux-pollenomics-dev/tests/lra_validation/test_optimized_replay_gates.py",
        ]
        if selector is not None:
            command.extend(["-k", selector])
        result = subprocess.run(
            command,
            cwd=ROOT,
            env=environment,
            text=True,
            capture_output=True,
            check=True,
            timeout=60,
        )
        return {
            line.strip() for line in result.stdout.splitlines() if "::test_" in line
        }

    complete = collect(None)
    lanes = [collect(row["selector"]) for row in matrix]
    assert complete and all(lanes)
    assert len({row["replay"] for row in matrix}) == len(matrix)
    for index, lane in enumerate(lanes):
        assert all(not lane & other for other in lanes[index + 1 :])
    assert set().union(*lanes) == complete


def test_swedish_comparison_route_covers_scalar_and_window_owners() -> None:
    """Exercise numeric admission at both producer ingress and comparison callers."""
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    prefix = "packages/bijux-pollenomics-dev/"
    tests = (
        prefix
        + "tests/source_completion/pollen_reconstruction/test_swedish_comparison_windows.py",
        prefix + "tests/landscape_history/landclim/test_cereal_share.py",
        prefix + "tests/landscape_history/landclim/test_classification.py",
        prefix + "tests/landscape_history/landclim/test_component_publication.py",
        prefix + "tests/landscape_history/landclim/test_contrast_publication.py",
        prefix + "tests/landscape_history/landclim/test_joint_directions.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_parameter_transfer.py",
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_represented_publication.py",
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_published_cell_history_release.py",
        prefix + "tests/essd_reproduction/test_published_figure_comparison.py",
        prefix
        + "tests/ci/report_rebuild/scientific_captures/source_roles/test_swedish_comparison_admission.py",
    )
    owners = (
        "source_completion/pollen_reconstruction/swedish_parameter_transfer/comparison.py",
        "source_completion/pollen_reconstruction/swedish_parameter_transfer/sources.py",
        "landscape_history/landclim/cereal_share.py",
        "landscape_history/landclim/classification.py",
        "essd_reproduction/published_figure_comparison.py",
        "ci/report_rebuild/scientific_captures/source_correspondence.py",
        "ci/report_rebuild/scientific_captures/source_roles/swedish_comparison_admission.py",
    )
    for changed in (
        *tests,
        prefix + "tests/landscape_history/landclim/classification_receipt.py",
        prefix
        + "tests/source_completion/pollen_reconstruction/fixtures/parameter_transfer/kernels.py.txt",
        *(prefix + "src/bijux_pollenomics_dev/" + p for p in owners),
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [line for line in command.splitlines() if tests[0] in line]
    assert len(controls) == 1
    assert all(path in controls[0] for path in tests)
    assert "--basetemp=artifacts/swedish-comparison-tests" in controls[0]


def test_register_route_installs_and_exercises_the_optional_extra() -> None:
    config = tomllib.loads(
        (ROOT / "packages/bijux-pollenomics-dev/pyproject.toml").read_text()
    )
    extras = config["project"]["optional-dependencies"]
    assert any(value.startswith("pyarrow") for value in extras["source-register"])
    assert not any(value.startswith("pyarrow") for value in extras["dev"])
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_register/model.py",
        f"{REGISTER_TESTS}/test_capture.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_count_balance/test_products.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/observed_profiles/test_profiles.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/client.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/owned_tree.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/source_custody.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/validation.py",
        "packages/bijux-pollenomics-dev/tests/conftest.py",
        "packages/bijux-pollenomics-dev/tests/ci/conftest.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/conftest.py",
        "packages/bijux-pollenomics-dev/pyproject.toml",
        "packages/bijux-pollenomics-dev/tests/ci/test_swedish_source_register_route.py",
        "uv.lock",
        WORKFLOW,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    step = workflow["jobs"]["source-register"]["steps"][-1]
    command = step["run"]
    assert "uv sync --frozen" in command and "--extra source-register" in command
    assert "python -c 'import pyarrow'" in command
    assert (
        REGISTER_TESTS in command and "test_swedish_source_register_route.py" in command
    )
    assert "--basetemp=artifacts/" in command
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_count_balance --basetemp=artifacts/pollen-count-balance-tests"
        in command
    )
    assert 'test "$(git rev-parse HEAD)" = "$GITHUB_SHA"' in command

    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/observed_profiles --basetemp=artifacts/observed-profile-tests"
        in command
    )


def test_recent_age_route_runs_source_and_authority_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    recent = (
        "packages/bijux-pollenomics-dev/tests/source_completion/swedish_recent_ages"
    )
    chronology = "packages/bijux-pollenomics-dev/tests/source_completion/swedish_source_use/test_neotoma_chronology.py"
    observations = "packages/bijux-pollenomics-dev/tests/source_completion/swedish_source_use/test_neotoma_public.py"
    for changed in (f"{recent}/test_capture.py", chronology, observations):
        assert any(fnmatchcase(changed, pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and recent in line
    ]
    assert len(controls) == 1
    assert chronology in controls[0] and observations in controls[0]
    assert "--basetemp=artifacts/" in controls[0]


def test_dating_control_route_exercises_source_and_provenance() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    prefix = "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_dating_control_"
    for name in ("graph", "capture", "consequences", "publication"):
        assert any(fnmatchcase(f"{prefix}{name}.py", pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and f"{prefix}*.py" in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/dating-control-tests" in controls[0]


def test_cereal_laboratory_route_executes_source_and_sensitivity_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/cereal_laboratory"
    for name in ("inventory", "controls", "sensitivity", "publication"):
        assert any(fnmatchcase(f"{tests}/test_{name}.py", pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and tests in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/cereal-laboratory-tests" in controls[0]


def test_site_dossier_route_executes_source_owner_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/site_dossiers"
    assert any(fnmatchcase(f"{tests}/test_records.py", pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and tests in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/site-dossier-tests" in controls[0]


def test_repeat_dataset_route_triggers_and_runs_behavioral_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/repeat_datasets"
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/repeat_datasets/core_splices.py",
        f"{tests}/test_delivery.py",
        f"{tests}/test_comparisons.py",
        f"{tests}/test_core_splices.py",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and tests in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/swedish-repeat-dataset-tests" in controls[0]


def test_age_recovery_route_exercises_screen_and_dependency_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    recovery = (
        "packages/bijux-pollenomics-dev/tests/source_completion/swedish_age_recovery"
    )
    core = "packages/bijux-pollenomics/tests/unit/analysis/lra/materialization/neotoma/test_pollen_screen.py"
    for changed in (
        f"{recovery}/test_priorities.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/materialization/neotoma/pollen_screen.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/materialization/neotoma/accounting.py",
        core,
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and recovery in line
    ]
    assert len(controls) == 1
    assert core in controls[0]
    assert "--basetemp=artifacts/" in controls[0]


def test_local_operator_route_runs_source_and_reference_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/local_operator_comparison"
    for name in ("test_source.py", "test_comparison.py", "test_r_reference.py"):
        assert any(fnmatchcase(f"{tests}/{name}", pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and tests in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/local-operator-comparison-tests" in controls[0]


def test_temporal_pooling_route_executes_scientific_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/temporal_pooling"
    for name in (
        "test_synthetic.py",
        "test_support.py",
        "test_eligibility.py",
        "test_publication.py",
    ):
        assert any(fnmatchcase(f"{tests}/{name}", pattern) for pattern in paths)
    assert any(
        fnmatchcase(
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/api.py", pattern
        )
        for pattern in paths
    )
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and tests in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/temporal-pooling-tests" in controls[0]


def test_report_portal_census_runs_for_report_and_owner_changes() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    for path in (
        "docs/report/added/reader.md",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/presentation/report_portal/surfaces.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/docs/report_portal_check.py",
        "packages/bijux-pollenomics-dev/tests/test_report_portal_check.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/test_fixed_site_qualification.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/fixtures/fixed_site_covariance/issued-report.json",
        "reports/science/swedish-landscape-results/README.md",
        "docs/report/pollen-reconstruction/README.md",
        "docs/report/pollen-reconstruction/swedish-depositional-context/README.md",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/precision_catalog.py",
    ):
        assert any(fnmatchcase(path, pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    assert (
        "python -m bijux_pollenomics_dev.docs.report_portal_check --repository"
        in command
    )
    assert "packages/bijux-pollenomics-dev/tests/test_report_portal_check.py" in command
    assert (
        "packages/bijux-pollenomics-dev/tests/reader_reports/test_fixed_site_qualification.py"
        in command
    )
    assert (
        "python -m bijux_pollenomics_dev.landscape_history.landclim.precision_catalog"
        in command
    )
    assert (
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_precision_catalog.py"
        in command
    )
    assert "set -euo pipefail" in command


def test_national_execution_route_checks_native_and_request_conservation() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/national_execution"
    core = "packages/bijux-pollenomics/tests/unit/analysis/lra/completeness"
    for changed in (
        f"{tests}/test_run.py",
        f"{tests}/test_native_reference.py",
        f"{core}/test_audit.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/completeness/requests.py",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and tests in line
    ]
    assert len(controls) == 1
    assert core in controls[0]
    assert "--basetemp=artifacts/national-execution-tests" in controls[0]


def test_site_plate_route_requires_vector_runtime_and_browser_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    tests = "packages/bijux-pollenomics-dev/tests/source_completion/site_plates"
    source = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/site_plates"
    for changed in (
        f"{tests}/test_products.py",
        f"{tests}/test_printing.py",
        f"{source}/products.py",
        f"{source}/fonts/DejaVuSans.ttf",
        "uv.lock",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    assert "--extra site-plates" in command
    assert "python -c 'import pypdf'" in command
    assert (
        'export SITE_PLATE_BROWSER="$(command -v google-chrome || command -v chromium)"'
        in command
    )
    assert 'test -x "$SITE_PLATE_BROWSER"' in command
    assert f"{tests} --basetemp=artifacts/site-plate-tests" in command
    config = tomllib.loads(
        (ROOT / "packages/bijux-pollenomics-dev/pyproject.toml").read_text()
    )
    assert config["project"]["optional-dependencies"]["site-plates"] == [
        "pypdf>=7.2,<8"
    ]


def test_grid_contributor_route_executes_source_and_publication_controls() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    prefix = "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_contributor"
    for name in ("s.py", "_publication.py"):
        assert any(fnmatchcase(prefix + name, pattern) for pattern in paths)
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    controls = [
        line
        for line in command.splitlines()
        if "python -m pytest" in line and prefix + "*.py" in line
    ]
    assert len(controls) == 1
    assert "--basetemp=artifacts/grid-contributor-tests" in controls[0]


def test_checked_claim_route_covers_current_builder_and_download_authority() -> None:
    workflow = yaml.load((ROOT / WORKFLOW).read_text(), Loader=yaml.BaseLoader)
    paths = workflow["on"]["pull_request"]["paths"]
    for changed in (
        "presentation/build.py",
        "presentation/scientific-evidence.tex",
        "reports/exports/site-downloads.json",
        "configs/docs/publication/deck_build.py",
        "configs/docs/science_downloads.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/published_figure_comparison.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/test_presentation_build.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/test_checked_claim_custody.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/deck_exports/test_current_build.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/fixtures/southern_claim/issued-checker.py.txt",
    ):
        assert any(fnmatchcase(changed, pattern) for pattern in paths), changed
    command = workflow["jobs"]["source-register"]["steps"][-1]["run"]
    for tests in (
        "packages/bijux-pollenomics-dev/tests/reader_reports/test_presentation_build.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/test_checked_claim_custody.py",
        "packages/bijux-pollenomics-dev/tests/reader_reports/deck_exports/test_current_build.py",
    ):
        assert tests in command
    assert "--basetemp=artifacts/checked-claim-tests" in command
