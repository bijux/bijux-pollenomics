"""Keep the historical study product bound to its predecessor receipt."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.landclim.study_inventory import (
    LandClimStudyInventoryRefusal,
)
from bijux_pollenomics.core.filesystem import BoundedInputTree, read_regular_file
from bijux_pollenomics_dev.essd_reproduction.study_inputs import (
    build_study_input_products,
    main,
    validate_retained_study_input_products,
    validate_study_input_products,
)

REPOSITORY = Path(
    os.environ.get(
        "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[4])
    )
)
RAW = REPOSITORY / "data/landclim/raw"
PREDECESSOR = REPOSITORY / "data/landclim/provenance/landclim-raw-predecessor.json"
RETAINED = REPOSITORY / "docs/report/publication-replay/landclim-study-inputs"


def test_explicit_predecessor_reopens_all_retained_products() -> None:
    """The opt-in path recreates all five historical byte sequences exactly."""
    names = {
        "manifest.json",
        "records.jsonl",
        "primary-source-crosswalk.csv",
        "refusals.csv",
        "report.json",
    }
    expected = {name: (RETAINED / name).read_bytes() for name in names}
    assert build_study_input_products(RAW, predecessor_receipt=PREDECESSOR) == expected
    assert (
        validate_retained_study_input_products(
            RAW, RETAINED, predecessor_receipt=PREDECESSOR
        )
        == expected
    )


def test_predecessor_refuses_wrong_or_missing_receipt(tmp_path: Path) -> None:
    """A missing or altered predecessor never becomes historical evidence."""
    with pytest.raises(LandClimStudyInventoryRefusal):
        build_study_input_products(RAW)
    with pytest.raises((OSError, LandClimStudyInventoryRefusal)):
        build_study_input_products(RAW, predecessor_receipt=tmp_path / "missing.json")
    wrong = tmp_path / "wrong.json"
    wrong.write_bytes(PREDECESSOR.read_bytes() + b" ")
    with pytest.raises(LandClimStudyInventoryRefusal):
        validate_retained_study_input_products(RAW, RETAINED, predecessor_receipt=wrong)


def test_predecessor_cli_publishes_historical_bytes(tmp_path: Path) -> None:
    """The production CLI can use the same explicit predecessor contract."""
    output = tmp_path / "study"
    assert (
        main(
            [
                "--raw-dir",
                str(RAW),
                "--predecessor-receipt",
                str(PREDECESSOR),
                "--output",
                str(output),
            ]
        )
        == 0
    )
    assert {p.name: p.read_bytes() for p in output.iterdir()} == {
        p.name: p.read_bytes()
        for p in RETAINED.iterdir()
        if p.is_file() and p.name != "README.md"
    }


def test_retained_reader_does_not_weaken_product_inventory(tmp_path: Path) -> None:
    """Only the retained-reader route admits one regular documentation page."""
    product = tmp_path / "product"
    product.mkdir()
    for name, content in build_study_input_products(
        RAW, predecessor_receipt=PREDECESSOR
    ).items():
        (product / name).write_bytes(content)
    (product / "README.md").write_text("# Retained reader\n")
    with pytest.raises(ValueError, match="file inventory"):
        validate_study_input_products(RAW, product, predecessor_receipt=PREDECESSOR)
    assert validate_retained_study_input_products(
        RAW, product, predecessor_receipt=PREDECESSOR
    )
    (product / "extra.txt").write_text("unexpected")
    with pytest.raises(ValueError, match="file inventory"):
        validate_retained_study_input_products(
            RAW, product, predecessor_receipt=PREDECESSOR
        )

    (product / "extra.txt").unlink()
    reader = product / "README.md"
    reader.unlink()
    reader.symlink_to(PREDECESSOR)
    with pytest.raises(ValueError, match="retained reader is unsafe"):
        validate_retained_study_input_products(
            RAW, product, predecessor_receipt=PREDECESSOR
        )


def test_owner_declares_all_receipt_view_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Track real captured files against the retained product owner's inputs."""
    from bijux_pollenomics.collection.sources.landclim.collection.receipt import (
        predecessor,
    )

    code_root = Path(__file__).resolve().parents[4]
    ownership = json.loads(
        (code_root / "configs/ci/report-ownership.json").read_bytes()
    )
    owner = next(
        row
        for row in ownership["owners"]
        if row["owner_id"]
        == "publication-replay/landclim-study-inputs/metadata-products"
    )
    seen: set[str] = set()
    original_tree = BoundedInputTree.read
    original_receipt = read_regular_file

    def track_tree(
        self: BoundedInputTree, path: Path, *, max_bytes: int | None = None
    ) -> bytes:
        seen.add(Path(path).absolute().relative_to(REPOSITORY).as_posix())
        return original_tree(self, path, max_bytes=max_bytes)

    def track_receipt(path: Path, *, max_bytes: int) -> bytes:
        seen.add(Path(path).absolute().relative_to(REPOSITORY).as_posix())
        return original_receipt(path, max_bytes=max_bytes)

    monkeypatch.setattr(BoundedInputTree, "read", track_tree)
    monkeypatch.setattr(predecessor, "read_regular_file", track_receipt)
    build_study_input_products(RAW, predecessor_receipt=PREDECESSOR)
    assert len(seen) == 10
    assert seen <= set(owner["producer_inputs"])
