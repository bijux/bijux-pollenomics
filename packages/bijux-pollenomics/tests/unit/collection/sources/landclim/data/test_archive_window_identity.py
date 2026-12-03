"""LandClim II archive inspection and readers agree on window identity."""

from pathlib import Path
from zipfile import ZipFile

import pytest

from bijux_pollenomics.collection.sources.landclim.catalog import (
    LANDCLIM_II_MEANS_DIRECTORY,
    LANDCLIM_II_STANDARD_ERRORS_DIRECTORY,
    inspect_landclim_ii_archive,
)
from bijux_pollenomics.collection.sources.landclim.collection.archive_identity import (
    build_landclim_archive_receipt,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory.contracts import (
    LandClimPublishedInventoryRefusal,
)
from bijux_pollenomics.collection.sources.landclim.published_inventory.source_rows import (
    _read_source_table,
)
from tests.support.workbooks import write_landclim_ii_zip


@pytest.mark.parametrize(
    "directory,kind",
    [
        (LANDCLIM_II_MEANS_DIRECTORY, "mean"),
        (LANDCLIM_II_STANDARD_ERRORS_DIRECTORY, "standard-error"),
    ],
)
def test_duplicate_window_member_is_refused_by_inspector_receipt_and_reader(
    tmp_path: Path, directory: str, kind: str
) -> None:
    path = tmp_path / "source.zip"
    write_landclim_ii_zip(
        path, [{"LCGRID_ID": "1", "lonDD": "17.5", "latDD": "59.5", "PICEA": "1"}]
    )
    with ZipFile(path, "a") as archive:
        original = next(
            name for name in archive.namelist() if name.startswith(directory + "TW1.")
        )
        archive.writestr(
            original.replace("TW1.", "alternate-TW1."), archive.read(original)
        )

    with pytest.raises(ValueError, match="repeat"):
        inspect_landclim_ii_archive(path)
    with pytest.raises(ValueError, match="repeat"):
        build_landclim_archive_receipt(path)
    with (
        ZipFile(path) as archive,
        pytest.raises(LandClimPublishedInventoryRefusal, match="repeat"),
    ):
        _read_source_table(
            archive,
            prefix=directory,
            value_kind=kind,
            require_nonnegative=kind == "standard-error",
        )


def test_documented_window_structure_has_one_member_per_window(tmp_path: Path) -> None:
    path = tmp_path / "source.zip"
    write_landclim_ii_zip(path, [])
    summary = inspect_landclim_ii_archive(path)
    receipt = build_landclim_archive_receipt(path)
    assert summary["mean_file_count"] == receipt["mean_file_count"] == 25
    assert (
        summary["standard_error_file_count"]
        == receipt["standard_error_file_count"]
        == 25
    )
    assert summary["time_windows"] == receipt["time_windows"]
