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
    assert result["lra_accepted_samples"] == 0
