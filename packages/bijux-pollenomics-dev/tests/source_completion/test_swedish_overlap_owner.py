"""Require bounded output from the local Swedish source-overlap owner."""

from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from bijux_pollenomics_dev.source_completion.neotoma.swedish_overlap_owner import run

ROOT = Path(__file__).resolve().parents[4]
REFERENCE = (
    ROOT
    / "docs/report/pollen-reconstruction/swedish-native-sequences/source-overlap.json"
)


def test_owner_replays_exact_derived_overlap_and_rejects_reuse() -> None:
    with TemporaryDirectory(dir=ROOT / "artifacts") as directory:
        destination = Path(directory) / "result"
        run(ROOT, destination)
        assert (destination / "report.json").read_bytes() == REFERENCE.read_bytes()
        with pytest.raises(ValueError, match="Absent repository artifact"):
            run(ROOT, destination)


def test_owner_refuses_output_outside_artifacts() -> None:
    with pytest.raises(ValueError, match="Absent repository artifact"):
        run(ROOT, ROOT.parent / "outside-overlap-result")


def test_owner_refuses_foreign_producer_before_output(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics_dev.source_completion.neotoma import swedish_overlap_owner

    monkeypatch.setattr(
        swedish_overlap_owner.importlib,
        "import_module",
        lambda _name: SimpleNamespace(__file__="/foreign/producer.py"),
    )
    with TemporaryDirectory(dir=ROOT / "artifacts") as directory:
        destination = Path(directory) / "result"
        with pytest.raises(ValueError, match="producer origin differs"):
            run(ROOT, destination)
        assert not destination.exists()


def test_owner_refuses_artifact_symlink_escape() -> None:
    with TemporaryDirectory(dir=ROOT / "artifacts") as directory:
        link = Path(directory) / "escape"
        link.symlink_to(ROOT.parent, target_is_directory=True)
        with pytest.raises(ValueError, match="Absent repository artifact"):
            run(ROOT, link / "outside-overlap-result")
