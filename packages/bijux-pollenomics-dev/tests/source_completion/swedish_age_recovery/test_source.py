"""Screen capture refuses source, replay and in-flight screen changes."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.swedish_age_recovery import source
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.review import (
    ChronologyRecoveryReview,
)


class Evidence:
    raw_root = None
    manifest_bytes = b"identified manifest"
    raw_files = (("manifest.json", "raw-sha"),)
    owner_evidence_status = "legacy_unverified"
    unresolved_inventory_occurrences = 0

    def manifest(self) -> dict[str, str]:
        return {"source_snapshot_id": "source-snapshot", "build_id": "build"}

    def rows(self, surface: str) -> tuple[Any, ...]:
        class Site:
            def payload(self) -> dict[str, Any]:
                return {
                    "site_id": "site",
                    "country_code": "SE",
                    "source_payload": {"sitename": "Source site"},
                }

        return (Site(),) if surface == "sites" else ()

    def assert_unchanged(self) -> None:
        return None


def screen() -> dict[str, Any]:
    decision: dict[str, Any] = {key: [] for key in source._DECISION_FIELDS}
    decision.update(
        {
            "sample_id": "sample",
            "country_code": "SE",
            "site_id": "site",
            "collection_unit_id": "unit",
            "dataset_id": "dataset",
            "observation_count": 1,
            "count_candidate_observations": 1,
            "pollen_count_observations": 1,
            "screen_status": "refused",
            "lra_admission_status": "refused",
        }
    )
    return {
        "source_snapshot_id": "source-snapshot",
        "normalized_build_id": "build",
        "normalized_manifest_sha256": sha256(Evidence.manifest_bytes).hexdigest(),
        "raw_manifest_sha256": "raw-sha",
        "sample_decisions": [decision],
    }


def test_retained_screen_must_match_native_replay_and_stay_unchanged(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "screen.json"
    document = screen()
    raw = json.dumps(document).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(source, "read_neotoma_evidence", lambda *_: Evidence())
    monkeypatch.setattr(source, "source_accounting", lambda *_, **_kwargs: None)
    monkeypatch.setattr(
        source, "load_validated_neotoma_raw_archive", lambda *_: ([], "source-snapshot")
    )
    monkeypatch.setattr(
        source,
        "review_chronology_gaps",
        lambda *_: ChronologyRecoveryReview((), (), {}),
    )

    class Replayed:
        def as_dict(self) -> dict[str, Any]:
            return document

    monkeypatch.setattr(
        source, "replay_assigned_screen", lambda _evidence: Replayed().as_dict()
    )
    result = source._capture_source_review(
        tmp_path, tmp_path, path, sha256(raw).hexdigest()
    )
    assert result.owner_evidence_status == "legacy_unverified"
    assert result.screen_sha256 == sha256(raw).hexdigest()
    with pytest.raises(ValueError, match="expected identity"):
        source._capture_source_review(tmp_path, tmp_path, path, "0" * 64)

    class Changed:
        def as_dict(self) -> dict[str, Any]:
            other = screen()
            other["sample_decisions"][0]["screen_status"] = "necessary_candidate"
            return other

    monkeypatch.setattr(
        source, "replay_assigned_screen", lambda _evidence: Changed().as_dict()
    )
    with pytest.raises(ValueError, match="replayed screen"):
        source._capture_source_review(tmp_path, tmp_path, path, sha256(raw).hexdigest())

    class Mutated:
        def as_dict(self) -> dict[str, Any]:
            path.write_bytes(b"{}")
            return document

    monkeypatch.setattr(
        source, "replay_assigned_screen", lambda _evidence: Mutated().as_dict()
    )
    with pytest.raises(ValueError, match="changed during"):
        source._capture_source_review(tmp_path, tmp_path, path, sha256(raw).hexdigest())


def test_incomplete_or_duplicate_screen_decisions_are_refused() -> None:
    document = screen()
    document["sample_decisions"].append(document["sample_decisions"][0])
    with pytest.raises(ValueError, match="duplicated"):
        source._screen_decisions(document)
    document = screen()
    del document["sample_decisions"][0]["site_id"]
    with pytest.raises(ValueError, match="incomplete"):
        source._screen_decisions(document)


def test_count_observation_is_retained_and_screen_count_is_reconciled(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "screen.json"
    document = screen()
    raw = json.dumps(document).encode()
    path.write_bytes(raw)

    class Observation:
        def payload(self) -> dict[str, Any]:
            return {"sample_id": "sample", "source_value": 0, "source_unit": "NISP"}

    class WithObservation(Evidence):
        def rows(self, surface: str) -> tuple[Any, ...]:
            return (
                (Observation(),) if surface == "observations" else super().rows(surface)
            )

    class Accounting:
        status = "count_candidate"

        def observation(self, row: Any) -> dict[str, Any]:
            return {
                "source_observation": row.payload(),
                "count_status": self.status,
                "typed_count": 0,
            }

    class Replayed:
        def as_dict(self) -> dict[str, Any]:
            return document

    accounting = Accounting()
    monkeypatch.setattr(source, "read_neotoma_evidence", lambda *_: WithObservation())
    monkeypatch.setattr(
        source, "load_validated_neotoma_raw_archive", lambda *_: ([], "source-snapshot")
    )
    monkeypatch.setattr(
        source, "replay_assigned_screen", lambda *_: Replayed().as_dict()
    )
    monkeypatch.setattr(source, "source_accounting", lambda *_, **_kwargs: accounting)
    monkeypatch.setattr(
        source,
        "review_chronology_gaps",
        lambda *_: ChronologyRecoveryReview(
            ({"sample_id": "sample", "count_candidate_observations": 1},), (), {}
        ),
    )
    result = source._capture_source_review(
        tmp_path, tmp_path, path, sha256(raw).hexdigest()
    )
    assert result.count_observations[0]["source_observation"]["source_value"] == 0
    assert result.count_observations[0]["typed_count"] == 0
    accounting.status = "refused"
    with pytest.raises(ValueError, match="count support differs"):
        source._capture_source_review(tmp_path, tmp_path, path, sha256(raw).hexdigest())
