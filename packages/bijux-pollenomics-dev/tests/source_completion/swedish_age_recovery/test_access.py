"""Recovery source refusals precede analysis and preserve the complete roster."""

from hashlib import sha256
import json
from pathlib import Path
from typing import Any, cast

import pytest

from bijux_pollenomics.collection.sources.neotoma.source_evidence import NeotomaEvidence
from bijux_pollenomics.evidence.source_use.materialization import SourceUseRefusal
from bijux_pollenomics_dev.source_completion.swedish_age_recovery import source
from bijux_pollenomics_dev.source_completion.swedish_age_recovery.access import (
    sample_roster,
)


class Row:
    def __init__(self, sample: dict[str, Any]) -> None:
        self.sample = sample

    def payload(self) -> dict[str, Any]:
        return self.sample


class Evidence:
    def __init__(self, samples: list[dict[str, Any]]) -> None:
        self.samples = samples

    def rows(self, surface: str) -> list[Row]:
        assert surface == "samples"
        return [Row(row) for row in self.samples]


def test_authority_roster_keeps_country_unassigned_source_owners() -> None:
    evidence = Evidence(
        [
            {"dataset_id": "neotoma:dataset:2", "sample_id": "neotoma:sample:20"},
            {"dataset_id": "neotoma:dataset:1", "sample_id": "neotoma:sample:10"},
        ]
    )
    assert sample_roster(cast(NeotomaEvidence, evidence)) == {1: (10,), 2: (20,)}


@pytest.mark.parametrize(
    "sample",
    [
        {"dataset_id": "neotoma:dataset:01", "sample_id": "neotoma:sample:1"},
        {"dataset_id": "neotoma:dataset:1", "sample_id": "neotoma:sample:0"},
        {"dataset_id": "other:dataset:1", "sample_id": "neotoma:sample:1"},
    ],
)
def test_noncanonical_source_owner_cannot_acquire_authority(
    sample: dict[str, Any],
) -> None:
    with pytest.raises(ValueError):
        sample_roster(cast(NeotomaEvidence, Evidence([sample])))


def test_repeated_sample_identity_cannot_hide_in_another_dataset() -> None:
    samples = [
        {"dataset_id": f"neotoma:dataset:{number}", "sample_id": "neotoma:sample:1"}
        for number in (1, 2)
    ]
    with pytest.raises(ValueError, match="repeated"):
        sample_roster(cast(NeotomaEvidence, Evidence(samples)))


def test_source_refusal_precedes_the_analytical_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    observed: dict[str, Any] = {}

    def refuse(*args: Any, **kwargs: Any) -> Any:
        observed.update(kwargs)
        raise SourceUseRefusal("explicit source refusal")

    def unexpected(*args: Any, **kwargs: Any) -> Any:
        pytest.fail("Analytical source replay ran without both source classes")

    monkeypatch.setattr(source, "read_neotoma_evidence", lambda *_args: object())
    monkeypatch.setattr(source, "authorize_recovery", refuse)
    monkeypatch.setattr(source, "_capture_source_review", unexpected)
    decision = dict.fromkeys(source._DECISION_FIELDS)
    decision.update(
        sample_id="neotoma:sample:1", dataset_id="neotoma:dataset:1", country_code="SE"
    )
    screen = json.dumps({"sample_decisions": [decision]}).encode()
    (tmp_path / "screen").write_bytes(screen)
    context = {"attribution": "required"}
    with pytest.raises(SourceUseRefusal, match="explicit"):
        source.capture_source_review(
            tmp_path,
            tmp_path,
            tmp_path / "screen",
            sha256(screen).hexdigest(),
            authority=tmp_path,
            capture_sha256="b" * 64,
            reviewer_context=context,
        )
    assert observed["reviewer_context"] == context
