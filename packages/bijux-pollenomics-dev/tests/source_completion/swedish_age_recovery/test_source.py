"""Screen capture refuses source, replay and in-flight screen changes."""

from hashlib import sha256
import json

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

    def manifest(self):
        return {"source_snapshot_id": "source-snapshot", "build_id": "build"}

    def rows(self, _surface):
        return ()

    def assert_unchanged(self):
        return None


def screen():
    decision = {key: [] for key in source._DECISION_FIELDS}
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
    tmp_path, monkeypatch
):
    path = tmp_path / "screen.json"
    document = screen()
    raw = json.dumps(document).encode()
    path.write_bytes(raw)
    monkeypatch.setattr(source, "read_neotoma_evidence", lambda *_: Evidence())
    monkeypatch.setattr(
        source, "load_validated_neotoma_raw_archive", lambda *_: ([], "source-snapshot")
    )
    monkeypatch.setattr(
        source,
        "review_chronology_gaps",
        lambda *_: ChronologyRecoveryReview((), (), {}),
    )

    class Replayed:
        def as_dict(self):
            return document

    monkeypatch.setattr(
        source, "assess_neotoma_pollen_screen", lambda _evidence: Replayed()
    )
    result = source.capture_source_review(
        tmp_path, tmp_path, path, sha256(raw).hexdigest()
    )
    assert result.owner_evidence_status == "legacy_unverified"
    assert result.screen_sha256 == sha256(raw).hexdigest()
    with pytest.raises(ValueError, match="expected identity"):
        source.capture_source_review(tmp_path, tmp_path, path, "0" * 64)

    class Changed:
        def as_dict(self):
            other = screen()
            other["sample_decisions"][0]["screen_status"] = "necessary_candidate"
            return other

    monkeypatch.setattr(
        source, "assess_neotoma_pollen_screen", lambda _evidence: Changed()
    )
    with pytest.raises(ValueError, match="replayed screen"):
        source.capture_source_review(tmp_path, tmp_path, path, sha256(raw).hexdigest())

    class Mutated:
        def as_dict(self):
            path.write_bytes(b"{}")
            return document

    monkeypatch.setattr(
        source, "assess_neotoma_pollen_screen", lambda _evidence: Mutated()
    )
    with pytest.raises(ValueError, match="changed during"):
        source.capture_source_review(tmp_path, tmp_path, path, sha256(raw).hexdigest())


def test_incomplete_or_duplicate_screen_decisions_are_refused():
    document = screen()
    document["sample_decisions"].append(document["sample_decisions"][0])
    with pytest.raises(ValueError, match="duplicated"):
        source._screen_decisions(document)
    document = screen()
    del document["sample_decisions"][0]["site_id"]
    with pytest.raises(ValueError, match="incomplete"):
        source._screen_decisions(document)
