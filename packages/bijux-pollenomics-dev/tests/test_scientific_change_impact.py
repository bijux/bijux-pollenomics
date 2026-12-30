"""Contracts for selection-aware scientific verification."""

from __future__ import annotations

from dataclasses import replace
from fnmatch import fnmatchcase
import hashlib
import json
from pathlib import Path
import re
import subprocess
from zipfile import ZipFile

import pytest
import yaml

from bijux_pollenomics_dev.ci.path_selection import (
    REQUIRED_SURFACE_IDS,
    ChangeImpactContract,
    ContractError,
    Gate,
    _glob_regex,
    load_contract,
    select_changed_paths,
)
from bijux_pollenomics_dev.ci.report_rebuild import configured_owner
from bijux_pollenomics_dev.ci.report_rebuild.qualified_sources import (
    QualifiedReportSources,
)
from bijux_pollenomics_dev.ci.report_rebuild.scheduling import (
    configured_owner_schedule,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
CONTRACT_PATH = REPO_ROOT / "configs" / "ci" / "scientific-change-impact.json"
WORKFLOW_PATH = REPO_ROOT / ".github" / "workflows" / "scientific-verification.yml"
ATLAS_WORKFLOW_PATH = (
    REPO_ROOT / ".github" / "workflows" / "atlas-release-verification.yml"
)
DEPENDABOT_SKIP = "github.event.pull_request.user.login != 'dependabot[bot]'"
PINNED_ACTION = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+@[0-9a-f]{40}$")
DATA_GATES = {
    "science",
    "data",
    "rebuild",
    "provenance",
    "doc-counts",
    "map",
}


def _contract() -> ChangeImpactContract:
    return load_contract(CONTRACT_PATH)


@pytest.mark.parametrize(
    ("surface_id", "changed_path"),
    [
        ("raw-data-and-receipts", "data/sead/raw/receipts/sites.json"),
        (
            "normalized-derived-and-review-data",
            "data/neotoma/normalized/sites.json",
        ),
        ("governed-data", "data/collection_summary.json"),
        (
            "source-adapters-and-normalizers",
            "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/collection.py",
        ),
        (
            "temporal-and-spatial-core",
            "packages/bijux-pollenomics/src/bijux_pollenomics/core/temporal_semantics.py",
        ),
        (
            "taxon-group-role-classification",
            "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/classification/neotoma/accounting.py",
        ),
        (
            "scientific-scenarios-and-configuration",
            "configs/scientific-contracts/propagation-model.v1.yaml",
        ),
        ("country-boundaries-and-scope", "data/boundaries/raw/sweden.geojson"),
        (
            "map-payload-template-and-provider",
            "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/template.py",
        ),
        (
            "evidence-contracts-and-manifests",
            "configs/release_evidence_policy.json",
        ),
        ("documentation-counts-and-claims", "docs/public/pollenomics/index.md"),
        (
            "ci-change-impact-contract",
            ".github/workflows/scientific-verification.yml",
        ),
    ],
)
def test_every_governed_surface_selects_its_declared_gates(
    surface_id: str, changed_path: str
) -> None:
    contract = _contract()
    result = select_changed_paths(contract, [changed_path])
    surface = next(item for item in contract.surfaces if item.surface_id == surface_id)

    assert surface_id in result.matched_surfaces
    assert set(surface.gates) <= set(result.selected_gates)


def test_contract_contains_every_required_repository_surface() -> None:
    contract = _contract()

    assert {surface.surface_id for surface in contract.surfaces} >= REQUIRED_SURFACE_IDS


def test_required_patterns_select_maintained_repository_paths() -> None:
    # New optional surfaces can qualify their exceptions here with an owner and rationale.
    optional_patterns: dict[tuple[str, str], str] = {}
    tracked = (
        subprocess.run(
            ["git", "ls-files", "-z"], cwd=REPO_ROOT, check=True, capture_output=True
        )
        .stdout.decode("utf-8")
        .rstrip("\0")
        .split("\0")
    )
    contract = _contract()
    configured = {
        (surface.surface_id, pattern)
        for surface in contract.surfaces
        for pattern in surface.paths
    }
    assert optional_patterns.keys() <= configured
    unmatched = set()
    for surface_id, pattern in configured:
        match = _glob_regex(pattern).fullmatch
        if not any(match(path) for path in tracked):
            unmatched.add((surface_id, pattern))
    assert unmatched <= optional_patterns.keys()


@pytest.mark.parametrize(
    ("path", "surface"),
    [
        (
            "configs/scientific-contracts/ecological-classification.v1.yaml",
            "scientific-scenarios-and-configuration",
        ),
        (
            "configs/scientific-contracts/propagation-model.v1.yaml",
            "scientific-scenarios-and-configuration",
        ),
        (
            "configs/scientific-contracts/map-visual-profile.v1.yaml",
            "scientific-scenarios-and-configuration",
        ),
        (
            "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/classification/events/admission.py",
            "taxon-group-role-classification",
        ),
    ],
)
def test_scientific_contract_edits_select_and_attribute_all_required_gates(
    path: str, surface: str
) -> None:
    assert (REPO_ROOT / path).is_file()
    result = select_changed_paths(_contract(), [path])
    assert set(result.selected_gates) == DATA_GATES | {"path-selection"}
    assert surface in result.matched_surfaces
    assert not result.fail_closed


@pytest.mark.parametrize(
    "changed_path",
    [
        "data/collection_summary.json",
        "data/sead/raw/receipts/sites.json",
        "data/neotoma/normalized/sites.json",
    ],
)
def test_data_only_change_selects_every_mandatory_gate(changed_path: str) -> None:
    result = select_changed_paths(_contract(), [changed_path])

    assert set(result.selected_gates) >= DATA_GATES
    assert result.unavailable_gates == ()
    assert not result.fail_closed


def test_scientific_evidence_materializer_selects_every_mandatory_gate() -> None:
    result = select_changed_paths(
        _contract(),
        [
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/scientific_evidence.py"
        ],
    )

    assert "evidence-contracts-and-manifests" in result.matched_surfaces
    assert set(result.selected_gates) >= DATA_GATES
    assert result.unavailable_gates == ()
    assert not result.fail_closed


@pytest.mark.parametrize(
    "changed_paths",
    [
        [],
        ["unclassified/product-surface.txt"],
        ["/absolute/path.json"],
        ["../outside.json"],
        ["data/../outside.json"],
        ["data\\sead\\raw\\sites.json"],
        [" data/sead/raw/sites.json"],
    ],
)
def test_unknown_or_malformed_paths_fail_closed_to_all_declared_gates(
    changed_paths: list[str],
) -> None:
    contract = _contract()
    result = select_changed_paths(contract, changed_paths)

    assert result.fail_closed
    assert result.available_gates == contract.available_gate_ids
    assert result.unavailable_gates == ()


def test_manual_full_selection_contains_only_executable_premerge_gates() -> None:
    result = select_changed_paths(_contract(), [], select_all=True)

    assert result.unavailable_gates == ()
    assert set(result.available_gates) == set(_contract().gate_order)
    assert not result.fail_closed


def test_result_is_deterministic_and_binds_contract_digest() -> None:
    first = select_changed_paths(
        _contract(), ["data/sead/raw/sites.json", "docs/public/pollenomics/index.md"]
    )
    second = select_changed_paths(
        _contract(), ["docs/public/pollenomics/index.md", "data/sead/raw/sites.json"]
    )

    assert first.as_dict() == second.as_dict()
    assert re.fullmatch(r"[0-9a-f]{64}", first.contract_digest)


def test_workflow_has_no_path_filter_and_uses_selector_as_authority() -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    events = workflow["on"]

    assert set(events) == {"workflow_dispatch"}
    assert set(events["workflow_dispatch"]["inputs"]) == {"base_sha"}
    select_step = next(
        step
        for step in workflow["jobs"]["impact"]["steps"]
        if step.get("id") == "select"
    )
    assert "bijux_pollenomics_dev.ci.path_selection" in select_step["run"]
    assert "scientific-change-impact.json" in select_step["run"]
    assert set(workflow["jobs"]["gates"]["strategy"]["matrix"]["gate"]) == {
        "path-selection",
        "science",
        "data",
        "provenance",
        "map",
    }
    assert workflow["jobs"]["doc-counts"]["name"] == "scientific / doc-counts"
    assert workflow["jobs"]["rebuild-verify"]["name"] == "scientific / rebuild"
    assert set(workflow["jobs"]["doc-counts"]["needs"]) == {
        "impact",
        "doc-count-plan",
        "doc-count-shards",
    }
    assert set(workflow["jobs"]["rebuild-verify"]["needs"]) == {
        "impact",
        "rebuild-plan",
        "rebuild-assemble",
    }
    assert "max-parallel" not in workflow["jobs"]["gates"]["strategy"]
    run_step = next(
        step
        for step in workflow["jobs"]["gates"]["steps"]
        if step.get("name") == "Run selected gate"
    )
    assert "needs.impact.outputs.available_gates" in run_step["if"]


def test_workflow_preserves_both_rename_endpoints_and_push_endpoint_diffs() -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    resolve_step = next(
        step
        for step in workflow["jobs"]["impact"]["steps"]
        if step.get("id") == "changes"
    )
    script = resolve_step["run"]

    assert script.count("--no-renames") == 5
    assert '"${PUSH_BEFORE_SHA}" "${CANDIDATE_SHA}"' in script
    assert '"${PUSH_BEFORE_SHA}...${CANDIDATE_SHA}"' not in script


def test_workflow_pr_jobs_skip_dependabot_before_runner_allocation() -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )

    for job in workflow["jobs"].values():
        assert DEPENDABOT_SKIP in job.get("if", "")


def test_workflow_actions_are_immutable_and_final_signal_depends_on_all_postures() -> (
    None
):
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    action_references = [
        step["uses"]
        for job in workflow["jobs"].values()
        for step in job.get("steps", [])
        if "uses" in step and not step["uses"].startswith("./")
    ]

    assert action_references
    assert all(PINNED_ACTION.fullmatch(reference) for reference in action_references)
    assert set(workflow["jobs"]["final"]["needs"]) == {
        "impact",
        "gates",
        "doc-counts",
        "rebuild-verify",
        "unavailable",
    }
    final_script = workflow["jobs"]["final"]["steps"][0]["run"]
    assert "HAS_UNAVAILABLE" in final_script
    assert "DOC_COUNTS_RESULT" in final_script
    assert "REBUILD_RESULT" in final_script
    assert "exit 1" in final_script


def test_contract_is_canonical_json() -> None:
    document = json.loads(CONTRACT_PATH.read_text(encoding="utf-8"))

    assert document["schema_version"] == "scientific-change-impact.v1"
    assert document["unknown_path_policy"] == "all_declared_gates"
    assert "browser" not in document["gates"]
    assert "deployed-smoke" not in document["gates"]


def test_atlas_workflow_separates_manual_source_and_deployed_verification() -> None:
    workflow = yaml.load(
        ATLAS_WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    events = workflow["on"]
    jobs = workflow["jobs"]

    assert set(events) == {"workflow_dispatch"}
    scope = events["workflow_dispatch"]["inputs"]["verification_scope"]
    assert scope["type"] == "choice"
    assert scope["default"] == "source"
    assert scope["options"] == ["source", "deployed"]
    assert scope["required"] == "true"
    browser_job = jobs["browser"]
    smoke_job = jobs["deployed-smoke"]
    assert browser_job["if"] == "${{ inputs.verification_scope == 'source' }}"
    assert smoke_job["if"] == "${{ inputs.verification_scope == 'deployed' }}"
    assert workflow["permissions"] == {"contents": "read"}

    browser_script = "\n".join(step.get("run", "") for step in browser_job["steps"])
    assert "repository_head" in browser_script
    assert "repository_tree" in browser_script
    assert "atlas_output_commit" in browser_script
    assert "nordic-source-chronology-v1" in browser_script
    assert "packages/bijux-pollenomics/src" in browser_script
    assert "uv sync --frozen --group dev --python python3" in browser_script
    assert "artifacts/root/check-venv/bin/python" in browser_script
    assert "bijux_pollenomics_dev.ci.atlas_browser.runner" in browser_script

    smoke_script = "\n".join(step.get("run", "") for step in smoke_job["steps"])
    assert "DEPLOYED_CANDIDATE_SHA" in smoke_script
    assert smoke_job["steps"][0]["with"]["ref"] == "${{ github.sha }}"
    smoke_step = next(
        step
        for step in smoke_job["steps"]
        if "DEPLOYED_CANDIDATE_SHA" in step.get("env", {})
    )
    assert smoke_step["env"]["DEPLOYED_CANDIDATE_SHA"] == "${{ github.sha }}"
    assert "nordic_map.html" in smoke_script
    assert "nordic_map_assets.json" in smoke_script
    assert "publication-manifest.json" in smoke_script
    assert "deployed bytes differ from candidate" in smoke_script

    action_references = [
        step["uses"]
        for job in jobs.values()
        for step in job.get("steps", [])
        if "uses" in step
    ]
    assert action_references
    assert all(PINNED_ACTION.fullmatch(reference) for reference in action_references)


def test_scientific_verification_requires_explicit_manual_dispatch() -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    assert set(workflow["on"]) == {"workflow_dispatch"}
    assert workflow["permissions"] == {"contents": "read"}
    script = next(
        step["run"]
        for step in workflow["jobs"]["impact"]["steps"]
        if step.get("name") == "Resolve changed paths"
    )
    assert "workflow_dispatch)" in script
    assert 'echo "select_all=true"' in script


SYNTHETIC_SCHEDULING_SCHEMAS = {
    "qualified-report-source-bundle.v1",
    "qualified-publisher-report-tables.v1",
    "qualified-pangaea-solsoe-age-table.v1",
    "qualified-pangaea-epd-age-table.v1",
    "qualified-pangaea-abbo-profile.v1",
    "qualified-pangaea-abbo-age-table.v1",
    "qualified-author-snapshot.v1",
    "qualified-landclim-two-grid-packet.v1",
    "qualified-neotoma-publication-link.v1",
    "qualified-rootsi-bokesjon-workbook.v1",
    "qualified-rootsi-native-workbook.v1",
    "qualified-swedish-literal-pair-counting-capture.v1",
    "qualified-raa-native-geopackage.v1",
}


def synthetic_scheduling_sources(
    repository: Path, source_root: Path, descriptor_path: Path
) -> QualifiedReportSources:
    assert repository == REPO_ROOT
    descriptor_file = repository / descriptor_path
    descriptor = json.loads(descriptor_file.read_text())
    inputs = {descriptor_path.as_posix(): descriptor_file}
    schema = descriptor["schema_version"]
    assert schema in SYNTHETIC_SCHEDULING_SCHEMAS, (
        f"Unreviewed synthetic source schema: {schema}"
    )
    if schema == "qualified-rootsi-native-workbook.v1":
        base_path = Path(descriptor["base_descriptor"])
        assert base_path == Path(
            "configs/ci/qualified-report-sources/rootsi-bokesjon-workbook.json"
        )
        base_file = repository / base_path
        base = json.loads(base_file.read_text())
        assert base["schema_version"] == "qualified-rootsi-bokesjon-workbook.v1"
        assert base["source_id"] == "landclim/rootsi-workbooks"
        assert descriptor["workbook"]["path"] in {
            "rootsi/ABB.xls",
            "rootsi/BUS.xls",
        }
        inputs[base_path.as_posix()] = base_file
        identity = base["source_id"]
    else:
        identity = descriptor["source_id"]
    if schema == "qualified-pangaea-abbo-age-table.v1":
        assert identity == "epd/pangaea"
        assert descriptor["scientific_admission"] is False
        assert descriptor["capture_custody"] == "not_established"
        assert descriptor["doi"] == "10.1594/PANGAEA.740080"
        assert descriptor["license"] == "CC-BY-NC-3.0"
        assert descriptor["table"] == {
            "path": "abbo-age-determination-pangaea-740080.tsv",
            "sha256": "9717f1600c62659a33a4901da16c6b5fc3dac7cc47f8c005e54909568929704d",
            "size": 2977,
        }
    if schema in {
        "qualified-swedish-literal-pair-counting-capture.v1",
        "qualified-raa-native-geopackage.v1",
    }:
        reviewed_descriptor_sha256 = {
            "qualified-swedish-literal-pair-counting-capture.v1": "ce732135ba63a7977521557983caf9e6c7de79d553422f3913cb9d6b866a1a6b",
            "qualified-raa-native-geopackage.v1": "139571ef19897d135b480aec77fd0151887165d01553024c590b86f1e213db4d",
        }
        assert (
            hashlib.sha256(descriptor_file.read_bytes()).hexdigest()
            == (reviewed_descriptor_sha256[schema])
        )
    directory = source_root / identity
    directory.mkdir(parents=True, exist_ok=True)
    if schema in {
        "qualified-report-source-bundle.v1",
        "qualified-publisher-report-tables.v1",
    }:
        packets = [(identity, Path(), [descriptor["custody"], *descriptor["files"]])]
    elif schema in {
        "qualified-pangaea-solsoe-age-table.v1",
        "qualified-pangaea-epd-age-table.v1",
        "qualified-pangaea-abbo-profile.v1",
        "qualified-pangaea-abbo-age-table.v1",
    }:
        packets = [(identity, Path(), [descriptor["table"]])]
    elif schema == "qualified-rootsi-bokesjon-workbook.v1":
        packets = [(identity, Path(), [descriptor["manifest"], descriptor["workbook"]])]
    elif schema == "qualified-rootsi-native-workbook.v1":
        packets = [
            (
                identity,
                Path(),
                [base["manifest"], base["workbook"], descriptor["workbook"]],
            )
        ]
    elif schema in {
        "qualified-swedish-literal-pair-counting-capture.v1",
        "qualified-raa-native-geopackage.v1",
    }:
        packets = [(identity, Path(), descriptor["files"])]
    elif schema == "qualified-author-snapshot.v1":
        packets = [(identity, Path(), [descriptor["manifest"], *descriptor["files"]])]
    elif schema == "qualified-landclim-two-grid-packet.v1":
        author = json.loads((repository / descriptor["author_descriptor"]).read_text())
        packets = [
            (
                author["source_id"],
                Path(),
                [author["manifest"], *author["files"]],
            ),
            (identity, Path(descriptor["run_path"]), descriptor["files"]),
        ]
    elif schema == "qualified-neotoma-publication-link.v1":
        packets = [
            (
                identity,
                Path(),
                [descriptor["capture_manifest"], descriptor["response"]],
            )
        ]
    elif schema == "qualified-pangaea-solsoe-age-table.v1":
        assert descriptor["scientific_admission"] is False
        packets = [(identity, Path(), [descriptor["table"]])]
    elif schema == "qualified-rootsi-bokesjon-workbook.v1":
        assert descriptor["source_rights_status"] == "unapproved_for_analytical_reuse"
        packets = [(identity, Path(), [descriptor["manifest"], descriptor["workbook"]])]
    else:
        raise AssertionError(f"Unreviewed synthetic source schema: {schema}")
    for source_id, prefix, specs in packets:
        for spec in specs:
            path = source_root / source_id / prefix / spec["path"]
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic archive-layout fixture\n", encoding="utf-8")
            inputs[f"external/{source_id}/{prefix / spec['path']}"] = path
    if schema in {
        "qualified-pangaea-solsoe-age-table.v1",
        "qualified-pangaea-epd-age-table.v1",
        "qualified-pangaea-abbo-profile.v1",
        "qualified-pangaea-abbo-age-table.v1",
    }:
        assert set(inputs) == {
            descriptor_path.as_posix(),
            f"external/{identity}/{descriptor['table']['path']}",
        }
    if schema == "qualified-landclim-two-grid-packet.v1":
        assert len(inputs) == 265
    if schema == "qualified-neotoma-publication-link.v1":
        assert set(inputs) == {
            descriptor_path.as_posix(),
            f"external/{identity}/capture-manifest.json",
            f"external/{identity}/responses/dataset-4200-publications.json",
        }
    if schema == "qualified-pangaea-solsoe-age-table.v1":
        assert set(inputs) == {
            descriptor_path.as_posix(),
            f"external/{identity}/solsoe81-age-740759.txt",
        }
    if schema == "qualified-rootsi-bokesjon-workbook.v1":
        assert set(inputs) == {
            descriptor_path.as_posix(),
            f"external/{identity}/manifest.json",
            f"external/{identity}/rootsi/BOKE.xls",
        }
    return QualifiedReportSources(directory, inputs, "a" * 64)


@pytest.fixture(scope="module")
def configured_owner_rows(
    tmp_path_factory: pytest.TempPathFactory,
) -> list[dict[str, str]]:
    """Supply synthetic external inputs for CI identity and archive layout only.

    These tests execute no producer and make no source-custody claim. Real
    external authentication and missing-store refusals have separate tests.
    """
    store = tmp_path_factory.mktemp("configured-owner-schedule") / "source-store"

    # Identity checks share one checked schedule; no test mutates these rows.
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(
            configured_owner,
            "validated_external_report_sources",
            synthetic_scheduling_sources,
        )
        rows = configured_owner_schedule(REPO_ROOT, source_root=store)["owners"]
    assert isinstance(rows, list)
    return rows


def test_report_owner_ci_matrix_matches_configured_execution_contract(
    configured_owner_rows: list[dict[str, str]],
) -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    configured = json.loads(
        (REPO_ROOT / "configs/ci/report-owner-execution.json").read_text()
    )
    owner_job = workflow["jobs"]["rebuild-owners"]
    matrix = owner_job["strategy"]["matrix"]
    assert matrix["owner"] == "${{ fromJSON(needs.rebuild-plan.outputs.owners) }}"
    rows = configured_owner_rows
    assert isinstance(rows, list)
    assert {row["id"] for row in rows} == {
        row["owner_id"] for row in configured["owners"]
    }
    assert set(matrix) == {"owner"}
    assert len({row["id"] for row in rows}) == len(rows)
    assert len({row["artifact"] for row in rows}) == len(rows)
    plan_outputs = workflow["jobs"]["rebuild-plan"]["outputs"]
    assert plan_outputs["owners"] == "${{ steps.plan.outputs.owners }}"
    assert plan_outputs["owner_ids"] == "${{ steps.plan.outputs.owner_ids }}"
    assert set(owner_job["needs"]) == {"impact", "rebuild-plan"}
    assert owner_job["strategy"]["fail-fast"] == "false"
    assert int(owner_job["timeout-minutes"]) == 30
    assert len(rows) == len(configured["owners"]) <= 256
    builds = [
        step
        for step in owner_job["steps"]
        if step.get("run") == "make build-report-rebuild-owner"
    ]
    assert [step["env"]["REBUILD_LANE"] for step in builds] == ["reference", "replay"]
    assert "if" not in builds[0]
    assert builds[1]["if"] == (
        "${{ always() && !cancelled() && steps.verification-environment.outcome == 'success' "
        "&& steps.report-plan.outcome == 'success' }}"
    )
    uploads = [
        step
        for step in owner_job["steps"]
        if step.get("name", "").startswith(
            ("Upload reference owner", "Upload replay owner")
        )
    ]
    assert len(uploads) == 2
    for lane, build, upload in zip(
        ("reference", "replay"), builds, uploads, strict=True
    ):
        assert build["env"]["REBUILD_OWNER_ID"] == "${{ matrix.owner.id }}"
        assert build["env"]["REBUILD_EVIDENCE_ROOT"] == (
            f"artifacts/execution-control/report-rebuild-owner/{lane}/${{{{ matrix.owner.id }}}}"
        )
        assert upload["if"] == "always()"
        assert upload["with"]["if-no-files-found"] == "error"
        assert (
            upload["with"]["name"]
            == f"report-owner-{lane}-${{{{ matrix.owner.artifact }}}}"
        )
        assert (
            upload["with"]["path"]
            == f"artifacts/execution-control/report-rebuild-owner/{lane}"
        )


def test_report_owner_ci_downloads_preserve_exact_nested_identities(
    configured_owner_rows: list[dict[str, str]],
) -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    jobs = workflow["jobs"]
    owners = configured_owner_rows
    assert isinstance(owners, list)
    assembly = jobs["rebuild-assemble"]
    assert "rebuild-owners" in assembly["needs"]
    for job, lanes, target in (
        (assembly, ("${{ matrix.lane }}",), "make assemble-report-rebuild"),
        (
            jobs["rebuild-verify"],
            ("reference", "replay"),
            "make verify-partitioned-report-rebuild",
        ),
    ):
        owner_downloads = [
            step
            for step in job["steps"]
            if step.get("uses", "").startswith("actions/download-artifact")
            and step.get("with", {}).get("pattern", "").startswith("report-owner-")
        ]
        assert len(owner_downloads) == len(lanes)
        for lane, download in zip(lanes, owner_downloads, strict=True):
            settings = download["with"]
            assert "name" not in settings
            assert settings["pattern"] == f"report-owner-{lane}-*"
            assert settings["path"] == (
                f"artifacts/execution-control/report-rebuild-owner-input/{lane}"
            )
            assert settings["merge-multiple"] == "true"
            for owner in owners:
                assert fnmatchcase(
                    f"report-owner-{lane}-{owner['artifact']}", settings["pattern"]
                )
            assert not fnmatchcase(
                f"report-rebuild-{lane}-foundation", settings["pattern"]
            )
        run = next(step for step in job["steps"] if step.get("run") == target)
        assert run["env"]["REBUILD_OWNER_IDS"] == (
            "${{ needs.rebuild-plan.outputs.owner_ids }}"
        )
        if len(lanes) == 1:
            assert (
                run["env"]["REBUILD_OWNER_ARTIFACTS_ROOT"]
                == f"artifacts/execution-control/report-rebuild-owner-input/{lanes[0]}"
            )
        else:
            for lane in lanes:
                assert (
                    run["env"][f"REBUILD_{lane.upper()}_OWNERS_ROOT"]
                    == f"artifacts/execution-control/report-rebuild-owner-input/{lane}"
                )
    partitions = next(
        step
        for step in assembly["steps"]
        if step.get("name") == "Download complete partition set"
    )
    assert partitions["with"]["pattern"] == "report-rebuild-${{ matrix.lane }}-*"
    assert not partitions["with"]["pattern"].startswith("report-owner")


def test_owner_lane_root_archives_keep_duplicate_leaf_names_separate(
    tmp_path: Path,
    configured_owner_rows: list[dict[str, str]],
) -> None:
    workflow = yaml.load(
        WORKFLOW_PATH.read_text(encoding="utf-8"), Loader=yaml.BaseLoader
    )
    owner_job = workflow["jobs"]["rebuild-owners"]
    assert {
        step["with"]["path"]
        for step in owner_job["steps"]
        if step.get("uses", "").startswith("actions/upload-artifact")
    } == {
        "artifacts/execution-control/report-rebuild-owner/reference",
        "artifacts/execution-control/report-rebuild-owner/replay",
    }
    owners = configured_owner_rows
    assert isinstance(owners, list)
    same_leaf = [row for row in owners if row["id"].endswith("/report-products")]
    assert len(same_leaf) >= 2
    selected = same_leaf[:2]
    merged = tmp_path / "downloaded-owner-lane"
    merged.mkdir()
    expected: dict[str, str] = {}
    for index, owner in enumerate(selected):
        identity = owner["id"]
        archive = tmp_path / f"owner-{index}.zip"
        with ZipFile(archive, "w") as bundle:
            bundle.writestr(f"{identity}/manifest.json", identity)
            bundle.writestr(f"{identity}/producer.stderr.log", f"diagnostic {index}")
            bundle.writestr(f"{identity}/output/{index}.json", f'{{"owner": {index}}}')
        with ZipFile(archive) as bundle:
            bundle.extractall(merged)
        expected[identity] = f"diagnostic {index}"
    assert {
        path.relative_to(merged).as_posix() for path in merged.rglob("manifest.json")
    } == {f"{identity}/manifest.json" for identity in expected}
    for identity, diagnostic in expected.items():
        assert (merged / identity / "manifest.json").read_text() == identity
        assert (merged / identity / "producer.stderr.log").read_text() == diagnostic


def test_report_plan_preflights_owner_schedule_before_writing_partition_plan() -> None:
    makefile = (REPO_ROOT / "makes/pollenomics-verification.mk").read_text()
    recipe = makefile.split("plan-report-rebuild: root-check-env", 1)[1].split(
        "\nbuild-report-rebuild-partition:", 1
    )[0]
    assert recipe.count("-m bijux_pollenomics_dev.ci.report_rebuild.scheduling") == 2
    assert recipe.index("--check-only") < recipe.index(
        "-m bijux_pollenomics_dev.ci.report_rebuild plan"
    )
    assert recipe.index(
        "-m bijux_pollenomics_dev.ci.report_rebuild plan"
    ) < recipe.rindex("-m bijux_pollenomics_dev.ci.report_rebuild.scheduling")


def test_unassigned_declared_gate_is_refused_and_manual_all_stays_complete(
    tmp_path: Path,
) -> None:
    """A new gate cannot be silently absent from the surface contract."""
    document = json.loads(CONTRACT_PATH.read_bytes())
    document["gate_order"].append("new-gate")
    document["gates"]["new-gate"] = {"availability": "available", "target": "new"}
    path = tmp_path / "contract.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    with pytest.raises(ContractError, match="no surface"):
        load_contract(path)

    base = _contract()
    manual = replace(
        base,
        gate_order=(*base.gate_order, "new-gate"),
        gates={**base.gates, "new-gate": Gate("new-gate", "available", "new", None)},
    )
    impact = select_changed_paths(manual, [], select_all=True)
    assert impact.selected_gates == manual.gate_order
    assert not impact.fail_closed
    assert (
        select_changed_paths(manual, ["unknown/item"]).selected_gates
        == impact.selected_gates
    )
    assert select_changed_paths(manual, []).selected_gates == impact.selected_gates
    doc = select_changed_paths(base, ["docs/public/pollenomics/index.md"])
    assert "documentation-counts-and-claims" in doc.matched_surfaces
    assert not doc.fail_closed


def test_loaded_contract_gate_mapping_cannot_change_after_digest() -> None:
    contract = _contract()
    before = select_changed_paths(contract, ["docs/report/example.md"])
    with pytest.raises(TypeError):
        contract.gates[contract.gate_order[0]] = Gate("other", "available", "x", None)  # type: ignore[index]
    after = select_changed_paths(contract, ["docs/report/example.md"])
    assert after == before
    assert after.contract_digest == contract.digest


def test_contract_rejects_duplicate_authored_keys(tmp_path: Path) -> None:
    original = CONTRACT_PATH.read_text()
    assert '"schema_version"' in original
    duplicate = original.replace(
        '"schema_version"', '"schema_version": "ignored", "schema_version"', 1
    )
    path = tmp_path / "contract.json"
    path.write_text(duplicate)
    with pytest.raises(ContractError, match="duplicate contract key"):
        load_contract(path)


def test_workflow_selection_and_recorded_science_inventory_cover_core_file(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.provenance.gates import build_product_gate_specification
    from bijux_pollenomics_dev.ci.path_selection import main

    path = "packages/bijux-pollenomics/src/bijux_pollenomics/core/temporal_semantics.py"
    changed = tmp_path / "changed-paths.txt"
    result = tmp_path / "selection.json"
    changed.write_text(path + "\n")
    assert (
        main(
            [
                "--contract",
                str(CONTRACT_PATH),
                "--changed-paths-file",
                str(changed),
                "--output",
                str(result),
            ]
        )
        == 0
    )
    impact = json.loads(result.read_text())
    assert "science" in impact["selected_gates"]
    inventory = build_product_gate_specification(REPO_ROOT, "science")
    assert path in inventory.input_paths
    workflow = yaml.load(WORKFLOW_PATH.read_text(), Loader=yaml.BaseLoader)
    command = next(
        step["run"]
        for step in workflow["jobs"]["impact"]["steps"]
        if step.get("id") == "select"
    )
    assert "--changed-paths-file" in command
    assert "bijux_pollenomics_dev.ci.path_selection" in command


@pytest.mark.parametrize("event", ["pull_request", "workflow_dispatch"])
def test_controlled_workflow_routes_scientific_contract_rename_and_deletion(
    tmp_path: Path, event: str
) -> None:
    """Exercise the authored producer and selector shells against synthetic Git history."""
    import os

    def git(*args: str) -> str:
        return subprocess.run(
            [
                "git",
                "-c",
                "user.name=Fixture",
                "-c",
                "user.email=fixture@example.invalid",
                "-c",
                "commit.gpgsign=false",
                *args,
            ],
            cwd=tmp_path,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    git("init", "-q")
    old = "configs/scientific-contracts/map-visual-profile.v1.yaml"
    renamed = "configs/scientific-contracts/map-visual-profile.v2.yaml"
    removed = "configs/scientific-contracts/ecological-classification.v1.yaml"
    source = tmp_path / old
    source.parent.mkdir(parents=True)
    source.write_text("rename fixture\n")
    (tmp_path / removed).write_text("deletion fixture\n")
    git("add", old, removed)
    git("commit", "-qm", "fixture base")
    base = git("rev-parse", "HEAD")
    git("mv", old, renamed)
    git("rm", removed)
    git("commit", "-qm", "fixture change")
    head = git("rev-parse", "HEAD")
    config = tmp_path / "configs/ci/scientific-change-impact.json"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_bytes(CONTRACT_PATH.read_bytes())
    module = tmp_path / "packages/bijux-pollenomics-dev/src"
    module.parent.mkdir(parents=True)
    module.symlink_to(
        REPO_ROOT / "packages/bijux-pollenomics-dev/src", target_is_directory=True
    )
    workflow = yaml.load(WORKFLOW_PATH.read_text(), Loader=yaml.BaseLoader)
    steps = workflow["jobs"]["impact"]["steps"]
    changes = next(step["run"] for step in steps if step.get("id") == "changes")
    selector = next(step["run"] for step in steps if step.get("id") == "select")
    output = tmp_path / "github-output"
    output.touch()
    env = dict(
        os.environ,
        EVENT_NAME=event,
        MANUAL_BASE_SHA=base,
        CANDIDATE_SHA=head,
        PR_BASE_SHA=base,
        PR_HEAD_SHA=head,
        SELECT_ALL="false",
        GITHUB_OUTPUT=str(output),
    )
    for script in (changes, selector):
        subprocess.run(
            ["bash", "-c", script],
            cwd=tmp_path,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        )
    changed = tmp_path / "artifacts/execution-control/ci/changed-paths.txt"
    assert set(changed.read_text().splitlines()) == {old, renamed, removed}
    impact = json.loads(
        (
            tmp_path / "artifacts/execution-control/ci/path-impact-results.json"
        ).read_text()
    )
    assert not impact["fail_closed"]
    assert "scientific-scenarios-and-configuration" in impact["matched_surfaces"]
    assert set(impact["selected_gates"]) == DATA_GATES | {"path-selection"}
    github_outputs = dict(
        line.split("=", 1) for line in output.read_text().splitlines()
    )
    assert github_outputs["select_all"] == "false"
    assert set(json.loads(github_outputs["available_gates"])) == set(
        impact["selected_gates"]
    )
