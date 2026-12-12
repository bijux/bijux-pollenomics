"""Bind retained site-label reconciliation to the public point consumer."""

from __future__ import annotations

from dataclasses import asdict
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.collection.sources.neotoma.chronology.site_spans import (
    AgeRangeAggregate,
    format_neotoma_age_range,
    merge_age_ranges,
)
from bijux_pollenomics.collection.sources.neotoma.context_points import projection


def test_retained_zero_conflicts_and_unrelated_point_fields(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = Path(os.environ.get("BIJUX_NEOTOMA_DATA_ROOT", "data"))
    source = data / "neotoma/raw/neotoma_pollen_sites.json"
    if (
        not source.is_file()
        or not (data / "boundaries/raw/source_manifest.json").is_file()
    ):
        pytest.skip("Retained Neotoma and boundary inputs are not materialized")
    before_bytes = source.read_bytes()
    rows = json.loads(before_bytes)["rows"]
    boundaries = load_repository_country_boundaries(data)
    actual = projection.normalize_neotoma_rows(rows, (4, 54, 35, 72), boundaries)
    projected = {record.record_id: record for record in actual}
    expected: dict[tuple[str, str], str] = {}
    for row in rows:
        children: dict[str, AgeRangeAggregate] = {}
        for unit in row["collectionunits"]:
            for dataset in unit["datasets"]:
                merge_age_ranges(children, dataset.get("agerange"))
                for sample in dataset.get("samples") or []:
                    if isinstance(sample, dict):
                        merge_age_ranges(children, sample.get("ages"))
        for summary in row["age_ranges"]:
            child = children.get(summary["units"])
            if child and child["ageyoung"] == 0 and summary["ageyoung"] != 0:
                expected[(str(row["siteid"]), summary["units"])] = (
                    format_neotoma_age_range(child)
                )
    assert len(rows) == 200 and len(expected) == 53
    selected = {key: value for key, value in expected.items() if key[0] in projected}
    assert len(actual) == 193 and len(selected) == 52
    assert len({key[0] for key in selected}) == 49
    for (site, units), child_range in selected.items():
        popup = dict(projected[site].popup_rows)
        assert popup[f"Age coverage ({units})"] == child_range
        assert "site summary differs" in popup[f"Age coverage reconciliation ({units})"]
    assert (
        dict(projected["12"].popup_rows)["Age coverage (Radiocarbon years BP)"]
        == "0 to 9660"
    )
    assert all(
        record.time_start_bp is None and record.time_end_bp is None for record in actual
    )

    def previous(
        stored: object, datasets: object
    ) -> tuple[list[dict[str, object]], list[tuple[str, str]]]:
        assert isinstance(stored, list)
        return [entry for entry in stored if isinstance(entry, dict)], []

    monkeypatch.setattr(projection, "reconcile_site_age_ranges", previous)
    baseline = projection.normalize_neotoma_rows(rows, (4, 54, 35, 72), boundaries)
    assert len(baseline) == len(actual)
    for original, revised in zip(baseline, actual, strict=True):
        old, new = asdict(original), asdict(revised)
        old.pop("popup_rows")
        new.pop("popup_rows")
        assert old == new
    assert source.read_bytes() == before_bytes
