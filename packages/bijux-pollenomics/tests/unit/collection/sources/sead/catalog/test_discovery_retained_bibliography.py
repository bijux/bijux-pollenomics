"""Reproduce a native-identity ranking sensitivity on retained SEAD inputs."""

from datetime import date
import hashlib
import json
from typing import cast

from bijux_pollenomics.collection.sources.boundaries.store import (
    load_repository_country_boundaries,
)
from bijux_pollenomics.collection.sources.sead.catalog.discovery import (
    _ranking_key,
    build_sweden_archaeology_site_discovery,
)
from bijux_pollenomics.collection.sources.sead.evidence.normalization import (
    normalize_sead_rows,
    normalize_sead_temporal_evidence,
)
from bijux_pollenomics.core.repository import repository_data_root


def test_retained_bibliography_count_sensitivity_keeps_existing_ranking() -> None:
    data = repository_data_root(__file__)
    payload = (data / "sead/raw/nordic_sites.json").read_bytes()
    assert (
        hashlib.sha256(payload).hexdigest()
        == "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6"
    )
    rows = json.loads(payload)["rows"]
    boundaries = load_repository_country_boundaries(data)
    records = normalize_sead_rows(rows, country_boundaries=boundaries)
    temporal = normalize_sead_temporal_evidence(rows, country_boundaries=boundaries)
    result = build_sweden_archaeology_site_discovery(
        site_records=records,
        temporal_records=temporal,
        raw_rows=rows,
        generated_on=date(2027, 1, 1),
    )
    ranked = result.site_rows
    assert len(ranked) == 1925
    assert sum(cast(int, row["bibliography_count"]) > 0 for row in ranked) == 1074
    assert (
        sum(
            row["bibliography_count"]
            > row["bibliography_distinct_native_id_count"]
            + row["bibliography_unidentified_relationship_count"]
            for row in ranked
        )
        == 686
    )
    assert (
        sum(
            cast(int, row["bibliography_unidentified_relationship_count"])
            for row in ranked
        )
        == 0
    )
    # Hold the actual readiness tier and every other ranking key fixed. Native
    # IDs are source records, not necessarily distinct scholarly publications.
    alternative = sorted(
        ranked,
        key=lambda row: _ranking_key(
            {**row, "bibliography_count": row["bibliography_distinct_native_id_count"]}
        ),
    )
    original_ranks = {
        cast(str, row["site_id"]): cast(int, row["discovery_rank"]) for row in ranked
    }
    shifts = [
        abs(original_ranks[cast(str, row["site_id"])] - rank)
        for rank, row in enumerate(alternative, 1)
    ]
    assert sum(shift != 0 for shift in shifts) == 841
    assert max(shifts) == 341
    assert [row["discovery_rank"] for row in ranked] == list(range(1, 1926))
