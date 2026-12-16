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
import subprocess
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
    ledger: list[tuple[tuple[str, int, int], Decimal | None, int]] | None = None,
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
            if ledger is not None:
                ledger.append((row.identity, None, 0))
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
        if ledger is not None:
            ledger.append(
                (
                    row.identity,
                    row.amount,
                    {
                        "outside_window": 1,
                        "excluded_zz": 2,
                        "unmapped": 3,
                        "excluded_not_ppe": 4,
                        "retained": 5,
                    }[category],
                )
            )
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


def encode_count(amount: Decimal | None) -> int | None:
    """Preserve missing counts and reject values outside exact natural counts."""
    if amount is None:
        return None
    if not amount.is_finite() or amount < 0 or amount != amount.to_integral_value():
        raise ValueError("source ledger count must be a nonnegative integer")
    return int(amount)


def verify_dispositions(
    observations: list[Observation],
    ledger: list[tuple[tuple[str, int, int], Decimal | None, int]],
    lookup: list[tuple[str, str]],
    crosswalk: dict[str, str],
    bins: list[Decimal],
    *,
    priority: bool = False,
) -> None:
    """Shadow host classification with a bounded Lean-checked ledger per batch."""
    checker = os.environ["BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER"]
    assert len({row.identity for row in observations}) == len(observations)
    ids = {row.identity: index for index, row in enumerate(observations)}
    first: dict[str, str] = {}
    for native, lookup_target in lookup:
        first.setdefault(native, lookup_target)
    assert len(ledger) == len(observations)
    for offset in range(0, len(observations), 200):
        rows = observations[offset : offset + 200]
        entries = ledger[offset : offset + 200]
        source = []
        expected = []
        claimed = [0] * 6
        alternate = [0] * 6
        overlaps = [0] * 4
        swapped = []
        for row, (identity, amount, disposition) in zip(rows, entries, strict=True):
            target = first.get(row.native.rstrip())
            window = bisect_right(bins, row.age) - 1
            source.append(
                {
                    "id": ids[row.identity],
                    "amount": encode_count(row.amount),
                    "outside": not 0 <= window < 25,
                    "excluded": target == "zz.do not use",
                    "unmapped": target is None,
                    "unparameterized": target not in crosswalk,
                }
            )
            expected.append(
                {
                    "id": ids[identity],
                    "amount": encode_count(amount),
                    "category": disposition,
                }
            )
            claimed[disposition] += encode_count(amount) or 0
            flags = source[-1]
            alternate_category = (
                0
                if row.amount is None
                else 2
                if flags["excluded"]
                else 1
                if flags["outside"]
                else 3
                if flags["unmapped"]
                else 4
                if flags["unparameterized"]
                else 5
            )
            swapped.append(
                {
                    "id": ids[identity],
                    "amount": encode_count(amount),
                    "category": alternate_category,
                }
            )
            alternate[alternate_category] += encode_count(amount) or 0
            for index, name in enumerate(
                ("outside", "excluded", "unmapped", "unparameterized")
            ):
                if flags[name]:
                    overlaps[index] += encode_count(row.amount) or 0
        request = {"source": source, "observed": expected, "claimed": claimed}
        if priority:
            request["priority"] = {
                "swapped": swapped,
                "alternate": alternate,
                "overlap": overlaps,
            }
        result = subprocess.run(
            [checker],
            input=json.dumps(request),
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        accepted = "priority-accepted\n" if priority else "accepted\n"
        if result.returncode != 0 or result.stdout != accepted:
            raise ValueError("disposition checker rejected the source ledger")


def test_checked_disposition_ledger_adversaries() -> None:
    if not os.environ.get("BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER"):
        pytest.skip("disposition checker not selected")
    bins = [Decimal(i) for i in range(26)]
    rows = [
        Observation(("site", 1, 1), "a", Decimal(0), Decimal(4)),
        Observation(("site", 1, 2), "a", Decimal(0), Decimal(0)),
        Observation(("site", 1, 3), "a", Decimal(0), None),
        Observation(("site", 2, 1), "a", Decimal(25), Decimal(4)),
    ]
    lookup = [("a", "A")]
    crosswalk = {"A": "a"}
    ledger: list[tuple[tuple[str, int, int], Decimal | None, int]] = []
    project(rows, lookup, crosswalk, bins, ledger)
    verify_dispositions(rows, ledger, lookup, crosswalk, bins)
    with pytest.raises((ValueError, AssertionError)):
        verify_dispositions(rows, ledger[:-1], lookup, crosswalk, bins)
    with pytest.raises((ValueError, AssertionError)):
        verify_dispositions(rows, ledger[:-1] + ledger[:1], lookup, crosswalk, bins)
    reassigned = ledger.copy()
    reassigned[0] = (*ledger[0][:2], 1)
    reassigned[3] = (*ledger[3][:2], 5)
    with pytest.raises(ValueError, match="checker rejected"):
        verify_dispositions(rows, reassigned, lookup, crosswalk, bins)
    for invalid in (Decimal("4.5"), Decimal("-1"), Decimal("NaN"), Decimal("Infinity")):
        altered = ledger.copy()
        altered[0] = (ledger[0][0], invalid, ledger[0][2])
        with pytest.raises(ValueError, match="nonnegative integer"):
            verify_dispositions(rows, altered, lookup, crosswalk, bins)
        changed_source = rows.copy()
        changed_source[0] = rows[0]._replace(amount=invalid)
        with pytest.raises(ValueError, match="nonnegative integer"):
            verify_dispositions(changed_source, ledger, lookup, crosswalk, bins)
    changed_missing = ledger.copy()
    changed_missing[2] = (ledger[2][0], Decimal(0), 0)
    with pytest.raises(ValueError, match="checker rejected"):
        verify_dispositions(rows, changed_missing, lookup, crosswalk, bins)


def test_disposition_checker_protocol_and_batching(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bins = [Decimal(i) for i in range(26)]
    rows = [
        Observation(("site", index, 1), "a", Decimal(0), Decimal(1))
        for index in range(201)
    ]
    ledger = [(row.identity, row.amount, 5) for row in rows]
    monkeypatch.setenv("BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER", "/checker")
    lengths: list[int] = []

    def reply(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        assert kwargs["timeout"] == 30
        request = json.loads(str(kwargs["input"]))
        lengths.append(len(request["source"]))
        return subprocess.CompletedProcess(
            "/checker", 0, stdout="accepted\n", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", reply)
    verify_dispositions(rows, ledger, [("a", "A")], {"A": "a"}, bins)
    assert lengths == [200, 1]

    def bad_reply(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        return subprocess.CompletedProcess(
            "/checker", 0, stdout="unexpected\n", stderr=""
        )

    monkeypatch.setattr(subprocess, "run", bad_reply)
    with pytest.raises(ValueError, match="checker rejected"):
        verify_dispositions(rows, ledger, [("a", "A")], {"A": "a"}, bins)

    def timeout(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.TimeoutExpired("checker", 30)

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(subprocess.TimeoutExpired):
        verify_dispositions(rows, ledger, [("a", "A")], {"A": "a"}, bins)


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
    ledger: list[tuple[tuple[str, int, int], Decimal | None, int]] = []
    projected, totals, missing = project(observations, lookup, crosswalk, bins, ledger)
    if os.environ.get("BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER"):
        verify_dispositions(
            observations, ledger, lookup, crosswalk, bins, priority=True
        )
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


def test_checked_priority_overlap_and_per_record_retention() -> None:
    checker = os.environ.get("BIJUX_LRA_AUTHOR_DISPOSITION_CHECKER")
    if checker is None:
        pytest.skip("disposition checker not selected")
    source: list[dict[str, object]] = [
        {
            "id": 0,
            "amount": 7,
            "outside": True,
            "excluded": True,
            "unmapped": False,
            "unparameterized": True,
        },
        {
            "id": 1,
            "amount": 3,
            "outside": False,
            "excluded": False,
            "unmapped": False,
            "unparameterized": False,
        },
        {
            "id": 2,
            "amount": None,
            "outside": True,
            "excluded": True,
            "unmapped": False,
            "unparameterized": False,
        },
        {
            "id": 3,
            "amount": 0,
            "outside": False,
            "excluded": False,
            "unmapped": False,
            "unparameterized": False,
        },
    ]
    original = [
        {"id": i, "amount": row["amount"], "category": c}
        for i, (row, c) in enumerate(zip(source, (1, 5, 0, 5), strict=True))
    ]
    swapped = [
        {**entry, "category": c}
        for entry, c in zip(original, (2, 5, 0, 5), strict=True)
    ]
    request = {
        "source": source,
        "observed": original,
        "claimed": [0, 7, 0, 0, 0, 3],
        "priority": {
            "swapped": swapped,
            "alternate": [0, 0, 7, 0, 0, 3],
            "overlap": [7, 7, 0, 7],
        },
    }

    def invoke(payload: dict[str, object]) -> tuple[int, str]:
        result = subprocess.run(
            [checker],
            input=json.dumps(payload),
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        return result.returncode, result.stdout

    assert invoke(request) == (0, "priority-accepted\n")
    assert invoke(
        {key: value for key, value in request.items() if key != "priority"}
    ) == (0, "accepted\n")
    for bad in (
        None,
        {},
        {"swapped": swapped, "alternate": [0] * 6, "overlap": [7, 7, 0, 7]},
        {"swapped": original, "alternate": [0, 0, 7, 0, 0, 3], "overlap": [7, 7, 0, 7]},
        {"swapped": swapped, "alternate": [0, 0, 7, 0, 0, 3], "overlap": [7, 0, 0, 7]},
    ):
        assert invoke({**request, "priority": bad}) == (1, "rejected\n")
