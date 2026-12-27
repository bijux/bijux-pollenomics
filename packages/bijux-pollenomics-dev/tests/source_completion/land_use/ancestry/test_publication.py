"""Publish only bounded source metadata through an owned output directory."""

from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
from bijux_pollenomics_dev.source_completion.land_use.ancestry import publication


def test_source_bound_account_replays_and_refuses_replacement(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[6]
    destination = tmp_path / "ancestry"
    publication.publish(root, destination)
    expected = (
        root
        / "reports/science/pollen-reconstruction/swedish-land-use-lineage/account.json"
    )
    assert (destination / "account.json").read_bytes() == expected.read_bytes()
    with pytest.raises(ValueError, match="absent"):
        publication.publish(root, destination)


def test_parent_replacement_cannot_redirect_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    parent, outside = tmp_path / "parent", tmp_path / "outside"
    parent.mkdir()
    outside.mkdir()

    def swap(*args: Any, **kwargs: Any) -> Any:
        parent.rename(tmp_path / "preserved-parent")
        parent.symlink_to(outside, target_is_directory=True)
        return OwnedTreeWriter(*args, **kwargs)

    monkeypatch.setattr(publication, "OwnedTreeWriter", swap)
    with pytest.raises(ValueError):
        publication.publish(root, parent / "output")
    assert list(outside.iterdir()) == []
