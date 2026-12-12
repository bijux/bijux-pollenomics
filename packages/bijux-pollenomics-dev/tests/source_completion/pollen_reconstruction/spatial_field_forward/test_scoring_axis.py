"""Frozen prediction scores require the same taxon axes as observations."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    scoring,
)

from .test_checked_profile import checked_run
from .test_producer import publish_control


@pytest.mark.parametrize("checked", [False, True])
def test_producer_scores_only_exact_frozen_and_observed_axes(
    checked: bool, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    if checked:
        result = checked_run(monkeypatch, tmp_path)
        path = tmp_path / "checked/prediction-freeze.json"
    else:
        result = publish_control(monkeypatch, tmp_path / "published")
        path = tmp_path / "published/prediction-freeze.json"
    packet = json.loads(path.read_bytes())
    profile = packet.get("forward_profile") if checked else None
    kwargs = {"expected_forward_profile": profile} if checked else {}
    baseline = scoring.score_frozen(path, result["observations"], **kwargs)
    assert baseline["scores"] == result["scores"]
    assert len(baseline["scores"]) == 54

    for damaged_axis in (
        None,
        [],
        ["Betula", "Betula"],
        ["Ulmus", "Betula"],
        ["Betula"],
    ):
        damaged = deepcopy(packet)
        if damaged_axis is None:
            damaged.pop("axis")
        else:
            damaged["axis"] = damaged_axis
        path.write_text(json.dumps(damaged))
        with pytest.raises(ValueError, match="taxon axis"):
            scoring.score_frozen(path, result["observations"], **kwargs)
    path.write_text(json.dumps(packet))

    all_reversed = deepcopy(result["observations"])
    for observation in all_reversed:
        observation["projected_axis"].reverse()
        observation["projected_counts"].reverse()
    with pytest.raises(ValueError, match="taxon axis"):
        scoring.score_frozen(path, all_reversed, **kwargs)

    for damage in (
        "reverse_labels_and_counts",
        "reverse_labels",
        "missing",
        "duplicate",
        "omission",
        "counts_length",
    ):
        observations = deepcopy(result["observations"])
        row = observations[0]
        if damage == "reverse_labels_and_counts":
            row["projected_axis"].reverse()
            row["projected_counts"].reverse()
        elif damage == "reverse_labels":
            row["projected_axis"].reverse()
        elif damage == "missing":
            del row["projected_axis"]
        elif damage == "duplicate":
            row["projected_axis"] = ["Betula", "Betula"]
        elif damage == "omission":
            row["projected_axis"].pop()
        else:
            row["projected_counts"].pop()
        with pytest.raises(ValueError, match="taxon axis"):
            scoring.score_frozen(path, observations, **kwargs)
