"""Reconcile recorded sequence totals, marked windows and Nordic exports."""

import csv
from dataclasses import dataclass
import hashlib
from io import StringIO
import json
from pathlib import Path

from bijux_pollenomics.collection.sources.landclim.sites import parse_int

from .records import Sequence, workbook_sequences

_WORKBOOK = "data/landclim/raw/landclim_ii_site_metadata.xlsx"
_CSV = "data/landclim/normalized/nordic_pollen_site_sequences.csv"
_GEOJSON = "data/landclim/normalized/nordic_pollen_site_sequences.geojson"
_PREFIX = "937075:"


@dataclass(frozen=True, slots=True)
class SequenceDifference:
    """Two source declarations and the minimum edits under a count-only scenario."""

    source_id: str
    sequence: str
    country: str
    grid: str
    reported: int
    marked: tuple[str, ...]
    missing_flags: tuple[str, ...]
    exported_count: int | None
    minimum_changes: int
    possibly_reassigned: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SequenceReconciliation:
    """Keep workbook and projected counts distinct with exact source identities."""

    workbook_rows: int
    exported_rows: int
    missing_reported_totals: int
    differences: tuple[SequenceDifference, ...]
    input_sha256: dict[str, str]


def reconcile(
    workbook: bytes, csv_data: bytes, geojson: bytes
) -> SequenceReconciliation:
    """Bind current exports to unique workbook sequences and quantify differences.

    When a reported total is lower than the mark count, the smallest possible
    edit removes exactly the excess marks. Each marked window can be removed
    in some minimum edit. The analogous addition applies when the total is
    higher, with any original missing flag retained as such. This is a
    count-only sensitivity exercise on the 25 named windows.
    """
    native = workbook_sequences(workbook)
    by_id: dict[str, list[Sequence]] = {}
    for row in native:
        by_id.setdefault(_PREFIX + row.sequence, []).append(row)
    csv_counts: dict[str, int] = {}
    for csv_row in csv.DictReader(StringIO(csv_data.decode())):
        identity = csv_row["record_id"]
        if not identity.startswith(_PREFIX):
            continue
        if identity in csv_counts or len(by_id.get(identity, ())) != 1:
            raise ValueError("Nordic CSV sequence identity is duplicate or ambiguous")
        count = parse_int(csv_row["record_count"])
        source = by_id[identity][0]
        if count is None or count != max(parse_int(source.total) or 0, 1):
            raise ValueError(
                "Nordic CSV legacy record count differs from workbook projection"
            )
        csv_counts[identity] = count
    features = json.loads(geojson)
    if features.get("type") != "FeatureCollection":
        raise ValueError("Nordic sequence GeoJSON collection differs")
    geo_counts: dict[str, int] = {}
    for record in features["features"]:
        properties = record["properties"]
        identity = properties["record_id"]
        if not identity.startswith(_PREFIX):
            continue
        if identity in geo_counts or type(properties["record_count"]) is not int:
            raise ValueError("Invalid Nordic GeoJSON projected sequence")
        geo_counts[identity] = properties["record_count"]
    if csv_counts != geo_counts or not csv_counts:
        raise ValueError("Nordic sequence CSV and GeoJSON identities or counts differ")
    differences = []
    missing = 0
    for row in native:
        if any(flag not in {"L", "B", "", "-"} for flag in row.flags.values()):
            raise ValueError("Unrecognized native window flag")
        total = parse_int(row.total)
        if total is None:
            missing += 1
            continue
        if not 0 <= total <= len(row.flags):
            raise ValueError("Reported total outside the workbook window roster")
        marked = tuple(w for w, flag in row.flags.items() if flag in {"L", "B"})
        if total == len(marked):
            continue
        candidates = (
            marked
            if total < len(marked)
            else tuple(w for w in row.flags if w not in marked)
        )
        differences.append(
            SequenceDifference(
                row.source_id,
                row.sequence,
                row.country,
                row.grid,
                total,
                marked,
                tuple(w for w, flag in row.flags.items() if not flag),
                csv_counts.get(_PREFIX + row.sequence),
                abs(total - len(marked)),
                candidates,
            )
        )
    return SequenceReconciliation(
        len(native),
        len(csv_counts),
        missing,
        tuple(differences),
        {
            path: hashlib.sha256(data).hexdigest()
            for path, data in (
                (_WORKBOOK, workbook),
                (_CSV, csv_data),
                (_GEOJSON, geojson),
            )
        },
    )


def replay(repository: Path) -> SequenceReconciliation:
    """Reopen the native workbook and both maintained Nordic exports."""
    return reconcile(
        (repository / _WORKBOOK).read_bytes(),
        (repository / _CSV).read_bytes(),
        (repository / _GEOJSON).read_bytes(),
    )
