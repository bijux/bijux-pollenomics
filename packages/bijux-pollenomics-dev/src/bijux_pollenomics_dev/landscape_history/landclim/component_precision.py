"""Qualify the displayed precision of a retained Swedish component comparison."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
from typing import Any

SOURCE = Path("reports/science/swedish-landscape-history/component-change")
FIELDS = (
    "older_ol_percent",
    "younger_ol_percent",
    "older_al_percent",
    "younger_al_percent",
    "ol_change_pp",
    "al_change_pp",
    "noncereal_change_pp",
)
STEP = Fraction(1, 1_000_000)


def _text(value: Fraction) -> str:
    return str(value)


def _display(value: Fraction) -> str:
    units = (value / STEP + Fraction(1, 2)).__floor__()
    sign = "-" if units < 0 else ""
    absolute = abs(units)
    return f"{sign}{absolute // 1_000_000}.{absolute % 1_000_000:06d}"


def _interval(display: str) -> tuple[Fraction, Fraction]:
    centre = Fraction(display)
    if _display(centre) != display:
        raise ValueError("Expected a canonical six-decimal display")
    return centre - STEP / 2, centre + STEP / 2


def _intersect(*intervals: tuple[Fraction, Fraction]) -> tuple[Fraction, Fraction]:
    result = max(x[0] for x in intervals), min(x[1] for x in intervals)
    if result[0] >= result[1]:
        raise ValueError("Displayed rounding intervals are jointly incompatible")
    return result


def _difference(
    younger: tuple[Fraction, Fraction], older: tuple[Fraction, Fraction]
) -> tuple[Fraction, Fraction]:
    return younger[0] - older[1], younger[1] - older[0]


def _middle(interval: tuple[Fraction, Fraction]) -> Fraction:
    return (interval[0] + interval[1]) / 2


def _endpoint_witness(
    older: tuple[Fraction, Fraction],
    younger: tuple[Fraction, Fraction],
    change: Fraction,
) -> tuple[Fraction, Fraction]:
    old = _middle(_intersect(older, (younger[0] - change, younger[1] - change)))
    return old, old + change


def joint_rounding(displays: dict[str, str]) -> dict[str, Any]:
    """Find a common assignment within declared six-decimal display intervals.

    Intervals use [lower, upper) with ties toward positive infinity.
    Input endpoint intervals must lie wholly within 0 <= cereal <= open land
    <= 100. Overlapping or boundary-crossing intervals are refused even if
    a narrower physically feasible subset may exist. The projected residual
    range respects the coupled endpoints, and a rational witness establishes
    feasibility within this admitted domain.
    """
    if set(displays) != set(FIELDS):
        raise ValueError("The paired comparison requires all seven display fields")
    intervals = {key: _interval(displays[key]) for key in FIELDS}
    for endpoint in ("older", "younger"):
        ol_bounds = intervals[f"{endpoint}_ol_percent"]
        al_bounds = intervals[f"{endpoint}_al_percent"]
        if al_bounds[0] < 0 or ol_bounds[1] > 100 or al_bounds[1] > ol_bounds[0]:
            raise ValueError(
                "Display intervals do not guarantee 0 <= cereal <= open land <= 100"
            )
    ol = _intersect(
        intervals["ol_change_pp"],
        _difference(intervals["younger_ol_percent"], intervals["older_ol_percent"]),
    )
    cereal = _intersect(
        intervals["al_change_pp"],
        _difference(intervals["younger_al_percent"], intervals["older_al_percent"]),
    )
    projected = _difference(ol, cereal)
    residual = _intersect(intervals["noncereal_change_pp"], projected)
    lower_closed = residual[0] > projected[0]
    z = _middle(residual)
    y = _middle(_intersect(cereal, (ol[0] - z, ol[1] - z)))
    x = y + z
    ol_old, ol_young = _endpoint_witness(
        intervals["older_ol_percent"], intervals["younger_ol_percent"], x
    )
    al_old, al_young = _endpoint_witness(
        intervals["older_al_percent"], intervals["younger_al_percent"], y
    )
    witness = dict(
        zip(FIELDS, (ol_old, ol_young, al_old, al_young, x, y, z), strict=True)
    )
    if any(_display(value) != displays[key] for key, value in witness.items()):
        raise ValueError("Cannot construct an interior rounding witness")
    return {
        "display": displays,
        "intervals": {
            key: {
                "lower_inclusive": _text(bounds[0]),
                "upper_exclusive": _text(bounds[1]),
            }
            for key, bounds in intervals.items()
        },
        "feasible_residual_range": {
            "lower": _text(residual[0]),
            "lower_inclusive": lower_closed,
            "upper": _text(residual[1]),
            "upper_inclusive": False,
        },
        "witness": {key: _text(value) for key, value in witness.items()},
    }


def calculate(repository: Path) -> dict[str, Any]:
    """Bind the precision record to the source-qualified displayed cohort."""
    folder = repository / SOURCE
    table = (folder / "component-change.csv").read_bytes()
    receipt_bytes = (folder / "receipt.json").read_bytes()
    receipt = json.loads(receipt_bytes)
    locked = json.loads((repository / "reports/source-lock.json").read_bytes())[
        "sources"
    ]
    for name, content in (
        ("component-change.csv", table),
        ("receipt.json", receipt_bytes),
    ):
        if (
            locked.get((SOURCE / name).as_posix())
            != hashlib.sha256(content).hexdigest()
        ):
            raise ValueError(f"Component evidence differs from source lock: {name}")
    table_hash = hashlib.sha256(table).hexdigest()
    if table_hash != receipt["table_sha256"]:
        raise ValueError("Component table differs from its retained receipt")
    rows = list(csv.DictReader(table.decode("utf-8").splitlines()))
    selected = [
        row
        for row in rows
        if row["comparison"] == "full"
        and row["cohort"] == "fixed_recent"
        and row["south_latitude"] == "55"
        and row["north_latitude"] == "58"
        and row["status"] == "available"
    ]
    if len(selected) != 1:
        raise ValueError("Expected exactly one retained southern fixed cohort")
    row = selected[0]
    displays = {key: _display(Fraction(row[key])) for key in FIELDS}
    return {
        "schema": "swedish-component-precision.v1",
        "result_class": "fixed-recent southern represented-cell modeled cover comparison",
        "source": {
            "table": (SOURCE / "component-change.csv").as_posix(),
            "table_sha256": table_hash,
            "receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
            "grid_ids": row["grid_ids"].split(),
            "source_revision": receipt["source_revision"],
            "producer_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "windows_bp": [[100, 350], [0, 100]],
            "source_doi": "10.1594/PANGAEA.937075",
            "license": "https://creativecommons.org/licenses/by/4.0/",
        },
        "unit": "percentage points for changes; percent for endpoint cover",
        "display_rule": "six decimals, nearest with exact ties toward positive infinity",
        "physical_domain": "every endpoint rounding interval must lie wholly within 0 <= cereal <= open land <= 100 percent; ambiguous boundary cases are refused",
        "rounding": joint_rounding(displays),
        "limitations": {
            "rounding": "exact rational display intervals; not source measurement uncertainty",
            "upstream_numerical": "unquantified: source and binary64 weighted computation are not certified by this record",
            "ensemble_sampling": "unavailable for this displayed comparison",
            "scientific_model": "unquantified; no probabilistic interval is claimed",
            "model_scenarios": "unweighted and not probabilities",
        },
    }


def main() -> None:
    """Write the precision record to an explicitly named destination."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    root = args.repository.resolve()
    if not output.is_relative_to(root) or output.exists():
        raise ValueError("Output must be an absent path inside the repository")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(calculate(root), indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
