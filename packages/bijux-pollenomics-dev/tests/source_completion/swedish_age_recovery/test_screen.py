"""Scoped replay checks native labels without analysing unrelated source values."""

from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.relational.identifiers import digest
from bijux_pollenomics.collection.sources.neotoma.relational.variables import (
    variable_id,
)
from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics_dev.source_completion.swedish_age_recovery import screen


class Row:
    def __init__(self, value: dict[str, Any]) -> None:
        self.value = value

    def payload(self) -> dict[str, Any]:
        return self.value

    def locator(self) -> dict[str, object]:
        return {"source": "synthetic"}


class Evidence:
    owner_files = (("synthetic", "a" * 64),)
    selected_owner_statuses = (("neotoma:dataset:1", "accepted"),)

    def __init__(self) -> None:
        self.sample = Row(
            {
                "sample_id": "neotoma:sample:1",
                "dataset_id": "neotoma:dataset:1",
                "collection_unit_id": "neotoma:collection-unit:1",
                "site_id": "neotoma:site:1",
                "country_code": "SE",
            }
        )
        payload = {
            "taxonid": 3,
            "variablename": "Synthetic pollen",
            "element": "pollen",
            "elementtype": "pollen",
            "units": "NISP",
            "value": 1,
        }
        self.observation = Row(
            {
                "sample_id": "neotoma:sample:1",
                "observation_id": f"neotoma:observation:1:{digest(payload)[:20]}:1",
                "source_payload": payload,
                "source_taxon_id": 3,
                "source_reported_name": "Synthetic pollen",
                "source_element": "pollen",
                "source_element_type": "pollen",
                "source_ecological_group": None,
                "source_taxon_group": None,
                "source_context": None,
                "variable_id": variable_id(payload),
                "source_denominator": None,
                "denominator_status": "not_provided_by_source",
            }
        )

    def rows(self, surface: str) -> list[Row]:
        if surface == "samples":
            return [self.sample, Row({"sample_id": "foreign", "country_code": "NO"})]
        assert surface == "observations"
        return [self.observation, Row({"sample_id": "foreign", "value": object()})]

    def assert_unchanged(self) -> None:
        return None


def configure(evidence: Evidence, monkeypatch: pytest.MonkeyPatch) -> list[str]:
    analysed: list[str] = []
    identity = evidence.observation.value["observation_id"]

    class Accounting:
        indexes = {"samples": {"neotoma:sample:1": evidence.sample}}

        def observation(self, row: Row) -> dict[str, str]:
            analysed.append(row.value["sample_id"])
            assert row is evidence.observation
            return {"count_status": "count_candidate"}

        def sample(self, row: Row) -> dict[str, Any]:
            return {
                "source_sample": row.payload(),
                "chronology": {"claims": [], "source_quality": {}},
            }

    def accounting(
        source: NeotomaEvidence, ids: list[str], *, quality_sample_ids: list[str]
    ) -> Accounting:
        assert source is cast(NeotomaEvidence, evidence)
        assert ids == quality_sample_ids == ["neotoma:sample:1"]
        return Accounting()

    def token(
        row: dict[str, Any], tokens: dict[str, Any], seen: set[str]
    ) -> dict[str, Any]:
        assert row["observation_id"] == identity
        seen.add(identity)
        return {}

    monkeypatch.setattr(screen, "source_accounting", accounting)
    monkeypatch.setattr(screen, "native_tokens", lambda *_args: {identity: {}})
    monkeypatch.setattr(screen, "observation_token", token)
    return analysed


def test_foreign_source_values_do_not_enter_the_swedish_replay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    evidence = Evidence()
    analysed = configure(evidence, monkeypatch)
    result = screen.replay_assigned_screen(cast(NeotomaEvidence, evidence))
    assert analysed == ["neotoma:sample:1"]
    (decision,) = result["sample_decisions"]
    assert decision["sample_id"] == "neotoma:sample:1"
    assert decision["pollen_count_observations"] == 1
    assert decision["reason_codes"] == ["no_sample_owned_comparable_typed_age"]


def test_altered_projected_element_type_cannot_change_source_screen_support(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    evidence = Evidence()
    analysed = configure(evidence, monkeypatch)
    evidence.observation.value["source_element_type"] = "spore"
    with pytest.raises(ValueError, match="projection differs"):
        screen.replay_assigned_screen(cast(NeotomaEvidence, evidence))
    assert analysed == []
