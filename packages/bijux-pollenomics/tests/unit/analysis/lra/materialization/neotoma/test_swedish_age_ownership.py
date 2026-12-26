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
        "younger_bp",
        "source_age_type",
        "source_age_unit",
        "source_age_value",
        "comparability_status",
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
                if field in {"younger_bp", "source_age_value"}:
                    row[field] = 12345
                elif field == "source_age_unit":
                    row[field] = "altered"
                elif field == "source_age_type":
                    row[field] = "Altered calendar years BP"
                elif field == "comparability_status":
                    row[field] = "refused"
                elif field == "chronology_native_id":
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
    assert selected["owned_comparable_age_claim_ids"]
    assert result["lra_accepted_samples"] == 0


def test_retained_model_status_distinguishes_matching_foreign_and_missing() -> None:
    from bijux_pollenomics.analysis.lra.materialization.chronology import (
        chronology_model_status,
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
        "chronology_id": model_id,
        "source_chronology_id": 999,
        "source_payload": {"chronologyid": 999},
        "collection_unit_id": sample["collection_unit_id"],
        "site_id": sample["site_id"],
        "country_code": "SE",
    }

    good = SourceRow("chronologies", "synthetic.json", 0, canonical_bytes(model))
    assert (
        chronology_model_status(sample, claim, {model_id: good})
        == "matching_retained_model"
    )
    assert chronology_model_status(sample, claim, {}) == "model_unavailable"
    model["source_payload"] = {"chronologyid": 998}
    wrong_identity = SourceRow(
        "chronologies", "synthetic.json", 0, canonical_bytes(model)
    )
    assert (
        chronology_model_status(sample, claim, {model_id: wrong_identity})
        == "model_identity_conflict"
    )
    model["source_payload"] = {"chronologyid": 999}
    model["collection_unit_id"] = "neotoma:collection-unit:other"
    foreign = SourceRow("chronologies", "synthetic.json", 0, canonical_bytes(model))
    assert (
        chronology_model_status(sample, claim, {model_id: foreign})
        == "model_owner_conflict"
    )
    refused = chronology_projection(sample, [source], models={model_id: foreign})[
        "claims"
    ][0]
    assert "model_owner_conflict" in refused["ownership_mismatches"]


def test_reassigned_native_age_cannot_rescue_sample(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import (
        digest,
    )

    raw, normalized = authorities(tmp_path, context_only_sample=100)
    evidence = read_neotoma_evidence(raw, normalized)
    target = "neotoma:sample:100"
    assert (
        target
        not in assess_neotoma_pollen_screen(evidence).as_dict()["candidate_sample_ids"]
    )
    original = NeotomaEvidence.rows

    def reassigned(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for source in original(self, surface):
            yield source
            row = source.payload()
            if (
                surface == "age_claims"
                and row.get("subject_id") == "neotoma:sample:200"
                and row.get("comparability_status") == "comparable"
            ):
                row.update(
                    subject_id=target,
                    source_record_id=target,
                    dataset_id="neotoma:dataset:1",
                    collection_unit_id="neotoma:collection-unit:1",
                    site_id="neotoma:site:1",
                    chronology_id="neotoma:chronology:1:999",
                )
                key = digest(
                    {
                        "sample_id": target,
                        "dataset_id": row["dataset_id"],
                        "source_payload": row["source_payload"],
                    }
                )[:24]
                row["chronology_claim_id"] = f"neotoma:age-claim:{key}:1"
                row["source_relation_path"] = (
                    f"{row['dataset_id']}/{target}/ages/{key}:1"
                )
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )

    monkeypatch.setattr(NeotomaEvidence, "rows", reassigned)
    with pytest.raises(ValueError, match="source sample age occurrences differ"):
        assess_neotoma_pollen_screen(evidence)


def test_audit_keeps_absent_models_unresolved(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.materialization.neotoma.chronology_ownership import (
        audit_chronology_ownership,
    )

    raw, normalized = authorities(tmp_path)
    result = audit_chronology_ownership(read_neotoma_evidence(raw, normalized))
    assert result["lra_age_status"] == "not_admitted"
    assert (
        sum(
            partition.get("model_unresolved", 0)
            for partition in result["countries"].values()
        )
        > 0
    )


def test_injected_model_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original = NeotomaEvidence.rows

    def injected(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        yield from original(self, surface)
        if surface == "chronologies":
            row = {
                "chronology_id": "neotoma:chronology:1:999",
                "source_chronology_id": 999,
                "collection_unit_id": "neotoma:collection-unit:1",
                "site_id": "neotoma:site:1",
                "country_code": "UNASSIGNED",
                "source_payload": {
                    "chronologyid": 999,
                    "chronology": {
                        "modelagetype": "Calendar years BP",
                        "isdefault": True,
                    },
                },
            }
            yield SourceRow(surface, "controlled.json", 0, canonical_bytes(row))

    monkeypatch.setattr(NeotomaEvidence, "rows", injected)
    with pytest.raises(ValueError, match="source chronology model differs"):
        assess_neotoma_pollen_screen(evidence)


def test_relabelled_age_ordinal_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw, normalized = authorities(tmp_path)
    evidence = read_neotoma_evidence(raw, normalized)
    original = NeotomaEvidence.rows

    def relabelled(self: NeotomaEvidence, surface: str) -> Iterator[SourceRow]:
        for source in original(self, surface):
            row = source.payload()
            if (
                surface == "age_claims"
                and row.get("subject_id") == "neotoma:sample:100"
            ):
                row["chronology_claim_id"] = (
                    row["chronology_claim_id"].rsplit(":", 1)[0] + ":999"
                )
                row["source_relation_path"] = (
                    row["source_relation_path"].rsplit(":", 1)[0] + ":999"
                )
                yield SourceRow(
                    source.surface, source.path, source.row_index, canonical_bytes(row)
                )
            else:
                yield source

    monkeypatch.setattr(NeotomaEvidence, "rows", relabelled)
    with pytest.raises(ValueError, match="source age ordinals differ"):
        assess_neotoma_pollen_screen(evidence)
