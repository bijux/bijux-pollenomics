"""A foreign comparable age cannot qualify a Swedish source sample."""

from collections.abc import Iterator
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.materialization.models import (
    SourceRow,
    canonical_bytes,
)
from bijux_pollenomics.analysis.lra.materialization.neotoma.pollen_screen import (
    assess_neotoma_pollen_screen,
)
from bijux_pollenomics.analysis.lra.materialization.reading import (
    NeotomaEvidence,
    read_neotoma_evidence,
)

from ..support import authorities


@pytest.mark.parametrize(
    "field",
    [
        "dataset_id",
        "collection_unit_id",
        "site_id",
        "chronology_id",
        "chronology_native_id",
    ],
)
def test_foreign_comparable_age_cannot_rescue_source_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, field: str
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    baseline = assess_neotoma_pollen_screen(evidence).as_dict()
    assert "neotoma:sample:100" in baseline["candidate_sample_ids"]
    original = NeotomaEvidence.rows

    def foreign(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for source in original(self, surface):
            row = source.payload()
            if (
                surface == "age_claims"
                and row.get("subject_id") == "neotoma:sample:100"
                and row.get("comparability_status") == "comparable"
            ):
                if field == "chronology_native_id":
                    row["chronology_id"] = "neotoma:chronology:1:123"
                else:
                    row[field] = (
                        "neotoma:chronology:foreign:999"
                        if field == "chronology_id"
                        else f"neotoma:{field}:foreign"
                    )
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", foreign)
    changed = assess_neotoma_pollen_screen(evidence).as_dict()
    selected = next(
        row
        for row in changed["sample_decisions"]
        if row["sample_id"] == "neotoma:sample:100"
    )
    assert "neotoma:sample:100" not in changed["candidate_sample_ids"]
    assert "no_sample_owned_comparable_typed_age" in selected["reason_codes"]
    assert selected["source_quality"]["flags"]


def test_matching_chronology_identity_remains_a_necessary_lead(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original = NeotomaEvidence.rows

    def matched(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for source in original(self, surface):
            row = source.payload()
            if (
                surface == "age_claims"
                and row.get("subject_id") == "neotoma:sample:100"
                and row.get("comparability_status") == "comparable"
            ):
                row["chronology_id"] = "neotoma:chronology:1:999"
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", matched)
    result = assess_neotoma_pollen_screen(evidence).as_dict()
    assert "neotoma:sample:100" in result["candidate_sample_ids"]
    selected = next(
        row
        for row in result["sample_decisions"]
        if row["sample_id"] == "neotoma:sample:100"
    )
    assert selected["chronology_model_partition"] == "model_unresolved"
    assert result["lra_accepted_samples"] == 0


def test_retained_model_status_distinguishes_matching_foreign_and_missing() -> None:
    from bijux_pollenomics.analysis.lra.materialization.chronology import (
        chronology_projection,
    )

    sample = {
        "sample_id": "neotoma:sample:100",
        "dataset_id": "neotoma:dataset:1",
        "collection_unit_id": "neotoma:collection-unit:1",
        "site_id": "neotoma:site:1",
        "country_code": "SE",
    }
    model_id = "neotoma:chronology:1:999"
    claim = {
        **sample,
        "subject_id": sample["sample_id"],
        "subject_type": "sample",
        "chronology_id": model_id,
        "source_payload": {"chronologyid": 999},
    }
    source = SourceRow("age_claims", "synthetic.json", 0, canonical_bytes(claim))
    model = {
        "collection_unit_id": sample["collection_unit_id"],
        "site_id": sample["site_id"],
        "country_code": "SE",
    }

    def status(models: dict[str, SourceRow]) -> dict:
        return chronology_projection(sample, [source], models=models)["claims"][0]  # type: ignore[index,return-value]

    good = SourceRow("chronologies", "synthetic.json", 0, canonical_bytes(model))
    assert (
        status({model_id: good})["chronology_model_status"] == "matching_retained_model"
    )
    assert status({})["chronology_model_status"] == "model_unavailable"
    model["collection_unit_id"] = "neotoma:collection-unit:other"
    foreign = SourceRow("chronologies", "synthetic.json", 0, canonical_bytes(model))
    refused = status({model_id: foreign})
    assert refused["chronology_model_status"] == "model_owner_conflict"
    assert "chronology_model_owner" in refused["ownership_mismatches"]
