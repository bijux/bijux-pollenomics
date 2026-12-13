"""Exercise native-cell ownership and the compiled HYDE support checker."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
from typing import Any, cast
from zipfile import ZipFile

import pytest

from bijux_pollenomics_dev.source_completion import hyde_country_cropland as country
from bijux_pollenomics_dev.source_completion import hyde_scenario_support as support


def test_decimal_encoding_preserves_equalities_and_order() -> None:
    assert support._encode((Decimal("0.5"), Decimal("0.2"), Decimal("1"))) == {
        "l": 5,
        "b": 2,
        "u": 10,
    }
    assert support._encode((Decimal("0.0"), Decimal("0.00"), Decimal("1e-20"))) == {
        "l": 0,
        "b": 0,
        "u": 1,
    }
    for value in (b"-1", b"NaN", b"Infinity", b"1e101", b"-9999"):
        with pytest.raises(ValueError):
            support._exact_values((b"0", value, b"1"))


def test_country_producer_adds_checked_support_without_changing_history(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(country, "COUNTRIES", {"SE": ("Sweden", "752")})
    monkeypatch.setattr(country, "YEARS", (2000,))
    monkeypatch.setattr(country, "GENERAL", "general")
    monkeypatch.setattr(country, "TABLE", "{scenario}")
    monkeypatch.setattr(country, "_country_codes", lambda _: {"SE": "752"})
    monkeypatch.setattr(
        country, "_table", lambda data, _: {("SE", 2000): Decimal(data.decode())}
    )
    source = tmp_path / "source"
    source.mkdir()
    (source / "general").write_bytes(b"general")
    for name, value in (("lower", "1"), ("base", "2"), ("upper", "3")):
        (source / name).write_text(value)
    support_result: dict[str, Any] = {
        "rows": [
            {
                "country": "SE",
                "year_ce_label": 2000,
                "source_country_totals_km2": {"lower": "1", "base": "2", "upper": "3"},
                "zero_count_posture": "ordering_impossible",
            }
        ],
        "rights": "conditional",
    }
    monkeypatch.setattr(support, "analyze", lambda *_: support_result)
    legacy = tmp_path / "legacy"
    enriched = tmp_path / "enriched"
    country.publish(source, legacy)
    country.publish(
        source,
        enriched,
        scenario_support=(Path("report"), Path("csv"), Path("checker")),
    )
    for name in ("report.json", "country-years.csv"):
        assert (legacy / name).read_bytes() == (enriched / name).read_bytes()
    assert (
        json.loads((enriched / "scenario-support.json").read_bytes()) == support_result
    )
    assert (
        support_result["country_csv_sha256"]
        == hashlib.sha256((enriched / "country-years.csv").read_bytes()).hexdigest()
    )
    assert (
        support_result["country_report_sha256"]
        == hashlib.sha256((enriched / "report.json").read_bytes()).hexdigest()
    )
    assert not (legacy / "scenario-support.json").exists()
    support_result["rows"][0]["source_country_totals_km2"]["base"] = "999"
    refused = tmp_path / "refused"
    with pytest.raises(ValueError, match="country totals differ"):
        country.publish(
            source,
            refused,
            scenario_support=(Path("report"), Path("csv"), Path("checker")),
        )
    assert not refused.exists()
    support_result["rows"][0]["source_country_totals_km2"]["base"] = "2"
    support_result["rows"].append(deepcopy(support_result["rows"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        country.publish(
            source,
            tmp_path / "duplicate",
            scenario_support=(Path("report"), Path("csv"), Path("checker")),
        )
    support_result["rows"].clear()
    with pytest.raises(ValueError, match="roster differs"):
        country.publish(
            source,
            tmp_path / "missing",
            scenario_support=(Path("report"), Path("csv"), Path("checker")),
        )


def _zip(row: str) -> bytes:
    out = BytesIO()
    with ZipFile(out, "w") as archive:
        archive.writestr("cropland2000AD.asc", row + "\n")
    return out.getvalue()


def test_consumer_binds_matching_iso_cells_and_refuses_bad_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "source"
    root.mkdir()
    general = b"iso fixture"
    (root / "iso.zip").write_bytes(general)
    rows = {
        "lower": ["1", "0"],
        "base": ["0", "1"],
        "upper": ["0", "0"],
    }
    hashes = {"iso.zip": hashlib.sha256(general).hexdigest()}
    reference = {}
    for scenario, first in rows.items():
        path = f"{scenario}.zip"
        blob = _zip(" ".join(first + ["0"] * 4318))
        (root / path).write_bytes(blob)
        hashes[path] = hashlib.sha256(blob).hexdigest()
        reference["SE", 2000, scenario] = {
            "hyde_iso_code": "752",
            "iso_grid_cells": "2",
            "valid_cropland_cells": "2",
            "zero_cropland_cells": str(first.count("0")),
            "source_country_cropland_km2": str(first.count("1")),
        }
    monkeypatch.setattr(support, "COUNTRIES", {"SE": ("Sweden", "752")})
    monkeypatch.setattr(support, "YEARS", (2000,))
    monkeypatch.setattr(support, "GENERAL", "iso.zip")
    monkeypatch.setattr(support, "ZIP_PATH", "{scenario}.zip")
    monkeypatch.setattr(support, "_country_codes", lambda _: {"SE": "752"})
    monkeypatch.setattr(
        support, "_iso_positions", lambda *_: ([{"SE": [0, 1]}], {"SE": 2})
    )
    monkeypatch.setattr(support, "_header", lambda _: None)
    monkeypatch.setattr(support, "_read_reference", lambda *_: (hashes, reference))
    requests: list[dict[str, Any]] = []
    executables: list[Path] = []

    def record_check(executable: Path, request: dict[str, object]) -> None:
        executables.append(executable)
        requests.append(request)

    monkeypatch.setattr(support, "_check", record_check)
    checker = tmp_path / "checker"
    checker.write_bytes(b"owned fixture")
    result = support.analyze(root, tmp_path / "report", tmp_path / "csv", checker)
    assert "redistribution review remains pending" in cast(str, result["rights"])
    assert "does not authenticate" in cast(str, result["checker_custody"])
    row = cast(list[dict[str, Any]], result["rows"])[0]
    assert row["zero_count_lower_bound"] == 1
    assert row["zero_count_posture"] == "ordering_impossible"
    assert row["observed_order_violations"] == 2
    assert row["cellwise_order_posture"] == "ordering_violated"
    assert row["country_totals_ordered"] is False
    assert executables == [checker.resolve()]
    assert requests[0]["points"] == [{"l": 1, "b": 0, "u": 0}, {"l": 0, "b": 1, "u": 0}]
    assert (
        row["checker_request_sha256"]
        == hashlib.sha256(
            (json.dumps(requests[0], separators=(",", ":")) + "\n").encode()
        ).hexdigest()
    )
    reference["SE", 2000, "upper"]["zero_cropland_cells"] = "1"
    with pytest.raises(ValueError, match="country grid counts differ"):
        support.analyze(root, tmp_path / "report", tmp_path / "csv", checker)
    reference["SE", 2000, "upper"]["zero_cropland_cells"] = "2"
    negative = _zip(" ".join(["-9999", "1"] + ["0"] * 4318))
    (root / "base.zip").write_bytes(negative)
    hashes["base.zip"] = hashlib.sha256(negative).hexdigest()
    with pytest.raises(ValueError, match="missing, negative"):
        support.analyze(root, tmp_path / "report", tmp_path / "csv", checker)
    (root / "base.zip").write_bytes(b"changed")
    with pytest.raises(ValueError, match="source input hash differs"):
        support.analyze(root, tmp_path / "report", tmp_path / "csv", checker)


def test_compiled_checker_validates_aligned_points() -> None:
    path = os.environ.get("BIJUX_LRA_HYDE_SCENARIO_SUPPORT_CHECKER")
    if not path:
        pytest.skip("The compiled HYDE support checker was not supplied")
    checker = Path(path)
    request: dict[str, Any] = {
        "points": [{"l": 1, "b": 0, "u": 0}, {"l": 0, "b": 1, "u": 0}],
        "count": 2,
        "lowerZeros": 1,
        "baseZeros": 1,
        "upperZeros": 2,
        "violations": 2,
        "lowerBound": 1,
    }
    support._check(checker, request)
    for field in (
        "count",
        "lowerZeros",
        "baseZeros",
        "upperZeros",
        "violations",
        "lowerBound",
    ):
        changed = deepcopy(request)
        changed[field] += 1
        with pytest.raises(ValueError, match="check refused"):
            support._check(checker, changed)
    inconclusive = {
        "points": [{"l": 2, "b": 1, "u": 1}],
        "count": 1,
        "lowerZeros": 0,
        "baseZeros": 0,
        "upperZeros": 0,
        "violations": 1,
        "lowerBound": 0,
    }
    support._check(checker, inconclusive)
    equal = deepcopy(inconclusive)
    equal["points"] = [{"l": 1, "b": 1, "u": 1}]
    equal["violations"] = 0
    support._check(checker, equal)


def test_retained_hyde_native_scenarios() -> None:
    source = os.environ.get("BIJUX_HYDE_SOURCE")
    checker = os.environ.get("BIJUX_LRA_HYDE_SCENARIO_SUPPORT_CHECKER")
    if not source or not checker:
        pytest.skip("Retained HYDE source and compiled checker were not supplied")
    repo = Path(__file__).resolve().parents[5]
    reference = (
        repo / "docs/report/regions/nordic/hyde-country-cropland/grid-conservation"
    )
    report = support.analyze(
        Path(source),
        reference / "report.json",
        reference / "grid-conservation.csv",
        Path(checker),
    )
    rows = cast(list[dict[str, Any]], report["rows"])
    assert len(rows) == 28
    assert all(
        row["cellwise_order_posture"]
        == (
            "ordering_violated"
            if row["observed_order_violations"]
            else "ordered_for_retained_cells"
        )
        for row in rows
    )
    assert all(r["country_totals_ordered"] is True for r in rows)
    flags = {
        (r["country"], r["year_ce_label"]): r["zero_count_lower_bound"]
        for r in rows
        if r["zero_count_lower_bound"]
    }
    assert flags == {
        ("DK", 2000): 1,
        ("DK", 2025): 2,
        ("FI", 2000): 2,
        ("NO", 1900): 2,
        ("NO", 2000): 159,
        ("SE", 2000): 3,
    }
    assert all(
        r["observed_order_violations"] >= r["zero_count_lower_bound"] for r in rows
    )
    assert sum(r["observed_order_violations"] for r in rows) == 1858
