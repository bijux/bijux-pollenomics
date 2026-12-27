"""Verify retained source boundaries and explicit ancestry refusals."""

import csv
import json
from pathlib import Path
import shutil
import tempfile
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.open_land import authority
from bijux_pollenomics_dev.source_completion.land_use.ancestry import (
    account,
    controls,
)
from bijux_pollenomics_dev.source_completion.land_use.ancestry import (
    graph as lineage,
)


def test_actual_source_windows_and_comparisons() -> None:
    root = Path(__file__).resolve().parents[6]
    review = account.review(root)
    retained = (
        root
        / "reports/science/pollen-reconstruction/swedish-land-use-lineage/account.json"
    )
    assert review == json.loads(retained.read_bytes())
    assert (
        retained.read_text(encoding="utf-8")
        == json.dumps(review, indent=2, sort_keys=True) + "\n"
    )
    windows = review["openland_windows"]
    assert len(windows) == 25
    assert all(
        row["place_support"] and row["time_support"] for row in review["comparisons"]
    )
    assert "land-use comparison" in review["result_boundary"]
    for name in ("shared_population", "archaeological_reuse"):
        assert (
            review["synthetic_controls"]["source_reuse"][name]["independent_validation"]
            == "withheld_shared_input"
        )
    ablation = review["conditional_kk10_ablation"]
    assert ablation["status"] == "withheld"
    assert ablation["with_and_without_covariate_run"] == "not_performed"
    assert len(ablation["missing"]) == 4
    assert windows[0]["younger_bp"] == 0 and windows[0]["older_bp"] == 100
    assert all(row["native_kk10_edition_per_slice"] == "unresolved" for row in windows)
    assert all(row["member_use"] == "private_source_review_only" for row in windows)
    comparisons = {(row["left"], row["right"]): row for row in review["comparisons"]}
    assert (
        comparisons[("openland_2022", "paper_standard_kk10")]["lineage_decision"]
        == "dependent"
    )
    assert (
        comparisons[("openland_2022", "paper_standard_kk10")]["independent_validation"]
        == "withheld_shared_input"
    )
    assert (
        comparisons[("openland_2022", "landclim_937075")]["lineage_decision"]
        == "unresolved"
    )
    assert (
        comparisons[("local_native_kk10", "hyde_retained")]["lineage_decision"]
        == "unresolved"
    )
    assert (
        comparisons[("hyde_retained", "uppakra_archaeological_article")][
            "lineage_decision"
        ]
        == "unresolved"
    )


def test_duplicate_member_and_mixed_checkout_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[6]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix="lineage-input-", dir=artifacts
    ) as directory:
        clone = Path(directory)
        paths = (
            account.INTAKE / "report.json",
            account.INTAKE / "members.csv",
            account.INTAKE / "doi-lineage.json",
            account.HYDE,
            account.NATIVE_KK10,
            account.LANDCLIM,
            account.ARCHAEOLOGY,
            account.POLLEN_MODEL_RESULT,
            account.POLLEN_MODEL_OWNER,
            account.OPENLAND_INTAKE_OWNER,
            account.AUTHORITY,
            account.LINEAGE_OWNER,
            account.CONTROLS_OWNER,
            account.ACCOUNT_OWNER,
        )
        for path in paths:
            destination = clone / path
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(root / path, destination)
        with pytest.raises(ValueError, match="Loaded source owner"):
            account.review(clone)
        monkeypatch.setattr(authority, "__file__", str(clone / account.AUTHORITY))
        monkeypatch.setattr(lineage, "__file__", str(clone / account.LINEAGE_OWNER))
        monkeypatch.setattr(controls, "__file__", str(clone / account.CONTROLS_OWNER))
        monkeypatch.setattr(account, "__file__", str(clone / account.ACCOUNT_OWNER))
        path = clone / account.INTAKE / "members.csv"
        with path.open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        rows.append(
            next(
                row
                for row in rows
                if row["semantic_role"] == "pollen_derived_modeled_cover_slice"
            )
        )
        with path.open("w", newline="", encoding="utf-8") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        with pytest.raises(ValueError, match="member roster"):
            account.review(clone)


def test_member_swap_during_parse_cannot_change_captured_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    paths = (
        account.INTAKE / "report.json",
        account.INTAKE / "members.csv",
        account.INTAKE / "doi-lineage.json",
        account.HYDE,
        account.NATIVE_KK10,
        account.LANDCLIM,
        account.ARCHAEOLOGY,
        account.POLLEN_MODEL_RESULT,
        account.POLLEN_MODEL_OWNER,
        account.OPENLAND_INTAKE_OWNER,
        account.AUTHORITY,
        account.LINEAGE_OWNER,
        account.CONTROLS_OWNER,
        account.ACCOUNT_OWNER,
    )
    for path in paths:
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / path, destination)
    monkeypatch.setattr(authority, "__file__", str(tmp_path / account.AUTHORITY))
    monkeypatch.setattr(lineage, "__file__", str(tmp_path / account.LINEAGE_OWNER))
    monkeypatch.setattr(controls, "__file__", str(tmp_path / account.CONTROLS_OWNER))
    monkeypatch.setattr(account, "__file__", str(tmp_path / account.ACCOUNT_OWNER))
    expected = account.review(tmp_path)
    member = tmp_path / account.INTAKE / "members.csv"
    original = member.read_bytes()
    reader = csv.DictReader

    def swapped(stream: Any, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        member.write_bytes(b"temporarily,different\n1,2\n")
        try:
            return list(reader(stream, *args, **kwargs))
        finally:
            member.write_bytes(original)

    monkeypatch.setattr(csv, "DictReader", swapped)
    assert account.review(tmp_path) == expected
    assert member.read_bytes() == original
