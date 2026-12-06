"""Keep the current diagnostic screen tied to the original cohort."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import solsoe_source_lineage as owner


def _digest(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def test_diagnostic_projection_preserves_original_cohort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    historical: dict[str, Any] = {
        "candidate_sample_ids": ["one"],
        "sample_decisions": [{"sample_id": "one", "status": "candidate"}],
    }
    current = deepcopy(historical)
    current["source_chronology_quality"] = {"eligibility_changed": False}
    current["sample_decisions"][0]["source_quality"] = {"status": "known"}
    path = tmp_path / "screen.json"
    path.write_text(json.dumps(historical))
    monkeypatch.setattr(
        owner, "FROZEN_SCREEN_SHA256", _digest(historical), raising=False
    )
    monkeypatch.setattr(owner, "CURRENT_SCREEN_SHA256", _digest(current), raising=False)
    owner.require_frozen_screen_correspondence(current, path, _digest(historical))
    altered = deepcopy(current)
    altered["sample_decisions"][0]["status"] = "refused"
    monkeypatch.setattr(owner, "CURRENT_SCREEN_SHA256", _digest(altered))
    with pytest.raises(ValueError):
        owner.require_frozen_screen_correspondence(altered, path, _digest(historical))
    altered = deepcopy(current)
    altered["sample_decisions"][0]["source_quality"]["status"] = "changed"
    monkeypatch.setattr(owner, "CURRENT_SCREEN_SHA256", _digest(current))
    with pytest.raises(ValueError):
        owner.require_frozen_screen_correspondence(altered, path, _digest(historical))
