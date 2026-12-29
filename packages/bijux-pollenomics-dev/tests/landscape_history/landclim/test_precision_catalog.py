"""Detect source and membership drift in the bounded precision catalog."""

from collections.abc import Iterator
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import precision_catalog


@pytest.mark.parametrize("mutation", ("new_link", "target_edit", "removed_link"))
def test_cli_rejects_stale_catalog_for_reader_changes(
    tmp_path: Path, mutation: str
) -> None:
    """Exercise the maintained module CLI against tracked reader mutations."""
    root = Path(__file__).resolve().parents[5]
    catalog = Path("reports/science/swedish-landscape-results/precision-inventory.json")
    original = json.loads((root / catalog).read_bytes())
    for prefix in (
        "packages/bijux-pollenomics-dev/src",
        "packages/bijux-pollenomics/src",
    ):
        shutil.copytree(root / prefix, tmp_path / prefix)
    for relative in (*original["source_sha256"], str(catalog)):
        source = root / relative
        destination = tmp_path / relative
        if destination.exists():
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)

    # This ordinary tracked reader is not covered until the parent links to it.
    extra = Path("docs/report/precision-contract-example/README.md")
    (tmp_path / extra).parent.mkdir(parents=True)
    (tmp_path / extra).write_text("# Unreviewed source account\n")
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "add", "--", "docs/report", "reports/science"],
        check=True,
    )
    env = os.environ.copy()
    env["PYTHONPATH"] = os.pathsep.join(
        str(tmp_path / path)
        for path in (
            "packages/bijux-pollenomics-dev/src",
            "packages/bijux-pollenomics/src",
        )
    )
    env["PYTHONDONTWRITEBYTECODE"] = "1"

    def invoke(output: Path, *, verify: bool) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [
                sys.executable,
                "-m",
                "bijux_pollenomics_dev.landscape_history.landclim.precision_catalog",
                "--repository",
                str(tmp_path),
                "--output",
                str(output),
                *(["--verify"] if verify else []),
            ],
            env=env,
            text=True,
            capture_output=True,
            check=False,
        )

    retained = tmp_path / catalog
    initial = invoke(retained, verify=True)
    assert initial.returncode == 0, initial.stderr
    pollen = tmp_path / precision_catalog.POLLEN_INDEX
    body = pollen.read_text()
    link = "[Swedish depositional context inventory](swedish-depositional-context/README.md)"
    assert body.count(link) == 1
    target = (
        tmp_path
        / "docs/report/pollen-reconstruction/swedish-depositional-context/README.md"
    )
    if mutation == "new_link":
        pollen.write_text(
            body.replace(
                link,
                link
                + "\n\n[Unreviewed account](../precision-contract-example/README.md)",
            )
        )
    elif mutation == "target_edit":
        target.write_text(target.read_text() + "\nA source account changed.\n")
    else:
        pollen.write_text(body.replace(link, "Swedish depositional context inventory"))
    stale = invoke(retained, verify=True)
    assert stale.returncode != 0
    assert "Retained precision catalog differs from sources" in stale.stderr
    reviewed = tmp_path / "artifacts/reviewed-precision-inventory.json"
    generated = invoke(reviewed, verify=False)
    assert generated.returncode == 0, generated.stderr
    account = json.loads(reviewed.read_bytes())
    assert not account["coverage"]["uncovered_pollen_parent_targets"]
    assert (
        account["source_sha256"][str(precision_catalog.INDEX)]
        == original["source_sha256"][str(precision_catalog.INDEX)]
    )
    parent_path = str(precision_catalog.POLLEN_INDEX)
    target_path = target.relative_to(tmp_path).as_posix()
    if mutation == "target_edit":
        assert (
            account["source_sha256"][parent_path]
            == original["source_sha256"][parent_path]
        )
        assert (
            account["source_sha256"][target_path]
            != original["source_sha256"][target_path]
        )
    else:
        assert (
            account["source_sha256"][parent_path]
            != original["source_sha256"][parent_path]
        )
        expected_delta = 1 if mutation == "new_link" else -1
        assert (
            account["coverage"]["pollen_parent_targets"]
            == original["coverage"]["pollen_parent_targets"] + expected_delta
        )
    if mutation == "new_link":
        added = next(
            row
            for row in account["additional_candidates"]
            if row["entrypoint"] == str(extra)
        )
        assert added["result_class"] is None
        assert added["membership"] == "maintained_pollen_reader_link"
    shutil.copyfile(reviewed, retained)
    verified = invoke(retained, verify=True)
    assert verified.returncode == 0, verified.stderr


def test_catalog_replays_index_and_retains_unreviewed_entries() -> None:
    root = Path(__file__).resolve().parents[5]
    result = precision_catalog.build(root)
    assert len(result["indexed_results"]) == len(precision_catalog.CLASSES)
    assert len({row["entrypoint"] for row in result["indexed_results"]}) == len(
        precision_catalog.CLASSES
    )
    assert (
        sum(
            row["precision_review"] == "component_table_rounding_only"
            for row in result["indexed_results"]
        )
        == 1
    )
    assert result["coverage"]["results_index_targets"] == len(
        precision_catalog.CLASSES
    ) + len(precision_catalog.EVIDENCE_INDEX)
    assert result["coverage"]["indexed_source_evidence_accounts"] == len(
        precision_catalog.EVIDENCE_INDEX
    )
    assert not result["coverage"]["uncovered_pollen_parent_targets"]
    for parent in (precision_catalog.INDEX, precision_catalog.POLLEN_INDEX):
        assert str(parent) in result["source_sha256"]
    for relative, digest in result["source_sha256"].items():
        assert sha256((root / relative).read_bytes()).hexdigest() == digest
    for row in result["additional_candidates"] + result["indexed_evidence_accounts"]:
        assert all(field in row for field in precision_catalog.COMPONENT_FIELDS)
        assert row["total_scientific_error_interval"] is None
    assert all(
        row["result_class"] is None for row in result["indexed_evidence_accounts"]
    )
    assert (
        result["candidate_acceptance_rule"]["unavailable_reference_control"][
            "evaluation_status"
        ]
        == "withheld"
    )
    assert result["numerical_controls"]["three_term_contrast"]["exact_above_margin"]
    assert result == json.loads(
        (
            root / "reports/science/swedish-landscape-results/precision-inventory.json"
        ).read_bytes()
    )


def test_removed_class_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    classes = dict(precision_catalog.CLASSES)
    classes.pop(next(iter(classes)))
    monkeypatch.setattr(precision_catalog, "CLASSES", classes)
    with pytest.raises(ValueError, match="identities changed"):
        precision_catalog.build(root)


def test_source_drift_changes_catalog(monkeypatch: pytest.MonkeyPatch) -> None:
    root = Path(__file__).resolve().parents[5]
    baseline = precision_catalog.build(root)
    digest = precision_catalog._digest

    def changed(path: Path) -> str:
        result = digest(path)
        return (
            "changed"
            if path.name == "README.md" and path.parent.name == "atlas"
            else result
        )

    monkeypatch.setattr(precision_catalog, "_digest", changed)
    assert precision_catalog.build(root) != baseline


def test_new_discovered_entrypoint_changes_catalog(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    baseline = precision_catalog.build(root)
    original_glob = Path.glob
    candidate = root / "reports/science/pollen-reconstruction/bokesjon-pilot/README.md"

    def with_candidate(path: Path, pattern: str) -> Iterator[Path]:
        matches = list(original_glob(path, pattern))
        if pattern == "reports/science/pollen-reconstruction/swedish*/**/README.md":
            matches.append(candidate)
        return iter(matches)

    monkeypatch.setattr(Path, "glob", with_candidate)
    changed = precision_catalog.build(root)
    assert changed != baseline
    assert any(
        row["entrypoint"].endswith("bokesjon-pilot/README.md")
        for row in changed["additional_candidates"]
    )


@pytest.mark.parametrize(
    "name", ("classification", "partition_check", "metric_families", "vegetation")
)
def test_foreign_numerical_dependency_is_refused(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    root = Path(__file__).resolve().parents[5]
    module = getattr(precision_catalog, name)
    monkeypatch.setattr(module, "__file__", str(root / "artifacts/foreign-owner.py"))
    with pytest.raises(ValueError, match="Numerical dependency differs"):
        precision_catalog.build(root)


@pytest.mark.parametrize("name", ("acceptance_error", "precision_controls"))
def test_same_directory_wrong_control_owner_is_refused(
    monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    root = Path(__file__).resolve().parents[5]
    module = getattr(precision_catalog, name)
    monkeypatch.setattr(
        module,
        "__file__",
        str(Path(precision_catalog.__file__).with_name("classification.py")),
    )
    with pytest.raises(ValueError, match="Precision control owner differs"):
        precision_catalog.build(root)


def test_every_declared_class_has_source_qualified_units_and_components() -> None:
    root = Path(__file__).resolve().parents[5]
    result = precision_catalog.build(root)
    declared = result["indexed_results"] + [
        row
        for row in result["additional_candidates"]
        if row["result_class"] is not None
    ]
    assert len(declared) == 27
    assert result["coverage"]["declared_numerical_result_classes"] == len(declared)
    assert (
        result["coverage"]["indexed_numerical_result_classes"]
        == len(result["indexed_results"])
        == 17
    )
    for row in declared:
        assert row["units"]
        assert row["precision_sources"][0]["path"] == row["entrypoint"]
        assert all(
            row[field] != "not_yet_assessed"
            for field in precision_catalog.COMPONENT_FIELDS
        )
        assert all(
            result["source_sha256"][source["path"]] == source["sha256"]
            for source in row["precision_sources"]
        )
    observed = next(
        row
        for row in declared
        if "/swedish-observed-site-profiles/" in row["entrypoint"]
    )
    assert "literal native measurement units" in observed["units"]
    assert "no terrestrial percentage" in observed["numerical_approximation"]
    assert "exact finite possibilities" in observed["numerical_approximation"]
    open_land = next(
        row
        for row in result["indexed_results"]
        if row["entrypoint"]
        == "reports/science/swedish-landscape-history/open-land-definitions/README.md"
    )
    assert "percentage cover" in open_land["units"]
    assert "percentage-point changes" in open_land["units"]
    assert "rounded" in open_land["rounding"]
    assert "no total error bound" in open_land["numerical_approximation"]
    assert "uncertainty are unavailable" in open_land["scientific_uncertainty"]
    assert open_land["total_scientific_error_interval"] is None


def test_cross_source_comparison_retains_distinct_units_and_refusal() -> None:
    root = Path(__file__).resolve().parents[5]
    result = precision_catalog.build(root)
    comparison = next(
        row
        for row in result["indexed_results"]
        if "/land-use-comparison/" in row["entrypoint"]
    )
    assert "LandClim modeled cover percent" in comparison["units"]
    assert "KK10 unit land-use fractions" in comparison["units"]
    assert "HYDE numerical comparison unavailable" in comparison["units"]


def test_current_swedish_pollen_readers_are_linked_from_results_index() -> None:
    root = Path(__file__).resolve().parents[5]
    parent = root / precision_catalog.POLLEN_INDEX
    body = parent.read_text().split("<!-- scientific-account-route:begin -->", 1)[0]
    targets = {
        relative
        for target in re.findall(r"\[[^]]+\]\(([^)]+)\)", body)
        if "swedish-" in target
        and (relative := precision_catalog._reader_target(root, parent.parent, target))
        is not None
    }
    result = precision_catalog.build(root)
    indexed = {
        row["entrypoint"]
        for row in result["indexed_results"] + result["indexed_evidence_accounts"]
    }
    assert targets <= indexed


def test_early_site_plates_remain_indexed_evidence_without_numerical_class() -> None:
    root = Path(__file__).resolve().parents[5]
    result = precision_catalog.build(root)
    path = "docs/report/pollen-reconstruction/swedish-site-plates/README.md"
    matches = [
        row for row in result["indexed_evidence_accounts"] if row["entrypoint"] == path
    ]
    assert len(matches) == 1
    assert matches[0]["result_class"] is None
    assert (
        matches[0]["precision_review"]
        == "evidence_reader_not_a_new_modeled_result_class"
    )
    assert "no approved chronology" in matches[0]["evidence_scope"]
    assert all(row["entrypoint"] != path for row in result["indexed_results"])


def test_reporting_observability_is_evidence_with_an_open_prerequisite() -> None:
    root = Path(__file__).resolve().parents[5]
    result = precision_catalog.build(root)
    path = "docs/report/source-relations/neotoma/cereal-observability/README.md"
    matches = [
        row for row in result["indexed_evidence_accounts"] if row["entrypoint"] == path
    ]
    assert len(matches) == 1 and matches[0]["result_class"] is None
    assert "prerequisite" in matches[0]["evidence_scope"]
    assert result["coverage"]["declared_numerical_result_classes"] == 27
