"""Check source-cell dispositions against the retained 17-site preparation."""

from __future__ import annotations

from bisect import bisect_right
import csv
from decimal import Decimal
import hashlib
import io
import json
import os
from pathlib import Path
from typing import NamedTuple

import pytest

MANIFEST = "48d853468f979a04636642c6c757e9d05edf708d799b29cbae4d2286a9ac0acb"


class Observation(NamedTuple):
    identity: tuple[str, int, int]
    native: str
    age: Decimal
    amount: Decimal | None


def project(
    rows: list[Observation],
    lookup: list[tuple[str, str]],
    crosswalk: dict[str, str],
    bins: list[Decimal],
) -> tuple[dict[tuple[str, str, int], Decimal], dict[str, Decimal], int]:
    """Apply first-match native mappings to uniquely identified source cells."""
    first: dict[str, str] = {}
    for source, destination in lookup:
        first.setdefault(source, destination)
    if len(bins) != 26 or any(
        left >= right for left, right in zip(bins, bins[1:], strict=False)
    ):
        raise ValueError("invalid time-window edges")
    seen: set[tuple[str, int, int]] = set()
    cells: dict[tuple[str, str, int], Decimal] = {}
    totals = dict.fromkeys(
        (
            "raw",
            "retained",
            "excluded_zz",
            "excluded_not_ppe",
            "unmapped",
            "outside_window",
        ),
        Decimal(0),
    )
    missing = 0
    for row in rows:
        if row.identity in seen:
            raise ValueError("duplicate source observation")
        seen.add(row.identity)
        if row.amount is None:
            missing += 1
            continue
        if row.amount < 0 or row.amount != row.amount.to_integral_value():
            raise ValueError("source count must be a nonnegative integer")
        totals["raw"] += row.amount
        window = bisect_right(bins, row.age) - 1
        target = first.get(row.native.rstrip())
        if not 0 <= window < 25:
            category = "outside_window"
        elif target == "zz.do not use":
            category = "excluded_zz"
        elif target is None:
            category = "unmapped"
        elif target not in crosswalk:
            category = "excluded_not_ppe"
        else:
            category = "retained"
            key = (row.identity[0], crosswalk[target], window)
            cells[key] = cells.get(key, Decimal(0)) + row.amount
        totals[category] += row.amount
    if totals["raw"] != sum(totals[key] for key in totals if key != "raw"):
        raise ValueError("source dispositions do not conserve counts")
    return cells, totals, missing


def verify_cells(
    expected: dict[tuple[str, str, int], Decimal],
    observed: dict[tuple[str, str, int], Decimal],
) -> None:
    """Require exact cell identity and value, including prepared zeros."""
    if expected != observed:
        raise ValueError("prepared cell correspondence differs")


def test_first_match_and_source_identity_adversaries() -> None:
    bins = [Decimal(i) for i in range(26)]
    observed = [
        Observation(("site", 1, 1), "native ", Decimal("0.5"), Decimal(4)),
        Observation(("site", 1, 2), "zero", Decimal("0.5"), Decimal(0)),
        Observation(("site", 2, 1), "native", Decimal("0.5"), None),
    ]
    rules = [("native", "A"), ("native", "B"), ("zero", "B")]
    crosswalk = {"A": "a", "B": "b"}
    result, totals, missing = project(observed, rules, crosswalk, bins)
    assert result == {("site", "a", 0): Decimal(4), ("site", "b", 0): Decimal(0)}
    assert totals["raw"] == totals["retained"] == 4 and missing == 1
    with pytest.raises(ValueError, match="duplicate source"):
        project(observed + observed[:1], rules, crosswalk, bins)
    reversed_result, _, _ = project(
        observed, [rules[1], rules[0], rules[2]], crosswalk, bins
    )
    with pytest.raises(ValueError, match="prepared cell"):
        verify_cells(result, reversed_result)
    changed = dict(result)
    changed[("site", "a", 0)] -= 1
    changed[("site", "b", 0)] += 1
    assert sum(changed.values()) == sum(result.values())
    with pytest.raises(ValueError, match="prepared cell"):
        verify_cells(result, changed)


def test_window_boundaries_and_unmapped_counts_are_separate() -> None:
    bins = [Decimal(i) for i in range(26)]
    observed = [
        Observation(("site", 1, 1), "native", Decimal(1), Decimal(2)),
        Observation(("site", 2, 1), "native", Decimal(25), Decimal(3)),
        Observation(("site", 3, 1), "unknown", Decimal(1), Decimal(5)),
        Observation(("site", 4, 1), "native", Decimal(0), Decimal(7)),
        Observation(("site", 5, 1), "unparameterized", Decimal(1), Decimal(11)),
    ]
    projected, totals, missing = project(
        observed, [("native", "A"), ("unparameterized", "B")], {"A": "a"}, bins
    )
    assert projected == {("site", "a", 0): Decimal(7), ("site", "a", 1): Decimal(2)}
    assert totals["retained"] == 9
    assert totals["outside_window"] == 3
    assert totals["unmapped"] == 5
    assert totals["excluded_not_ppe"] == 11
    assert missing == 0


def test_retained_author_preparation_cells() -> None:
    configured = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not configured:
        pytest.skip("author-reference capsule not provided")
    root = Path(configured)
    manifest_path = root / "snapshot-manifest.json"
    manifest_bytes = manifest_path.read_bytes()
    assert hashlib.sha256(manifest_bytes).hexdigest() == MANIFEST
    manifest = json.loads(manifest_bytes)
    assert manifest["file_count"] == len(manifest["files"]) == 193
    captured = {name: (root / name).read_bytes() for name in manifest["files"]}
    for name, digest in manifest["files"].items():
        assert hashlib.sha256(captured[name]).hexdigest() == digest

    def rows(name: str, encoding: str = "utf-8-sig") -> list[list[str]]:
        return list(csv.reader(io.StringIO(captured[name].decode(encoding))))

    metadata = rows("author/site.metadata.csv")
    site_col = metadata[0].index("filename")
    sites = [row[site_col] for row in metadata[1:]]
    assert len(sites) == len(set(sites)) == 17
    lookup_rows = rows("author/LANDCLIM.ALLEUROPE.taxa.LUT.080219.csv", "latin-1")
    assert lookup_rows[0] == ["oldvar", "RPP.LANDCLIMII"]
    lookup = [(row[0], row[1]) for row in lookup_rows[1:]]
    cross_rows = rows("reference/taxon-name-crosswalk.csv")
    assert cross_rows[0] == ["source", "prepared"]
    crosswalk = {row[0]: row[1] for row in cross_rows[1:]}
    assert len(crosswalk) == len(set(crosswalk.values())) == 31
    bins = [Decimal(row[0]) for row in rows("author/bins.csv")]
    observations: list[Observation] = []
    prepared: dict[tuple[str, str, int], Decimal] = {}
    for site in sites:
        raw = rows(f"author/input/{site}.csv")
        header = raw[0]
        age_index = next(
            index for index, name in enumerate(header) if name.lower() == "age.cal.bp"
        )
        for row_index, row in enumerate(raw[1:], start=1):
            if not any(cell.strip() for cell in row):
                continue
            assert len(row) == len(header) and row[age_index].strip()
            age = Decimal(row[age_index])
            for column, name in enumerate(header):
                if column == age_index or name.strip().lower() in {"depth", "sum"}:
                    continue
                value = row[column].strip()
                amount = None if not value or value.upper() == "NA" else Decimal(value)
                observations.append(
                    Observation((site, row_index, column), name, age, amount)
                )
        table = rows(f"author/run.REVEALS.files/LRAready_{site}.csv")
        assert len(table) == 34 and all(len(row) == 26 for row in table)
        assert [row[0] for row in table[3:]] == list(crosswalk.values())
        for row in table[3:]:
            for window, value in enumerate(row[1:]):
                key = (site, row[0], window)
                assert key not in prepared
                prepared[key] = Decimal(value)
    projected, totals, missing = project(observations, lookup, crosswalk, bins)
    # Unrepresented projected cells have numerical zero; missing source cells
    # remain counted separately and are not claimed as observed zeros.
    complete = {key: projected.get(key, Decimal(0)) for key in prepared}
    assert set(projected) <= set(prepared)
    verify_cells(prepared, complete)
    assert len(prepared) == 17 * 31 * 25 == 13175
    assert totals == {
        "raw": Decimal(501713),
        "retained": Decimal(299660),
        "excluded_zz": Decimal(200247),
        "excluded_not_ppe": Decimal(0),
        "unmapped": Decimal(418),
        "outside_window": Decimal(1388),
    }
    assert missing == 782
    assert sum(row.amount == 0 for row in observations) == 37071
    assert hashlib.sha256(manifest_path.read_bytes()).hexdigest() == MANIFEST
    for name, digest in manifest["files"].items():
        assert hashlib.sha256((root / name).read_bytes()).hexdigest() == digest
