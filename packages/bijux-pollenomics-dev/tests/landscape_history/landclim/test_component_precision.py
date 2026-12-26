"""Check coupled display precision without asserting scientific accuracy."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import re

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.component_precision import (
    FIELDS,
    _display,
    calculate,
    joint_rounding,
)


def test_coupled_rounding_has_a_common_exact_witness() -> None:
    """The witness meets all three difference identities and displays."""
    displays = dict(
        zip(
            FIELDS,
            (
                "2.000000",
                "1.000000",
                "0.500000",
                "0.250000",
                "-1.000000",
                "-0.250000",
                "-0.750000",
            ),
            strict=True,
        )
    )
    result = joint_rounding(displays)
    w = {key: Fraction(value) for key, value in result["witness"].items()}
    assert all(_display(value) == displays[key] for key, value in w.items())
    assert w["younger_ol_percent"] - w["older_ol_percent"] == w["ol_change_pp"]
    assert w["younger_al_percent"] - w["older_al_percent"] == w["al_change_pp"]
    assert w["ol_change_pp"] - w["al_change_pp"] == w["noncereal_change_pp"]
    assert result["feasible_residual_range"] == {
        "lower": "-1500001/2000000",
        "lower_inclusive": True,
        "upper": "-1499999/2000000",
        "upper_inclusive": False,
    }


def test_incompatible_paired_changes_are_refused() -> None:
    """Plausible individual displays cannot bypass a contradictory remainder."""
    displays = dict(
        zip(
            FIELDS,
            (
                "2.000000",
                "1.000000",
                "0.500000",
                "0.250000",
                "-1.000000",
                "-0.250000",
                "-0.750003",
            ),
            strict=True,
        )
    )
    with pytest.raises(ValueError, match="jointly incompatible"):
        joint_rounding(displays)


def test_half_ties_and_missing_fields_have_explicit_semantics() -> None:
    """Exact signed half ties follow the declared rule, not binary rounding."""
    assert _display(Fraction(1, 2_000_000)) == "0.000001"
    assert _display(Fraction(-1, 2_000_000)) == "0.000000"
    with pytest.raises(ValueError, match="seven display fields"):
        joint_rounding({})


def test_retained_result_matches_the_published_table_and_limits() -> None:
    """The source-qualified output carries no unsupported model interval."""
    root = Path(__file__).resolve().parents[5]
    result = calculate(root)
    record = (
        root
        / "reports/science/swedish-landscape-history/component-change/precision.json"
    )
    assert result == json.loads(record.read_bytes())
    assert result["rounding"]["display"]["ol_change_pp"] == "-11.315657"
    assert result["rounding"]["display"]["al_change_pp"] == "-3.117853"
    assert result["rounding"]["display"]["noncereal_change_pp"] == "-8.197804"
    assert "unquantified" in result["limitations"]["scientific_model"]
    assert "unquantified" in result["limitations"]["upstream_numerical"]
    assert len(result["source"]["grid_ids"]) == 8


def test_endpoint_and_change_intervals_clip_the_common_range() -> None:
    """One common assignment, rather than independent extrema, limits a remainder."""
    displays = dict(
        zip(
            FIELDS,
            (
                "1.000000",
                "1.000000",
                "0.500000",
                "0.500000",
                "0.000000",
                "0.000000",
                "0.000001",
            ),
            strict=True,
        )
    )
    result = joint_rounding(displays)
    assert result["feasible_residual_range"] == {
        "lower": "1/2000000",
        "lower_inclusive": True,
        "upper": "1/1000000",
        "upper_inclusive": False,
    }


def test_changed_table_is_refused_by_retained_custody(tmp_path: Path) -> None:
    """A rewritten table cannot inherit a receipt or a source-lock identity."""
    root = Path(__file__).resolve().parents[5]
    source = Path("reports/science/swedish-landscape-history/component-change")
    output = tmp_path / source
    output.mkdir(parents=True)
    for name in ("component-change.csv", "receipt.json"):
        (output / name).write_bytes((root / source / name).read_bytes())
    (tmp_path / "reports/source-lock.json").write_bytes(
        (root / "reports/source-lock.json").read_bytes()
    )
    table = output / "component-change.csv"
    table.write_bytes(table.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="source lock"):
        calculate(tmp_path)


def test_impossible_and_ambiguous_physical_cover_are_refused() -> None:
    """The accepted endpoint boxes must preserve nested physical cover."""
    impossible = dict(
        zip(
            FIELDS,
            (
                "1.000000",
                "1.000000",
                "2.000000",
                "2.000000",
                "0.000000",
                "0.000000",
                "0.000000",
            ),
            strict=True,
        )
    )
    with pytest.raises(ValueError, match="guarantee"):
        joint_rounding(impossible)
    ambiguous = dict(
        zip(
            FIELDS,
            (
                "1.000000",
                "1.000000",
                "1.000000",
                "1.000000",
                "0.000000",
                "0.000000",
                "0.000000",
            ),
            strict=True,
        )
    )
    with pytest.raises(ValueError, match="guarantee"):
        joint_rounding(ambiguous)


def test_displayed_summary_and_precision_link_match_record() -> None:
    """Readers see the same three changes that the precision record qualifies."""
    root = Path(__file__).resolve().parents[5]
    folder = root / "reports/science/swedish-landscape-history/component-change"
    summary = (folder / "README.md").read_text(encoding="utf-8")
    record = json.loads((folder / "precision.json").read_bytes())
    assert "[precision record](precision.json)" in summary
    match = re.search(
        r"open land decreases by \*\*(?P<ol>[0-9.]+)\*\*\s+percentage points: cereal cover decreases by \*\*(?P<al>[0-9.]+)\*\* points and the\s+non-cereal remainder by \*\*(?P<residual>[0-9.]+)\*\*",
        summary,
    )
    assert match is not None
    for field, name in (
        ("ol_change_pp", "ol"),
        ("al_change_pp", "al"),
        ("noncereal_change_pp", "residual"),
    ):
        assert record["rounding"]["display"][field] == "-" + match[name]
