"""Check signed optional extrema at the Neotoma age-range consumer."""

from __future__ import annotations

from hashlib import sha256
import json
import math
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.chronology.site_spans import (
    _first_populated_value,
    merge_age_ranges,
    numeric_age_value,
    reconcile_site_age_ranges,
)
from bijux_pollenomics.core.text import clean_optional_text

SOURCE_HASH = "dedaf0388ef4b0503df34c6b616b39079b88dcfc030ef7e5957da17fdf907565"


def _requests(
    items: list[dict[str, Any]],
) -> tuple[list[dict[str, object]], dict[str, Any]]:
    grouped: dict[str, Any] = {}
    merge_age_ranges(grouped, items)
    pairs: dict[str, list[tuple[float | None, float | None]]] = {}
    for item in items:
        units = clean_optional_text(item.get("units") or item.get("agetype"))
        if not units:
            continue
        young = numeric_age_value(
            _first_populated_value(item, ("ageyoung", "ageyounger", "younger"))
        )
        old = numeric_age_value(
            _first_populated_value(item, ("ageold", "ageolder", "older"))
        )
        pairs.setdefault(units, []).append((young, old))
    assert set(pairs) == set(grouped)
    requests: list[dict[str, object]] = []
    for unit, rows in pairs.items():
        present = [x for pair in rows for x in pair if x is not None]
        scale = math.lcm(*(value.as_integer_ratio()[1] for value in present))

        def encode(value: float | None, *, scale: int = scale) -> int | None:
            if value is None:
                return None
            numerator, denominator = value.as_integer_ratio()
            return numerator * (scale // denominator)

        requests.append(
            {
                "young": [encode(x) for x, _ in rows],
                "old": [encode(y) for _, y in rows],
                "resultYoung": encode(grouped[unit]["ageyoung"]),
                "resultOld": encode(grouped[unit]["ageold"]),
            }
        )
    return requests, grouped


def _check(checker: Path, requests: list[dict[str, object]]) -> bool:
    proc = subprocess.run(
        [str(checker)],
        input=json.dumps(requests).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert (proc.returncode, proc.stdout) in {(0, b"accepted\n"), (1, b"rejected\n")}
    return proc.returncode == 0


def test_signed_optional_extrema_follow_actual_consumer() -> None:
    selected = os.environ.get("BIJUX_LRA_OPTIONAL_AGE_CHECKER")
    if not selected:
        pytest.skip("Compiled optional age checker was not selected")
    checker = Path(selected)
    rows: list[dict[str, Any]] = [
        {"units": "Calendar years BP", "ageyoung": 0, "ageold": 100},
        {"units": "Calendar years BP", "ageyoung": -52, "ageold": None},
        {"units": "Radiocarbon years BP", "ageyoung": 0, "ageold": 9660},
        {"units": "Varve years BP", "ageyoung": None, "ageold": None},
    ]
    requests, grouped = _requests(rows)
    assert grouped["Calendar years BP"]["ageyoung"] == -52
    assert grouped["Radiocarbon years BP"]["ageyoung"] == 0
    assert grouped["Varve years BP"]["ageyoung"] is None
    assert _check(checker, requests)
    invalid = [dict(request) for request in requests]
    invalid[0]["resultYoung"] = 0
    assert not _check(checker, invalid)
    assert not _check(
        checker, [{"young": [None], "old": [], "resultYoung": 0, "resultOld": None}]
    )


def test_retained_neotoma_source_age_extrema() -> None:
    root = Path(os.environ.get("BIJUX_NEOTOMA_DATA_ROOT", "data"))
    path = root / "neotoma/raw/neotoma_pollen_sites.json"
    raw = path.read_bytes()
    assert sha256(raw).hexdigest() == SOURCE_HASH
    selected = os.environ.get("BIJUX_LRA_OPTIONAL_AGE_CHECKER")
    if not selected:
        pytest.skip("Compiled optional age checker was not selected")
    all_requests = []
    conflicts = 0
    rows = json.loads(raw)["rows"]
    assert len(rows) == 200
    for site in rows:
        datasets = [d for unit in site["collectionunits"] for d in unit["datasets"]]
        entries: list[dict[str, Any]] = []
        for dataset in datasets:
            entries.extend(dataset.get("agerange") or [])
            for sample in dataset.get("samples") or []:
                if isinstance(sample, dict):
                    entries.extend(sample.get("ages") or [])
        requests, grouped = _requests(entries)
        all_requests.extend(requests)
        resolved, _ = reconcile_site_age_ranges(site["age_ranges"], datasets)
        by_unit = {row["units"]: row for row in resolved}
        for unit, value in grouped.items():
            if value["ageyoung"] is not None or value["ageold"] is not None:
                assert by_unit[unit]["ageyoung"] == value["ageyoung"]
                assert by_unit[unit]["ageold"] == value["ageold"]
        for stored in site["age_ranges"]:
            nested = grouped.get(stored["units"])
            if nested and nested["ageyoung"] == 0 and stored["ageyoung"] != 0:
                conflicts += 1
    assert conflicts == 53
    assert _check(Path(selected), all_requests)
    assert path.read_bytes() == raw
