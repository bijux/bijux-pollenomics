"""Exercise the explicit licence scope of the private Swedish score evaluation."""

import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_scale_epochs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation import (
    evaluation,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation.sources import (
    _NOTICE,
    _doi_record,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_scale import (
    FAMILY,
)


def _record(*rights: dict[str, Any]) -> bytes:
    return json.dumps(
        {
            "data": {
                "attributes": {
                    "doi": "10.21233/test",
                    "state": "findable",
                    "creators": [{"name": "Preserved Investigator"}],
                    "rightsList": rights,
                }
            }
        }
    ).encode()


def test_known_notice_is_retained_and_unknown_conditions_refused() -> None:
    """A supported notice stays attached and different restrictions require review."""
    cc = {"rights": "CC-BY4"}
    notice = {"rights": "TK Open to Collaboration (TK CB)", "rightsUri": _NOTICE}
    admitted = _doi_record(_record(cc, notice), "10.21233/test")
    assert admitted["local_contexts_open_to_collaborate"] is True
    assert admitted["creators"] == ["Preserved Investigator"]
    for bad in (_record(notice), _record(cc, {"rights": "Restricted"})):
        with pytest.raises(ValueError, match="licensing or notice differs"):
            _doi_record(bad, "10.21233/test")


def test_unchanged_archive_summary_cannot_mask_changed_score_peer(
    tmp_path: Path,
) -> None:
    """The signed archive needs every retained peer even when its ranking looks intact."""
    repository = Path(__file__).resolve().parents[5]
    for relative in swedish_scale_epochs.ARCHIVED_SHA256:
        name = FAMILY / relative
        copy = tmp_path / name
        copy.parent.mkdir(parents=True, exist_ok=True)
        payload = (repository / name).read_bytes()
        if relative == "swedish-direct-pollen/scores.csv":
            payload += b"\n"
        copy.write_bytes(payload)
    with pytest.raises(
        ValueError, match="Archived Swedish score, profile or declaration bytes changed"
    ):
        evaluation._ranking(tmp_path / "unused-output", tmp_path)
