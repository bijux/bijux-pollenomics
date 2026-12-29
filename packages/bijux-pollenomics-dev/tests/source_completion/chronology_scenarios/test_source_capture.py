"""Chronology scenarios require a fresh, matching source-use transaction."""

from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.chronology_scenarios import (
    source_capture,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles import (
    chronology_access,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.observed_profiles.chronology_claims import (
    prequalify_historical_profiles,
)
from bijux_pollenomics_dev.source_completion.swedish_source_use.purposes import (
    CHRONOLOGY_SCENARIOS,
    OBSERVED_PROFILES,
)


def test_scenario_transaction_uses_one_context_and_a_distinct_purpose(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen = []
    records: list[Any] = ["source decision"]
    context = {"attribution": "required"}

    def collect(*_args: Any, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["purpose"] == CHRONOLOGY_SCENARIOS
        assert kwargs["reviewer_records"] == ("source decision",)
        assert kwargs["reviewer_context"] == {"attribution": "required"}
        records.clear()
        context.clear()
        kwargs["reviewer_context"]["attribution"] = "changed by count consumer"
        seen.append("counts")
        return {
            "source_use": {"permitted": {}, "blocked": {"neotoma:dataset:1": "denied"}}
        }

    def ages(counts: dict[str, Any], *_args: Any, **kwargs: Any) -> dict[str, Any]:
        assert not counts["source_use"]["permitted"]
        assert kwargs["purpose"] == CHRONOLOGY_SCENARIOS
        assert kwargs["include_model_inventory"] is True
        assert kwargs["reviewer_records"] == ("source decision",)
        assert kwargs["reviewer_context"] == {"attribution": "required"}
        seen.append("ages")
        return {
            "ages": {},
            "model_inventory": {},
            "refusals": {"neotoma:dataset:1": "denied"},
        }

    monkeypatch.setattr(chronology_access, "collect", collect)
    monkeypatch.setattr(chronology_access, "_capture_source_ages", ages)
    counts, result = chronology_access.collect_profile_inputs(
        tmp_path,
        tmp_path,
        tmp_path,
        "a" * 64,
        tmp_path,
        policy=tmp_path,
        capture_receipt=tmp_path,
        trusted_capture_sha256="b" * 64,
        public_responses=tmp_path,
        purpose=CHRONOLOGY_SCENARIOS,
        include_model_inventory=True,
        reviewer_records=records,
        reviewer_context=context,
    )
    assert seen == ["counts", "ages"]
    assert counts["source_use"]["blocked"] and result["refusals"]
    with pytest.raises(ValueError, match="purpose"):
        chronology_access.collect_profile_inputs(
            tmp_path,
            tmp_path,
            tmp_path,
            "a" * 64,
            tmp_path,
            policy=tmp_path,
            capture_receipt=tmp_path,
            trusted_capture_sha256="b" * 64,
            public_responses=tmp_path,
            purpose="unreviewed-purpose",
        )


def test_authority_inventory_refuses_replacement_and_new_file(tmp_path: Path) -> None:
    import pyarrow as pa  # type: ignore[import-not-found,import-untyped,unused-ignore]
    import pyarrow.parquet as pq  # type: ignore[import-not-found,import-untyped,unused-ignore]

    register = tmp_path / "register.parquet"
    pq.write_table(
        pa.Table.from_pylist(
            [{"entity_kind": "dataset", "dataset_id": "neotoma:dataset:1"}]
        ),
        register,
    )
    authority = tmp_path / "authority"
    authority.mkdir()
    public = authority / "1.json"
    public.write_bytes(b"first")
    inventory = source_capture._authority_inventory(
        register, sha256(register.read_bytes()).hexdigest(), authority, authority
    )
    source_capture.assert_authority_inventory(inventory)
    public.write_bytes(b"second")
    with pytest.raises(ValueError, match="inventory changed"):
        source_capture.assert_authority_inventory(inventory)
    public.write_bytes(b"first")
    (authority / "datacite-1-0.json").write_bytes(b"new authority")
    with pytest.raises(ValueError, match="inventory changed"):
        source_capture.assert_authority_inventory(inventory)


@pytest.mark.parametrize("scope", ["counts", "chronology", "metadata"])
def test_reference_cannot_be_read_when_source_use_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, scope: str
) -> None:
    monkeypatch.setattr(source_capture, "_authority_inventory", lambda *_args: {})
    lookup = tmp_path / "lookup"
    lookup.write_bytes(b"reviewed lookup")
    counts = {
        "source_snapshot_id": "snapshot",
        "samples": [],
        "source_use": {
            "blocked": {"dataset": "refused"} if scope == "counts" else {},
            "permitted": {"dataset": {}},
            "metadata_authorities": {} if scope == "metadata" else {"dataset": {}},
        },
    }
    ages = {
        "ages": {},
        "model_inventory": {},
        "refusals": {"dataset": "refused"} if scope == "chronology" else {},
    }

    def collect(*_args: Any, **kwargs: Any) -> tuple[dict[str, Any], dict[str, Any]]:
        assert kwargs["purpose"] == CHRONOLOGY_SCENARIOS
        return counts, ages

    def forbidden(*_args: Any, **_kwargs: Any) -> Any:
        pytest.fail("Private historical reference read after source-use refusal")

    monkeypatch.setattr(source_capture, "collect_profile_inputs", collect)
    monkeypatch.setattr(
        source_capture, "read_policy", lambda *_args: ({}, lookup.read_bytes())
    )
    monkeypatch.setattr(source_capture, "classify_occurrences", lambda *_args: [])
    monkeypatch.setattr(
        source_capture,
        "review_endpoints",
        lambda *_args: {"pairs": [], "source_age_rows": []},
    )
    monkeypatch.setattr(source_capture, "read_reference", forbidden)
    result = source_capture.capture_scenarios(
        tmp_path,
        tmp_path,
        tmp_path,
        "a" * 64,
        tmp_path,
        policy=tmp_path,
        capture_receipt=tmp_path,
        trusted_capture_sha256="b" * 64,
        public_responses=tmp_path,
        historical_records=tmp_path,
        historical_lookup=lookup,
        historical_lookup_sha256="c" * 64,
        historical_reference=tmp_path / "private",
        historical_reference_sha256="d" * 64,
    )
    assert result["historical_reference"]["status"] == "not_compared_source_use_refused"
    assert result["source_use_purpose"] == CHRONOLOGY_SCENARIOS
    assert CHRONOLOGY_SCENARIOS != OBSERVED_PROFILES


def test_reconciled_age_presence_and_model_wrappers_remain_distinct(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dataclasses import dataclass
    from hashlib import sha256
    from types import SimpleNamespace

    policy = tmp_path / "policy"
    receipt = tmp_path / "receipt"
    policy.write_bytes(b"policy")
    receipt.write_bytes(b"receipt")

    @dataclass(frozen=True)
    class Source:
        native_key: str

    native = Source("neotoma:dataset:1")
    source_plan = {"sources": [{"native_key": "neotoma:dataset:1"}]}
    counts: dict[str, Any] = {
        "source_snapshot_id": "snapshot",
        "source_inputs": [],
        "source_use": {
            "purpose": CHRONOLOGY_SCENARIOS,
            "permitted": {"neotoma:dataset:1": {"plan": source_plan}},
            "authority_input_sha256": {
                str(policy): sha256(policy.read_bytes()).hexdigest(),
                str(receipt): sha256(receipt.read_bytes()).hexdigest(),
            },
        },
        "samples": [
            {"dataset_id": "neotoma:dataset:1", "sample_id": "neotoma:sample:2"}
        ],
    }
    sample = {"sample_id": "neotoma:sample:2"}

    class Row:
        def payload(self) -> dict[str, Any]:
            return sample

    class Evidence:
        def input_records(self) -> list[Any]:
            return []

        def manifest(self) -> dict[str, str]:
            return {"source_snapshot_id": "snapshot"}

        def rows(self, surface: str) -> list[Row]:
            return [Row()] if surface == "samples" else []

        def assert_unchanged(self) -> None:
            pass

    monkeypatch.setattr(
        chronology_access, "read_neotoma_evidence", lambda *_args: Evidence()
    )
    source_value = {
        "site_id": 3,
        "collection_unit_id": 4,
        "dataset_id": 1,
        "chronologies": {"present": True, "value": None},
        "collection_unit_default_chronology": {"present": True, "value": 3},
    }
    result = SimpleNamespace(
        value=source_value,
        plan=SimpleNamespace(purpose=CHRONOLOGY_SCENARIOS, sources=(native,)),
        authorities=(),
    )
    monkeypatch.setattr(
        chronology_access,
        "materialize_selected_chronology",
        lambda *_args, **_kwargs: ({1: result}, {}),
    )
    monkeypatch.setattr(
        chronology_access,
        "reconcile_authorized_claims",
        lambda *_args: {
            "neotoma:sample:2": {"ages_present": True, "ages_null": True, "claims": []}
        },
    )
    output = chronology_access._capture_source_ages(
        counts,
        tmp_path,
        tmp_path,
        policy=policy,
        capture_receipt=receipt,
        trusted_capture_sha256="a" * 64,
        public_responses=tmp_path,
        historical_records=tmp_path,
        purpose=CHRONOLOGY_SCENARIOS,
        include_model_inventory=True,
    )
    assert output["age_field_states"]["neotoma:sample:2"] == {
        "ages_present": True,
        "ages_null": True,
        "occurrences": 0,
    }
    assert output["model_inventory"]["neotoma:dataset:1"][
        "collection_unit_default_chronology"
    ] == {"present": True, "value": 3}
    assert output["model_inventory"]["neotoma:dataset:1"]["chronologies"] == {
        "present": True,
        "value": None,
    }
    assert output["ages"]["neotoma:sample:2"] == []
    assert (
        output["model_inventory"]["neotoma:dataset:1"][
            "collection_unit_reference_use_status"
        ]
        == "authorized"
    )
    assert set(output["reference_authorities"]) == {"neotoma:dataset:1"}

    for reason in (
        "selected_chronology_or_owner_changed",
        "review_decision_or_condition_refused",
    ):

        def separate(*_args: Any, reason: str = reason, **kwargs: Any) -> Any:
            if kwargs.get("include_default_reference"):
                return {}, {1: reason}
            return {1: result}, {}

        monkeypatch.setattr(
            chronology_access, "materialize_selected_chronology", separate
        )
        split = chronology_access._capture_source_ages(
            counts,
            tmp_path,
            tmp_path,
            policy=policy,
            capture_receipt=receipt,
            trusted_capture_sha256="a" * 64,
            public_responses=tmp_path,
            historical_records=tmp_path,
            purpose=CHRONOLOGY_SCENARIOS,
            include_model_inventory=True,
        )
        assert split["reference_refusals"] == {"neotoma:dataset:1": reason}
        if reason == "review_decision_or_condition_refused":
            assert split["ages"] == {} and split["model_inventory"] == {}
            assert split["refusals"] == {"neotoma:dataset:1": reason}
        else:
            assert split["ages"]["neotoma:sample:2"] == []
            withheld = split["model_inventory"]["neotoma:dataset:1"]
            assert withheld["collection_unit_default_chronology"] is None
            assert withheld["collection_unit_reference_use_status"] == "withheld"
            assert withheld["collection_unit_reference_refusal"] == reason
            assert not split["refusals"]


def test_ambiguous_model_refuses_the_whole_profile_without_losing_other_models() -> (
    None
):
    samples = [
        {
            "sample_id": f"s{i}",
            "dataset_id": "d1",
            "collection_unit_id": "u1",
            "site_id": "site1",
            "country_code": "SE",
        }
        for i in (1, 2)
    ]

    def claim(
        sample: dict[str, Any], model: str, point: int, identity: str
    ) -> dict[str, Any]:
        return {
            **{
                key: sample[key]
                for key in (
                    "dataset_id",
                    "collection_unit_id",
                    "site_id",
                    "country_code",
                )
            },
            "subject_type": "sample",
            "subject_id": sample["sample_id"],
            "chronology_id": model,
            "chronology_claim_id": identity,
            "source_payload": {"age": point, "agetype": "Calendar years BP"},
        }

    ages = {
        "s1": [
            claim(samples[0], "m1", 20, "a"),
            claim(samples[0], "m1", 12000, "b"),
            claim(samples[0], "m2", 20, "c"),
            claim(samples[0], "m3", 120, "d"),
        ],
        "s2": [
            claim(samples[1], "m1", 200, "e"),
            claim(samples[1], "m2", 200, "f"),
            claim(samples[1], "m3", 30, "g"),
        ],
    }
    filtered, refused = prequalify_historical_profiles(samples, ages)
    assert [r["chronology_claim_id"] for r in filtered["s1"]] == ["c", "d"]
    assert [r["chronology_claim_id"] for r in filtered["s2"]] == ["f", "g"]
    assert refused == [
        {
            "dataset_id": "d1",
            "chronology_id": "m1",
            "reason": "multiple_source_claims_for_one_sample_model",
            "rejected_claim_ids": ["a", "b", "e"],
            "ambiguous_samples": [{"sample_id": "s1", "claim_ids": ["a", "b"]}],
        }
    ]
    assert len(ages["s1"]) == 4
    ages["s1"][0]["site_id"] = "different"
    with pytest.raises(ValueError, match="owner differs"):
        prequalify_historical_profiles(samples, ages)


def test_refused_profile_does_not_become_an_unreported_age(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(source_capture, "_authority_inventory", lambda *_args: {})
    lookup = tmp_path / "lookup"
    lookup.write_bytes(b"lookup")
    owner = {
        "sample_id": "s1",
        "dataset_id": "d1",
        "site_id": "x1",
        "collection_unit_id": "u1",
        "country_code": "SE",
    }

    def age(model: str, point: int, identity: str) -> dict[str, Any]:
        return {
            **{
                key: owner[key]
                for key in (
                    "dataset_id",
                    "site_id",
                    "collection_unit_id",
                    "country_code",
                )
            },
            "subject_type": "sample",
            "subject_id": "s1",
            "chronology_id": model,
            "chronology_claim_id": identity,
            "source_payload": {"age": point, "agetype": "Calendar years BP"},
        }

    original = {"s1": [age("m1", 30, "a"), age("m1", 200, "b")]}
    counts = {
        "samples": [owner],
        "source_snapshot_id": "snapshot",
        "source_use": {
            "blocked": {},
            "permitted": {"d1": {}},
            "metadata_authorities": {"d1": {}},
        },
    }
    ages = {"ages": original, "refusals": {}, "model_inventory": {}}
    monkeypatch.setattr(
        source_capture, "collect_profile_inputs", lambda *_a, **_k: (counts, ages)
    )
    monkeypatch.setattr(
        source_capture, "read_policy", lambda *_a: ({}, lookup.read_bytes())
    )
    monkeypatch.setattr(source_capture, "classify_occurrences", lambda *_a: [])

    def endpoint(
        _counts: Any, _occurrences: Any, filtered: Any, _refusals: Any
    ) -> dict[str, Any]:
        assert filtered == {"s1": []}
        return {
            "source_age_rows": [{"sample_id": "s1", "status": "source_age_unreported"}]
        }

    monkeypatch.setattr(source_capture, "review_endpoints", endpoint)
    monkeypatch.setattr(
        source_capture,
        "read_reference",
        lambda *_a: pytest.fail(
            "A partial frame cannot compare a complete historical reference"
        ),
    )
    result = source_capture.capture_scenarios(
        tmp_path,
        tmp_path,
        tmp_path,
        "a" * 64,
        tmp_path,
        policy=tmp_path,
        capture_receipt=tmp_path,
        trusted_capture_sha256="b" * 64,
        public_responses=tmp_path,
        historical_records=tmp_path,
        historical_lookup=lookup,
        historical_lookup_sha256="c" * 64,
        historical_reference=tmp_path / "reference",
        historical_reference_sha256="d" * 64,
    )
    assert (
        result["historical_endpoints"]["source_age_rows"][0]["status"]
        == "source_age_withheld_ambiguous_model_profile"
    )
    assert result["historical_profile_refusals"][0]["rejected_claim_ids"] == ["a", "b"]
    assert (
        result["historical_reference"]["status"]
        == "not_compared_ambiguous_model_profiles"
    )
    assert result["age_authority"]["ages"] == original
