"""Selected annotation fields must have a single source ordinal."""

import csv
from pathlib import Path
import runpy

import pytest

from bijux_pollenomics.adna.species.homo_sapiens import (
    iter_homo_sapiens_samples_from_anno,
)
from bijux_pollenomics.adna.species.homo_sapiens.materialization import (
    load_aadr_source_table,
)

AADR_HEADER = runpy.run_path(
    str(Path(__file__).resolve().parents[5] / "support/aadr.py")
)["AADR_HEADER"]

_HEADERS = AADR_HEADER.split("\t") + [
    "Date standard deviation in BP",
    "Method for Determining Date",
]
_VALUES = [
    "S1",
    "M1",
    "G1",
    "Uppsala",
    "Sweden",
    "59",
    "18",
    "P",
    "2022",
    "",
    "900",
    "AG",
    "F",
    "87",
    "Direct: IntCal20",
]


def _write(path: Path, headers: list[str], values: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream, delimiter="\t")
        writer.writerow(headers)
        writer.writerow(values)


def _runtime(path: Path):
    return list(
        iter_homo_sapiens_samples_from_anno(
            path,
            dataset_name="ho",
            source_release="v-test",
            source_family="AADR",
            record_modality="metadata_only",
            review_strength="curated_release_metadata",
            provenance_quality="release_manifest_pinned",
        )
    )


def _evidence(path: Path):
    return load_aadr_source_table(path, source_release="v-test", dataset_name="ho")


def test_selected_columns_are_unambiguous_in_both_consumers(tmp_path: Path) -> None:
    path = tmp_path / "panel.anno"
    for heading, value in (
        ("Date mean in BP", "4000"),
        ("Date mean in BP in years", "4000"),
        ("Latitude", "60"),
        ("Date standard deviation in BP", "87"),
        ("Method for Determining Date", "Direct: IntCal20"),
    ):
        for before in (False, True):
            headers = [heading, *_HEADERS] if before else [*_HEADERS, heading]
            values = [value, *_VALUES] if before else [*_VALUES, value]
            _write(path, headers, values)
            for consumer in (_runtime, _evidence):
                with pytest.raises(ValueError, match="source columns are ambiguous"):
                    consumer(path)

    # v66 contains duplicate unselected ROH headings; they must remain lossless.
    headers = list(reversed(_HEADERS)) + ["Sum total of ROH segments >20cM"] * 2
    values = list(reversed(_VALUES)) + ["first", "second"]
    _write(path, headers, values)
    [sample] = _runtime(path)
    [row] = _evidence(path).rows
    assert (sample.time_start_bp, sample.time_end_bp) == (726, 1074)
    assert row.chronology.date_mean_bp_raw == "900"
    assert row.raw_tokens[-2:] == ("first", "second")
