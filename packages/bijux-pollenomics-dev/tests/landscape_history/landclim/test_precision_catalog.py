"""Detect source and membership drift in the bounded precision catalog."""

from collections.abc import Iterator
import json
from pathlib import Path
import re

import pytest

from bijux_pollenomics_dev.landscape_history.landclim import precision_catalog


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
    assert len(declared) == 26
    assert result["coverage"]["declared_numerical_result_classes"] == len(declared)
    assert (
        result["coverage"]["indexed_numerical_result_classes"]
        == len(result["indexed_results"])
        == 16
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
