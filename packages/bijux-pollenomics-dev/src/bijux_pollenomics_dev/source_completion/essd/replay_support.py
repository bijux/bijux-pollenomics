"""Verify the retained LandClim comparison against its distinct source owners."""

from __future__ import annotations

import csv
from decimal import Decimal, InvalidOperation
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
_TW2_IDENTITY = ("grid_id", "taxon", "metric", "window", "unit")
_TW2_VALUES = (
    "archive",
    "author_r",
    "installed_lra",
    "author_r_minus_archive",
    "installed_minus_archive",
    "installed_minus_author_r",
)
_TW2_COLUMNS = {*_TW2_IDENTITY, *_TW2_VALUES}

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


def _tw2_values(
    rows: list[dict[str, str]],
) -> dict[tuple[str, ...], tuple[Decimal, ...]]:
    indexed: dict[tuple[str, ...], tuple[Decimal, ...]] = {}
    for row in rows:
        if (
            set(row) != _TW2_COLUMNS
            or row["window"] != WINDOW
            or row["unit"] != "percentage_cover"
        ):
            raise ValueError("LandClim archive correspondence identity differs")
        key = tuple(row[column] for column in _TW2_IDENTITY)
        if key in indexed:
            raise ValueError("LandClim archive correspondence identity differs")
        try:
            values = tuple(Decimal(row[column]) for column in _TW2_VALUES)
        except (InvalidOperation, TypeError) as error:
            raise ValueError(
                "LandClim TW2 correspondence value is malformed"
            ) from error
        if not all(value.is_finite() for value in values):
            raise ValueError("LandClim TW2 correspondence value is nonfinite")
        indexed[key] = values
    return indexed


def _read_archive(
    archive_path: Path, crosswalk: Path
) -> dict[tuple[str, ...], Decimal]:
    if hashlib.sha256(archive_path.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise ValueError("LandClim published archive edition differs")
    taxa = [row["prepared"] for row in _rows(crosswalk)]
    with ZipFile(archive_path) as archive:
        means, errors, _ = _published_rows(archive, taxa)
    return {
        (grid, taxon, metric, WINDOW, "percentage_cover"): Decimal(values[taxon])
        for metric, table in (("mean", means), ("standard_error", errors))
        for grid, values in table.items()
        for taxon in taxa
    }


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
    correspondence, current_report = compare_window(
        current / "paper-correspondence.csv",
        current / "report.json",
        repository / _PUBLISHED / "paper-correspondence.csv",
        repository / _PUBLISHED / "report.json",
        crosswalk,
    )
    retained = repository / _PROVENANCE / "paper-correspondence.csv"
    current_values = _tw2_values(correspondence)
    retained_values = _tw2_values(_rows(retained))
    archive_values = _read_archive(repository / _ARCHIVE, crosswalk)
    if any(
        {key: values[0] for key, values in rows.items()} != archive_values
        for rows in (current_values, retained_values)
    ):
        raise ValueError("LandClim archive correspondence values differ")
    # The qualified author capsule supplies the same input precision as the retained
    # TW2 product. The independently rounded publication route has its own bounds.
    if current_values != retained_values:
        raise ValueError("LandClim retained TW2 values or signed differences differ")

    provenance_report = repository / _PROVENANCE / "report.json"
    retained_report = json.loads(provenance_report.read_text())
    if retained_report != current_report:
        raise ValueError("LandClim retained TW2 provenance report differs")
    envelopes, _ = compare_envelopes(retained, provenance_report)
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
