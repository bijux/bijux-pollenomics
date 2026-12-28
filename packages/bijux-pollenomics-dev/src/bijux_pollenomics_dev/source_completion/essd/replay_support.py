"""Verify the retained LandClim comparison against its distinct source owners."""

from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from bijux_pollenomics.collection.sources.landclim.collection.authority import (
    LANDCLIM_ARCHIVE_FILENAME,
    LANDCLIM_ASSET_DATASET_IDS,
)
from bijux_pollenomics_dev.essd_reproduction.published_window_alignment import (
    align_windows,
)
from bijux_pollenomics_dev.essd_reproduction.published_window_contract import (
    ARCHIVE_SHA256,
    WINDOW,
)
from bijux_pollenomics_dev.essd_reproduction.published_window_correspondence import (
    _published_rows,
)
from bijux_pollenomics_dev.essd_reproduction.published_window_provenance import (
    compare_window,
)
from bijux_pollenomics_dev.essd_reproduction.published_window_uncertainty import (
    compare_envelopes,
)
from bijux_pollenomics_dev.essd_reproduction.study_inputs import (
    validate_retained_study_input_products,
)

_REPLAY = Path("docs/report/publication-replay")
_RAW = Path("data/landclim/raw")
_PARITY = _REPLAY / "landclim-method-profile/reference/report.json"
_ALIGNMENT = _REPLAY / "landclim-window-alignment/window-correspondence.csv"
_ARCHIVE = _RAW / LANDCLIM_ARCHIVE_FILENAME
_PUBLISHED = _REPLAY / "landclim-published-window-correspondence"
_PROVENANCE = _REPLAY / "landclim-published-window-provenance"
_UNCERTAINTY = _REPLAY / "landclim-published-window-uncertainty/taxon-envelopes.csv"
_STUDY_INPUTS = _REPLAY / "landclim-study-inputs"
_PREDECESSOR_RECEIPT = Path("data/landclim/provenance/landclim-raw-predecessor.json")

PUBLIC_INPUTS = (
    _PARITY,
    _ALIGNMENT,
    _RAW / "landclim_sources.json",
    *(_RAW / name for name in sorted(LANDCLIM_ASSET_DATASET_IDS)),
    _PUBLISHED / "paper-correspondence.csv",
    _PUBLISHED / "report.json",
    _PROVENANCE / "paper-correspondence.csv",
    _PROVENANCE / "report.json",
    _PROVENANCE / "manifest.json",
    _UNCERTAINTY,
    _PREDECESSOR_RECEIPT,
    *(
        _STUDY_INPUTS / name
        for name in (
            "README.md",
            "manifest.json",
            "primary-source-crosswalk.csv",
            "records.jsonl",
            "refusals.csv",
            "report.json",
        )
    ),
)


def _rows(path: Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def _read_archive(
    archive_path: Path, crosswalk: Path, correspondence: list[dict[str, str]]
) -> None:
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("LandClim published archive edition differs")
    taxa = [row["prepared"] for row in _rows(crosswalk)]
    with ZipFile(archive_path) as archive:
        means, errors, _ = _published_rows(archive, taxa)
    expected = {
        (grid, taxon, metric): Decimal(values[taxon])
        for metric, table in (("mean", means), ("standard_error", errors))
        for grid, values in table.items()
        for taxon in taxa
    }
    observed: dict[tuple[str, str, str], Decimal] = {}
    for row in correspondence:
        key = (row["grid_id"], row["taxon"], row["metric"])
        if (
            key in observed
            or row["window"] != WINDOW
            or row["unit"] != "percentage_cover"
        ):
            raise ValueError("LandClim archive correspondence identity differs")
        observed[key] = Decimal(row["archive"])
    if observed != expected:
        raise ValueError("LandClim archive correspondence values differ")


def verify_support(
    repository: Path, author: Path, reference: Path, current: Path
) -> None:
    """Reopen recorded bounds, archive values, envelopes and the metadata census."""
    windows, _ = align_windows(
        author / "bins.csv",
        author / "TWlookup.csv",
        repository / _PARITY,
        repository / _PUBLISHED / "report.json",
    )
    if windows != _rows(repository / _ALIGNMENT) or [
        row["tw_index"]
        for row in windows
        if Decimal(row["author_start_bp"]) == Decimal(row["published_start_bp"])
        and Decimal(row["author_end_bp"]) == Decimal(row["published_end_bp"])
    ] != ["2"]:
        raise ValueError("LandClim recorded time-window correspondence differs")

    crosswalk = reference / "taxon-name-crosswalk.csv"
    correspondence, _ = compare_window(
        current / "paper-correspondence.csv",
        current / "report.json",
        repository / _PUBLISHED / "paper-correspondence.csv",
        repository / _PUBLISHED / "report.json",
        crosswalk,
    )
    _read_archive(repository / _ARCHIVE, crosswalk, correspondence)
    retained = repository / _PROVENANCE / "paper-correspondence.csv"
    retained_rows = _rows(retained)
    _read_archive(repository / _ARCHIVE, crosswalk, retained_rows)
    identity = ("grid_id", "taxon", "metric", "window", "unit")
    if {tuple(row[key] for key in identity) for row in correspondence} != {
        tuple(row[key] for key in identity) for row in retained_rows
    }:
        raise ValueError("LandClim current and retained TW2 support differs")

    envelopes, _ = compare_envelopes(retained, repository / _PROVENANCE / "report.json")
    if envelopes != _rows(repository / _UNCERTAINTY):
        raise ValueError("LandClim retained one-SE envelopes differ")

    products = validate_retained_study_input_products(
        repository / _RAW,
        repository / _STUDY_INPUTS,
        predecessor_receipt=repository / _PREDECESSOR_RECEIPT,
    )
    inventory = json.loads(products["report.json"])
    census = inventory["denominators"]
    if (
        census["publication_metadata_records"] != 1128
        or census["refusal_ledger_records"] != 4512
        or census["reproduction_ready_records"] != 0
    ):
        raise ValueError("LandClim metadata and historical access census differs")
