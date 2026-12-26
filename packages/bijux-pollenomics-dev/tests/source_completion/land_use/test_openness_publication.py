"""Validate the source-bound openness account and publication refusal."""

from pathlib import Path
import tempfile

import pytest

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
