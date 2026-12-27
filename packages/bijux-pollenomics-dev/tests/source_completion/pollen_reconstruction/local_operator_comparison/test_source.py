"""Keep source-point membership distinct from comparable intervals."""

from copy import deepcopy
from decimal import Decimal
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison.source import (
    _source_window,
    summarize_rosters,
)


@pytest.mark.parametrize("point_present", [True, False])
def test_local_source_window_preserves_bound_only_decimal_input(
    point_present: bool,
) -> None:
    source: dict[str, Any] = {
        "agetype": "Calendar years BP",
        "ageyounger": Decimal("100.0"),
        "ageolder": Decimal("200.0"),
    }
    if point_present:
        source["age"] = None
    before = deepcopy(source)
    assert _source_window(source) is None
    assert source == before
    assert _source_window({**source, "age": Decimal("150.0")}) == 1


def _fixture() -> tuple[dict[int, dict[int, list[Any]]], dict[int, dict[str, Any]]]:
    counts: dict[int, dict[int, list[Any]]] = {}
    chronology: dict[int, dict[str, Any]] = {}
    for dataset, model, site, unit in (
        (23013, 13366, 3204, 16622),
        (53999, 38421, 28871, 39240),
        (54001, 38422, 28872, 39241),
    ):
        counts[dataset] = {
            1: [
                {
                    "variablename": "Betula",
                    "taxonid": 29,
                    "elementtype": "pollen",
                    "element": "pollen",
                    "units": "NISP",
                    "value": 2,
                },
                {
                    "variablename": "Poaceae",
                    "taxonid": 417,
                    "elementtype": "pollen",
                    "element": "pollen",
                    "units": "NISP",
                    "value": 3,
                },
            ],
            2: [
                {
                    "variablename": "Betula",
                    "taxonid": 29,
                    "elementtype": "pollen",
                    "element": "pollen",
                    "units": "NISP",
                    "value": 5,
                },
            ],
        }
        chronology[dataset] = {
            "dataset_id": dataset,
            "site_id": site,
            "collection_unit_id": unit,
            "chronologies": {
                "present": True,
                "value": [
                    {
                        "chronology": {
                            "chronologyid": model,
                            "chronology": {
                                "modelagetype": "Calibrated radiocarbon years BP"
                            },
                        }
                    }
                ],
            },
            "sample_ages": {
                "1": {
                    "present": True,
                    "value": [
                        {
                            "chronologyid": model,
                            "agetype": "Calibrated radiocarbon years BP",
                            "age": Decimal("150.0"),
                            "ageyounger": -1,
                            "ageolder": 200,
                        }
                    ],
                },
                "2": {
                    "present": True,
                    "value": [
                        {
                            "chronologyid": model,
                            "agetype": "Calibrated radiocarbon years BP",
                            "age": 200,
                            "ageyounger": 180,
                            "ageolder": 220,
                        }
                    ],
                },
            },
        }
    return counts, chronology


def test_point_only_retains_negative_bound_without_admitting_it() -> None:
    counts, chronology = _fixture()
    result = summarize_rosters(counts, chronology)["23013"]
    assert result["point_only"]["sample_ids"] == [1, 2]
    assert result["point_only"]["counts"] == {"Betula": "7", "Poaceae": "3"}
    assert result["comparable"]["sample_ids"] == [2]
    assert result["comparable"]["counts"] == {"Betula": "5", "Poaceae": "0"}
    assert result["point_only_exclusions_from_comparable"] == [
        {"sample_id": 1, "reason": "negative_bp"}
    ]


def test_repeat_model_occurrence_and_changed_units_refused() -> None:
    counts, chronology = _fixture()
    age = chronology[23013]["sample_ages"]["1"]["value"]
    age.append(deepcopy(age[0]))
    with pytest.raises(ValueError, match="repeated"):
        summarize_rosters(counts, chronology)
    counts, chronology = _fixture()
    counts[23013][1][0]["units"] = "percent"
    with pytest.raises(ValueError, match="units"):
        summarize_rosters(counts, chronology)


def test_lossy_age_conversion_and_missing_count_owner_refused() -> None:
    counts, chronology = _fixture()
    chronology[23013]["sample_ages"]["2"]["value"][0]["age"] = Decimal(
        "100.00000000000000000001"
    )
    with pytest.raises(ValueError, match="decimal-round-trip-preserving"):
        summarize_rosters(counts, chronology)
    counts, chronology = _fixture()
    del counts[23013][1]
    with pytest.raises(ValueError, match="identities"):
        summarize_rosters(counts, chronology)


def test_foreign_model_owner_and_age_type_refused() -> None:
    counts, chronology = _fixture()
    chronology[23013]["collection_unit_id"] = 39241
    with pytest.raises(ValueError, match="owner differs"):
        summarize_rosters(counts, chronology)
    counts, chronology = _fixture()
    chronology[23013]["sample_ages"]["2"]["value"][0]["agetype"] = (
        "Radiocarbon years BP"
    )
    with pytest.raises(ValueError, match="age types differ"):
        summarize_rosters(counts, chronology)
    counts, chronology = _fixture()
    chronology[23013]["chronologies"]["value"] = []
    with pytest.raises(ValueError, match="model identity"):
        summarize_rosters(counts, chronology)


def test_denied_source_cannot_reach_chronology_or_joint_computation(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace
    from typing import cast

    from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
        NeotomaEvidence,
    )
    from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison import (
        source,
    )

    monkeypatch.setattr(
        source, "read_regular_file", lambda *_args, **_kwargs: b"fixture"
    )
    monkeypatch.setattr(
        source,
        "materialize_public_observations",
        lambda *_args, **_kwargs: ({}, {23013: "denied"}),
    )

    def unexpected(*_args: object, **_kwargs: object) -> Any:
        raise AssertionError("denied source reached chronology")

    monkeypatch.setattr(source, "materialize_public_chronology", unexpected)
    with pytest.raises(SourceUseRefusal, match="counts were refused"):
        source.capture_case(
            cast(
                NeotomaEvidence,
                SimpleNamespace(
                    manifest=lambda: {"source_snapshot_id": source.SOURCE_SNAPSHOT}
                ),
            ),
            policy=tmp_path / "policy",
            capture_receipt=tmp_path / "receipt",
            trusted_capture_sha256="0" * 64,
            public_responses=tmp_path,
        )


@pytest.mark.parametrize(
    ("field", "bad"),
    [("taxonid", 30), ("taxonid", 29.0), ("taxonid", True), ("elementtype", "spore")],
)
def test_same_label_with_foreign_native_concept_is_refused(
    field: str, bad: object
) -> None:
    counts, chronology = _fixture()
    counts[23013][1][0][field] = bad
    with pytest.raises(ValueError, match="unsupported units or value"):
        summarize_rosters(counts, chronology)


def test_foreign_source_snapshot_refused_before_authority_reads(
    tmp_path: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    from types import SimpleNamespace
    from typing import cast

    from bijux_pollenomics.collection.sources.neotoma.source_evidence import (
        NeotomaEvidence,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.local_operator_comparison import (
        source,
    )

    def unexpected(*_args: object, **_kwargs: object) -> Any:
        raise AssertionError("foreign snapshot opened authority inputs")

    monkeypatch.setattr(source, "read_regular_file", unexpected)
    with pytest.raises(ValueError, match="source snapshot differs"):
        source.capture_case(
            cast(
                NeotomaEvidence,
                SimpleNamespace(
                    manifest=lambda: {"source_snapshot_id": "sha256:" + "0" * 64}
                ),
            ),
            policy=tmp_path / "policy",
            capture_receipt=tmp_path / "receipt",
            trusted_capture_sha256="0" * 64,
            public_responses=tmp_path,
        )
