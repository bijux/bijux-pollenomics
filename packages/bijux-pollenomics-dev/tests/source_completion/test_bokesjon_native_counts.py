"""Guard Bökesjön explicit counts, fractional depths and missing rows."""

from __future__ import annotations

from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion import bokesjon_native_counts as subject
from bijux_pollenomics_dev.source_completion.bokesjon_native_counts import (
    _source_samples,
    _workbook,
    compare_cells,
)

REPOSITORY = Path(__file__).resolve().parents[4]
SOURCE = (
    Path(
        os.environ.get(
            "BIJUX_POLLENOMICS_SOURCE_ROOT",
            REPOSITORY.parent / "-bijux-pollenomics-data",
        )
    )
    / "landclim/rootsi-workbooks/rootsi/BOKE.xls"
)
GOVERNED = (
    REPOSITORY / "docs/report/source-relations/neotoma/boke-native-correspondence"
)


def _inputs() -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    workbook: list[dict[str, object]] = [
        {
            "sample_depth_label": 207.5,
            "age_label": 10.02,
            "counts": {"Pediastrum": 3, "Betula": 1},
        },
        {
            "sample_depth_label": 12.0,
            "age_label": 20.0,
            "counts": {"Pediastrum": 0, "Betula": 5},
        },
    ]

    def age(value: float) -> list[dict[str, object]]:
        return [
            {
                "chronologyid": 38422,
                "chronologyname": "LANDCLIM",
                "agetype": "Calibrated radiocarbon years BP",
                "age": value,
                "ageolder": None,
                "ageyounger": None,
            }
        ]

    samples: list[dict[str, object]] = [
        {
            "sampleid": 1,
            "depth": 207.5,
            "ages": age(10.0),
            "datum": [
                {
                    "variablename": "Pediastrum",
                    "value": 2,
                    "units": "NISP",
                    "element": "pollen",
                    "elementtype": "pollen",
                }
            ],
        },
        {
            "sampleid": 2,
            "depth": 12,
            "ages": age(20),
            "datum": [{"variablename": "Betula", "value": 5, "units": "NISP"}],
        },
    ]
    return workbook, samples


def test_fractional_depth_keeps_discrepancy_and_absent_source_distinct() -> None:
    workbook, samples = _inputs()
    cells, report = compare_cells(["Pediastrum", "Betula"], workbook, samples)
    assert len(cells) == 4
    assert report["cell_status_counts"] == {
        "absent_source_workbook_positive": 1,
        "absent_source_workbook_zero": 1,
        "explicit_agreement": 1,
        "explicit_difference": 1,
        "explicit_neotoma_mass": 7,
        "workbook_mass_on_explicit_pairs": 8,
    }
    assert report["max_absolute_numeric_age_label_difference"] == pytest.approx(0.02)
    assert report["age_labels_within_0_05_of_neotoma"] == 2
    assert report["lra_admitted_samples"] == 0


@pytest.mark.parametrize(
    ("workbook_age", "source_age", "within"),
    [
        (2700.05, Decimal("2700.0"), 2),
        (2700.0500001, Decimal("2700.0"), 1),
        (2700.0, Decimal("2700.05"), 2),
        (2700.0, Decimal("2700.0500001"), 1),
        (2700.0, Decimal("2700.050000000000000001"), 1),
        (2700.0, Decimal("2700.049999999999999999"), 2),
        (-2700.05, Decimal("-2700.0"), 2),
        (-2700.0500001, Decimal("-2700.0"), 1),
    ],
)
def test_decimal_age_threshold_is_inclusive_without_model_equivalence(
    workbook_age: float, source_age: Decimal, within: int
) -> None:
    workbook, samples = _inputs()
    workbook[0]["age_label"] = workbook_age
    ages = samples[0]["ages"]
    assert isinstance(ages, list)
    ages[0]["age"] = source_age
    _, summary = compare_cells(["Pediastrum", "Betula"], workbook, samples)
    assert summary["age_labels_within_0_05_of_neotoma"] == within
    assert summary["age_model_identity"] == "not_established"


def test_equal_age_from_another_chronology_is_not_merged() -> None:
    workbook, samples = _inputs()
    ages = samples[0]["ages"]
    assert isinstance(ages, list)
    ages[0]["chronologyid"] = 38423
    with pytest.raises(ValueError, match="age claim differs"):
        compare_cells(["Pediastrum", "Betula"], workbook, samples)


@pytest.mark.parametrize("age", [Decimal("1e-1000000"), Decimal("1." + "2" * 257)])
def test_age_decimal_representation_is_bounded(age: Decimal) -> None:
    workbook, samples = _inputs()
    ages = samples[0]["ages"]
    assert isinstance(ages, list)
    ages[0]["age"] = age
    with pytest.raises(ValueError, match="precision exceeds"):
        compare_cells(["Pediastrum", "Betula"], workbook, samples)


def test_pinned_json_reader_preserves_age_decimal_values() -> None:
    root = Path(os.environ.get("BIJUX_BOKESJON_REPOSITORY", str(REPOSITORY)))
    source = root / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
    if not source.is_file():
        pytest.skip("retained public Neotoma source is not available")
    samples = _source_samples(source)
    assert any(
        isinstance(age["age"], Decimal) for sample in samples for age in sample["ages"]
    )
    raw = json.loads(source.read_bytes())
    original = next(
        row["site"]["collectionunit"]["dataset"]["samples"]
        for row in raw["rows"]
        if row["site"]["dataset"]["datasetid"] == 54001
    )
    for sample in samples:
        for age in sample["ages"]:
            if isinstance(age["age"], Decimal):
                age["age"] = float(age["age"])
    assert samples == original


def test_public_source_reader_does_not_reopen_after_identity_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(os.environ.get("BIJUX_BOKESJON_REPOSITORY", str(REPOSITORY)))
    path = root / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
    if not path.is_file():
        pytest.skip("retained public Neotoma source is not available")
    expected = _source_samples(path)[0]["ages"][0]["age"]
    raw = json.loads(path.read_bytes())
    owner = next(
        row["site"]["collectionunit"]["dataset"]["samples"][0]
        for row in raw["rows"]
        if row["site"]["dataset"]["datasetid"] == 54001
    )
    owner["ages"][0]["age"] += 100
    replacement = json.dumps(raw)
    original = Path.read_text
    monkeypatch.setattr(
        Path,
        "read_text",
        lambda self, *args, **kwargs: (
            replacement if self == path else original(self, *args, **kwargs)
        ),
    )
    assert _source_samples(path)[0]["ages"][0]["age"] == expected


def test_workbook_parser_receives_the_identified_synthetic_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "synthetic.xls"
    path.write_bytes(b"identified")
    monkeypatch.setattr(
        subject, "WORKBOOK_SHA256", hashlib.sha256(b"identified").hexdigest()
    )
    original = Path.read_bytes
    calls = 0

    def substituted(self: Path) -> bytes:
        nonlocal calls
        if self == path:
            calls += 1
            return b"identified" if calls == 1 else b"substituted"
        return original(self)

    class Seen(Exception):
        pass

    class FakeParser:
        def open_workbook(self, *, file_contents: bytes, formatting_info: bool) -> None:
            assert formatting_info
            raise Seen(file_contents)

    monkeypatch.setattr(Path, "read_bytes", substituted)
    monkeypatch.setattr(subject, "parser", lambda: FakeParser())
    with pytest.raises(Seen) as error:
        _workbook(path)
    assert error.value.args == (b"identified",)


def test_capture_refuses_wrong_digest_and_oversize(tmp_path: Path) -> None:
    path = tmp_path / "synthetic"
    path.write_bytes(b"small")
    with pytest.raises(ValueError, match="identity"):
        subject._capture(path, "0" * 64, "identity")
    with path.open("wb") as stream:
        stream.truncate(32 * 1024 * 1024 + 1)
    with pytest.raises(ValueError, match="exceeds"):
        subject._capture(path, "0" * 64, "identity")


def test_capture_refuses_symlink_and_fifo(tmp_path: Path) -> None:
    target = tmp_path / "target"
    target.write_bytes(b"synthetic")
    link = tmp_path / "link"
    link.symlink_to(target)
    with pytest.raises(ValueError, match="regular"):
        subject._capture(link, "0" * 64, "identity")
    fifo = tmp_path / "fifo"
    os.mkfifo(fifo)
    with pytest.raises(ValueError, match="regular"):
        subject._capture(fifo, "0" * 64, "identity")


def test_fractional_depth_and_ambiguous_rows_remain_json_serializable() -> None:
    workbook, samples = _inputs()
    datum = samples[0]["datum"]
    assert isinstance(datum, list)
    datum.append(
        {
            "variablename": "Pediastrum",
            "value": 1.25,
            "units": "NISP",
            "element": "stomate",
            "elementtype": "stomate",
        }
    )
    cells, _ = compare_cells(["Pediastrum", "Betula"], workbook, samples)
    row = next(cell for cell in cells if cell["status"] == "ambiguous_source_duplicate")
    assert len(json.loads(str(row["ambiguous_source_values"]))) == 2


def test_retained_source_replays_governed_numeric_alignment() -> None:
    if not SOURCE.is_file():
        pytest.skip("Private Rootsi workbook is not installed")
    taxa, rows = _workbook(SOURCE)
    samples = _source_samples(
        REPOSITORY / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json"
    )
    _, summary = compare_cells(taxa, rows, samples)
    governed = json.loads((GOVERNED / "report.json").read_text())
    assert summary["age_labels_within_0_05_of_neotoma"] == 52
    difference = summary["max_absolute_numeric_age_label_difference"]
    assert isinstance(difference, (int, float))
    assert difference < 0.05
    assert summary == {key: governed[key] for key in summary}


def test_invalid_count_unit_and_depth_axis_refuse() -> None:
    workbook, samples = _inputs()
    datum = samples[0]["datum"]
    assert isinstance(datum, list)
    first_datum = datum[0]
    assert isinstance(first_datum, dict)
    first_datum["units"] = "percent"
    with pytest.raises(ValueError, match="no NISP count unit"):
        compare_cells(["Pediastrum", "Betula"], workbook, samples)
    first_datum["units"] = "NISP"
    workbook[0]["sample_depth_label"] = 208.5
    with pytest.raises(ValueError, match="depth axes differ"):
        compare_cells(["Pediastrum", "Betula"], workbook, samples)


def test_repeated_source_name_keeps_distinct_elements() -> None:
    workbook, samples = _inputs()
    datum = samples[0]["datum"]
    assert isinstance(datum, list)
    datum.append(
        {
            "variablename": "Pediastrum",
            "value": 1,
            "units": "NISP",
            "element": "colony",
            "elementtype": "colony",
        }
    )
    cells, report = compare_cells(["Pediastrum", "Betula"], workbook, samples)
    selected = next(
        row
        for row in cells
        if row["sample_depth_label"] == 207.5
        and row["taxon_exact_label"] == "Pediastrum"
    )
    assert selected["status"] == "ambiguous_source_duplicate"
    assert selected["neotoma_explicit_nisp"] == ""
    statuses = report["cell_status_counts"]
    assert isinstance(statuses, dict)
    assert statuses["ambiguous_source_duplicate"] == 1


def test_repository_root_exposes_the_retained_correspondence_report() -> None:
    """Verify the actual repository locator without reading a private workbook."""
    assert (REPOSITORY / "configs/ci/report-ownership.json").is_file()
    assert GOVERNED.is_relative_to(REPOSITORY / "docs/report")
    assert (GOVERNED / "report.json").is_file()
