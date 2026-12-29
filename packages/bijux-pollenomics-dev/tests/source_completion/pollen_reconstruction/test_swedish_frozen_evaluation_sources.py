"""Exercise the explicit licence scope of the private Swedish score evaluation."""

import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.source_completion import swedish_direct_pollen
from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_scale_epochs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation import (
    evaluation,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation.sources import (
    _NOTICE,
    QualifiedStudy,
    _doi_record,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_scale import (
    FAMILY,
)
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    SCHEMA as OWNER_ROSTER_SCHEMA,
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
    """The pinned archive needs every retained peer even when its ranking looks intact."""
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
        evaluation._ranking(tmp_path, b"{}")


def test_prepare_hash_and_source_authority_use_the_same_manifest_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Refuse the replaced first read before a genuine second read can mask it."""
    repository = Path(__file__).resolve().parents[5]
    source = repository / evaluation.HISTORICAL
    config = json.loads((source / "config.json").read_bytes())
    config["owner_roster_schema"] = OWNER_ROSTER_SCHEMA
    native_pins = json.loads((source / "input-manifest.json").read_bytes())[
        "source_files"
    ]
    study = QualifiedStudy(config, {"raw_source_sha256": native_pins})
    stage = tmp_path / "products"
    manifest_path = stage / "input-manifest.json"
    prepare = swedish_direct_pollen.prepare
    genuine = b""
    reads = 0

    def prepare_with_replaced_source(data_root: Path, path: Path, design: Path) -> None:
        nonlocal genuine
        prepare(data_root, path, design)
        genuine = manifest_path.read_bytes()
        altered = json.loads(genuine)
        altered["source_files"]["part-004.json"] = "0" * 64
        manifest_path.write_bytes(evaluation._json_bytes(altered))

    def supply_genuine_only_on_second_read(path: Path, *, max_bytes: int) -> bytes:
        nonlocal reads
        if path == manifest_path:
            reads += 1
            if reads == 2:
                return genuine
        return read_regular_file(path, max_bytes=max_bytes)

    monkeypatch.setattr(swedish_direct_pollen, "prepare", prepare_with_replaced_source)
    monkeypatch.setattr(
        evaluation, "read_regular_file", supply_genuine_only_on_second_read
    )
    with pytest.raises(ValueError, match="preparation used a different raw edition"):
        evaluation._run(repository, study, stage)
    assert reads == 1
    assert not (stage / "scores.csv").exists()
