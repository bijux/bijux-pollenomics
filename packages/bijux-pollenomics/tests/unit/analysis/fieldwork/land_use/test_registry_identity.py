from __future__ import annotations

from types import SimpleNamespace

import pytest

from bijux_pollenomics.analysis.fieldwork.land_use.models import (
    _Target,
    resolve_target_identities,
)
from bijux_pollenomics.analysis.fieldwork.land_use.targets import (
    synthesis_targets,
    target_row,
)


def _assessment(identity: str, latitude: float, rank: int) -> SimpleNamespace:
    return SimpleNamespace(
        candidate=SimpleNamespace(
            lake_name="Finjasjön",
            lake_registry_id=identity,
            latitude=latitude,
            longitude=13.0,
            lake_area_km2=2.0,
            lake_sampling_readiness_posture="review",
            representative_source_url="source",
        ),
        aggregate_rank=rank,
    )


def _target() -> _Target:
    return _Target(
        "Finjasjön",
        "Finjasjön",
        56.0,
        13.0,
        "registered_lake",
        "review",
        "named",
        "source",
    )


def _resolved(assessments):
    targets = synthesis_targets(
        SimpleNamespace(assessments=assessments),
        governed_named_targets=(_target(),),
        target_type=_Target,
    )
    return resolve_target_identities(
        targets,
        {
            "Finjasjön": {
                "registry_id": "SE-A",
                "registry_name": "Finjasjön",
                "latitude": 56.0,
                "longitude": 13.0,
            }
        },
    )


def test_same_name_distinct_registry_ids_keep_both_ranked_lakes() -> None:
    assessments = (_assessment("SE-A", 56.0, 1), _assessment("SE-B", 57.0, 2))
    for order in (assessments, assessments[::-1]):
        targets = _resolved(order)
        assert {t.registry_id for t in targets} == {"SE-A", "SE-B"}
        rows = [
            target_row(
                t,
                lake_candidates=order,
                landclim_features=[],
                distance_km=lambda **k: 0.0,
                context_report_url="context",
            )
            for t in targets
        ]
        assert {row["registry_id"]: row["lake_rank"] for row in rows} == {
            "SE-A": 1,
            "SE-B": 2,
        }


def test_name_only_target_never_borrows_a_same_name_rank() -> None:
    row = target_row(
        _target(),
        lake_candidates=[_assessment("SE-A", 56.0, 1)],
        landclim_features=[],
        distance_km=lambda **k: 0.0,
        context_report_url="context",
    )
    assert row["registry_id"] == ""
    assert row["lake_rank"] is None
    assert row["registry_identity_status"] == "unresolved_name_only"


def test_duplicate_registry_id_is_not_silently_collapsed() -> None:
    with pytest.raises(ValueError, match="Ranked SVAR identity is duplicated"):
        _resolved((_assessment("SE-A", 56.0, 1), _assessment("SE-A", 57.0, 2)))


def test_recent_markdown_keeps_same_name_registry_ids_separate() -> None:
    from copy import deepcopy

    from bijux_pollenomics.analysis.fieldwork.land_use.outputs import render_markdown
    from tests.unit.analysis.fieldwork.land_use.representative_payload import (
        representative_payload,
    )

    payload = representative_payload()
    first = payload["rows"][0]
    first["registry_id"] = "SE-A"
    second = deepcopy(first)
    second["registry_id"] = "SE-B"
    payload["rows"].append(second)
    rendered = render_markdown(payload)
    assert "| Finjasjön | SE-A |" in rendered
    assert "| Finjasjön | SE-B |" in rendered


def test_bounded_reader_keys_same_name_rows_by_registry_id() -> None:
    from bijux_pollenomics.analysis.fieldwork.land_use.bounded_sead.comparison import (
        summarize_rows,
    )

    base = {
        "target_name": "Finjasjön",
        "latitude": "55",
        "longitude": "13",
        "time_start_bp": "100",
        "time_end_bp": "350",
        "sead_temporal_record_count_20km": "0",
        "sead_site_count_20km": "0",
    }
    rows = [{**base, "registry_id": "SE-A"}, {**base, "registry_id": "SE-B"}]
    result = summarize_rows(rows, {"eligible": [], "held": []})
    assert [row["registry_id"] for row in result] == ["SE-A", "SE-B"]
    with pytest.raises(ValueError, match="target/window identity differs"):
        summarize_rows([base, base], {"eligible": [], "held": []})


def test_reviewed_alternate_spelling_binds_only_its_source_id() -> None:
    target = _Target(
        "Bjäresjösjön",
        "Bjäresjö",
        55.0,
        13.0,
        "registered_lake",
        "review",
        "named",
        "source",
    )
    ranked = _assessment("SE-A", 55.0, 1)
    ranked.candidate.lake_name = "Bjäresjö"
    targets = synthesis_targets(
        SimpleNamespace(assessments=[ranked]),
        governed_named_targets=(target,),
        target_type=_Target,
    )
    resolved = resolve_target_identities(
        targets,
        {
            "Bjäresjösjön": {
                "registry_id": "SE-A",
                "registry_name": "Bjäresjö",
                "latitude": 55.0,
                "longitude": 13.0,
            }
        },
    )
    assert len(resolved) == 1
    assert resolved[0].requested_name == "Bjäresjösjön"
    assert resolved[0].registry_id == "SE-A"


def test_ranked_record_must_match_reviewed_source_point_and_owner() -> None:
    mismatched_point = _assessment("SE-A", 58.0, 1)
    with pytest.raises(ValueError, match="differs from reviewed source"):
        _resolved((mismatched_point,))
    mismatched_name = _assessment("SE-A", 56.0, 1)
    mismatched_name.candidate.lake_name = "Other lake"
    with pytest.raises(ValueError, match="differs from reviewed source"):
        _resolved((mismatched_name,))
