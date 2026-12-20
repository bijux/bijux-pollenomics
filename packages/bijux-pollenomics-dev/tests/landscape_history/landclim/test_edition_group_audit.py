"""Release-specific category and native-label calibration controls."""

from __future__ import annotations

from copy import deepcopy
from fractions import Fraction
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.edition_correspondence import (
    inspect,
)
from bijux_pollenomics_dev.landscape_history.landclim.edition_group_audit import (
    ARCHIVE,
    CERTIFICATE_SHA256,
    GROUP_REPORT,
    evergreen_members,
    grouped_rows,
    monotone_calibration,
)

ROOT = Path(__file__).resolve().parents[5]


def _record(cell: str, first: float, second: float) -> dict[str, Any]:
    return {
        "physical_cell": cell,
        "window": "2700-3200 BP",
        "status": "paired",
        "landclim_i": {"status": "eligible", "mean": first},
        "landclim_ii": {"status": "eligible", "mean": second},
    }


def test_grouping_requires_exact_recorded_release_and_certificate() -> None:
    report = json.loads((ROOT / GROUP_REPORT).read_bytes())
    digest = report["source_sha256"]
    members = evergreen_members(report, digest)
    assert len(members) == 9 and members.count("Juniperus") == 1
    for key, value in (
        ("dataset_doi", "10.1594/PANGAEA.897303"),
        ("source_path", "other.zip"),
        ("source_sha256", "0" * 64),
        ("grouping_equal_across_windows", False),
    ):
        changed = deepcopy(report)
        changed[key] = value
        with pytest.raises(ValueError, match="source or certificate"):
            evergreen_members(changed, digest)
    changed = deepcopy(report)
    changed["certificate_product"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="source or certificate"):
        evergreen_members(changed, digest)
    assert report["source_path"] == ARCHIVE
    assert report["certificate_product"]["sha256"] == CERTIFICATE_SHA256


def test_grouped_reader_preserves_units_and_conditional_juniperus_alternative() -> None:
    row = _record("cell", 0.4, 40.0)
    first = {
        ("cell", row["window"]): {
            "evergreen": 0.3,
            "tse": 0.04,
            "evergreen_se": 0.02,
            "tse_se": 0.01,
        }
    }
    second = {
        ("cell", row["window"]): {
            "mean": {"ET": 30.0, "Picea": 25.0, "Juniperus": 5.0},
            "se": {"ET": 2.0, "Picea": 1.0, "Juniperus": 0.5},
        }
    }
    result = grouped_rows([row], first, second, ("Picea", "Juniperus"))[0]
    assert result["landclim_i"]["mean"] == 0.3
    assert result["landclim_i"]["unit"] == "proportion_of_grid_cell"
    assert result["landclim_i"]["native_tse_mean"] == 0.04
    assert result["landclim_ii"]["unit"] == "percentage_cover"
    assert result["landclim_ii"]["mean"] == 30.0
    assert result["landclim_ii"]["without_juniperus_mean"] == 25.0
    assert result["landclim_ii"]["standard_error"] == 2.0
    assert result["landclim_ii"]["without_juniperus_standard_error"] is None
    assert result["cross_edition_difference_pp"] is None
    assert result["cross_edition_status"] == "not_admitted"
    changed = deepcopy(second)
    del changed[("cell", row["window"])]["mean"]["Juniperus"]
    partial = grouped_rows([row], first, changed, ("Picea", "Juniperus"))[0][
        "landclim_ii"
    ]
    assert partial["status"] == "eligible"
    assert partial["group_mean_status"] == "unavailable"
    assert partial["missing_constituents"] == ["Juniperus"]
    assert partial["represented_components"]["Picea"] == 25.0
    assert partial["without_juniperus_mean"] is None
    changed = deepcopy(second)
    changed[("cell", row["window"])]["mean"]["ET"] = 31.0
    with pytest.raises(ValueError, match="differs from represented source"):
        grouped_rows([row], first, changed, ("Picea", "Juniperus"))
    changed = deepcopy(second)
    del changed[("cell", row["window"])]["se"]["Juniperus"]
    partial_error = grouped_rows([row], first, changed, ("Picea", "Juniperus"))[0][
        "landclim_ii"
    ]
    assert partial_error["group_mean_status"] == "available"
    assert partial_error["group_standard_error_status"] == "unavailable"
    assert partial_error["without_juniperus_mean"] == 25.0
    assert partial_error["missing_standard_error_constituents"] == ["Juniperus"]
    changed = deepcopy(second)
    changed[("cell", row["window"])]["se"]["Juniperus"] = -0.5
    with pytest.raises(ValueError, match="standard error"):
        grouped_rows([row], first, changed, ("Picea", "Juniperus"))
    with pytest.raises(ValueError, match="population differs"):
        grouped_rows([row], {}, second, ("Picea", "Juniperus"))


def test_missing_and_invalid_group_values_do_not_become_zeros() -> None:
    row = _record("cell", 0.4, 40.0)
    row["landclim_ii"]["status"] = "no_data"
    first = {
        ("cell", row["window"]): {
            "evergreen": 0.3,
            "tse": None,
            "evergreen_se": 0.02,
            "tse_se": None,
        }
    }
    second = {
        ("cell", row["window"]): {
            "mean": {"ET": None, "Picea": 0.0},
            "se": {"ET": None, "Picea": 0.0},
        }
    }
    result = grouped_rows([row], first, second, ("Picea", "Juniperus"))[0]
    assert result["landclim_i"]["native_tse_mean"] is None
    assert result["landclim_i"]["tse_availability"] == "missing_or_nonfinite"
    assert result["landclim_ii"]["missing_constituents"] == ["Juniperus"]
    assert result["landclim_ii"]["missing_standard_error_constituents"] == ["Juniperus"]
    assert result["landclim_ii"]["represented_components"] == {
        "Picea": 0.0,
        "Juniperus": None,
    }
    assert result["landclim_ii"]["without_juniperus_mean"] is None


def test_monotone_bound_is_sharp_for_inversions_and_ties() -> None:
    rows = [_record("a", 0.1, 8.0), _record("b", 0.2, 2.0)]
    result = monotone_calibration(rows, ["a", "b"], "2700-3200 BP")
    assert Fraction(result["maximum_error_pp_exact"]) == 3
    assert [Fraction(x["fitted_pp"]) for x in result["witness"]] == [5, 5]
    assert monotone_calibration(rows[::-1], ["b", "a"], "2700-3200 BP") == result
    tied = [_record("a", 0.1, 2.0), _record("b", 0.1, 8.0)]
    assert (
        Fraction(
            monotone_calibration(tied, ["a", "b"], "2700-3200 BP")[
                "maximum_error_pp_exact"
            ]
        )
        == 3
    )
    assert (
        monotone_calibration([], [], "2700-3200 BP")["status"]
        == "unavailable_empty_cohort"
    )
    with pytest.raises(ValueError, match="repeats"):
        monotone_calibration(rows, ["a", "a"], "2700-3200 BP")
    with pytest.raises(ValueError, match="not paired"):
        monotone_calibration([rows[0], rows[0]], ["a", "b"], "2700-3200 BP")


def test_actual_edition_reader_retains_scope_and_grouped_witness() -> None:
    report = inspect(ROOT)
    rows = report["grouped_candidates"]["rows"]
    assert len(rows) == len(report["rows"]) == 135
    assert all(
        row["cross_edition_difference_pp"] is None
        and row["cross_edition_status"] == "not_admitted"
        for row in rows
    )
    pair = next(
        row
        for row in rows
        if row["landclim_i"] is not None
        and row["landclim_ii"] is not None
        and row["landclim_ii"]["status"] == "eligible"
    )
    assert pair["landclim_i"]["release"] == "PANGAEA.897303"
    second = pair["landclim_ii"]
    assert second["release"] == "PANGAEA.937075"
    assert second["without_juniperus_mean"] == pytest.approx(
        sum(v for k, v in second["represented_components"].items() if k != "Juniperus")
    )
    calibration = report["native_label_monotone_calibration"]
    assert calibration["count"] == 19
    assert calibration["maximum_error_pp"] == pytest.approx(11.65192906832279)


def test_transient_grouping_substitution_is_refused_before_parse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = Path.read_bytes
    target = ROOT / GROUP_REPORT
    count = 0

    def substituted(path: Path) -> bytes:
        nonlocal count
        body = original(path)
        if path == target:
            count += 1
            if count == 2:
                return body.replace(b'"name": "ET"', b'"name": "XX"')
        return body

    monkeypatch.setattr(Path, "read_bytes", substituted)
    with pytest.raises(ValueError, match="grouping bytes differ"):
        inspect(ROOT)
    assert count == 2
