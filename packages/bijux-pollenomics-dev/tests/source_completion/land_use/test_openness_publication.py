"""Validate the source-bound openness account and publication refusal."""

from pathlib import Path
import tempfile
from typing import Any

import pytest

from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter
from bijux_pollenomics_dev.source_completion.land_use import openness_publication


def test_publication_replays_and_refuses_existing_destination() -> None:
    root = Path(__file__).resolve().parents[5]
    artifacts = root / "artifacts"
    artifacts.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=artifacts) as workspace:
        directory = Path(workspace)
        first, second = directory / "first", directory / "second"
        openness_publication.publish(root, first)
        openness_publication.publish(root, second)
        for name in (
            "account.json",
            "hypothetical-allocations.csv",
            "hypothetical-use.svg",
            "receipt.json",
        ):
            assert (first / name).read_bytes() == (second / name).read_bytes()
            assert (first / name).read_bytes() == (
                root
                / "reports/science/swedish-landscape-history/land-use-openness"
                / name
            ).read_bytes()
        with pytest.raises(ValueError, match="absent path"):
            openness_publication.publish(root, first)


def test_replaced_parent_cannot_redirect_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    artifacts = root / "artifacts"
    with tempfile.TemporaryDirectory(dir=artifacts) as workspace:
        directory = Path(workspace)
        parent, outside = directory / "target", directory / "outside"
        parent.mkdir()
        outside.mkdir()
        original = OwnedTreeWriter

        def swap(*args: Any, **kwargs: Any) -> Any:
            parent.rename(directory / "preserved-target")
            parent.symlink_to(outside, target_is_directory=True)
            return original(*args, **kwargs)

        monkeypatch.setattr(openness_publication, "OwnedTreeWriter", swap)
        with pytest.raises(ValueError):
            openness_publication.publish(root, parent / "result")
        assert list(outside.iterdir()) == []
