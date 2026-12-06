"""The portable Marquer supplement preserves workbook values and limits."""

import json
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.reader_reports import marquer_evidence

ROOT = Path(__file__).resolve().parents[4]


def test_source_bound_packet_verifies_without_installed_packages(
    tmp_path: Path,
) -> None:
    output = tmp_path / "packet"
    receipt = marquer_evidence.write_evidence(ROOT, output)
    assert receipt["records"] == 2
    source = json.loads((output / "source-values.json").read_text())
    assert source["records"][0]["window"] == {
        "code": "14",
        "label": "5700-6200",
        "sheet": "Code time windows",
        "row": 15,
    }
    assert source["records"][1]["window"] == {
        "code": "8",
        "label": "2700-3200",
        "sheet": "Code time windows",
        "row": 9,
    }
    completed = subprocess.run(
        [sys.executable, "-I", str(output / "verify.py")],
        cwd=output,
        capture_output=True,
        text=True,
        check=True,
    )
    assert json.loads(completed.stdout)["records"] == 2
    assert "not an authoritative polygon" in (output / "README.md").read_text()


def test_altered_table_and_workbook_refuse(tmp_path: Path) -> None:
    output = tmp_path / "packet"
    marquer_evidence.write_evidence(ROOT, output)
    table = output / "source-values.json"
    original = table.read_text()
    row = json.loads(original)
    row["records"][0]["mean"]["value"] = "0.5"
    table.write_text(json.dumps(row))
    with pytest.raises(ValueError):
        marquer_evidence.verify_packet(output)
    table.write_text(original)
    workbook = output / "marquer-workbook.xlsx"
    workbook.write_bytes(workbook.read_bytes() + b"changed")
    with pytest.raises(ValueError):
        marquer_evidence.verify_packet(output)


def test_source_owner_from_another_checkout_refuses(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="checkout"):
        marquer_evidence.write_evidence(tmp_path, tmp_path / "packet")


def test_marquer_requires_the_existing_landclim_supplement(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.reader_reports.export import ExportError, export_reports

    with pytest.raises(ExportError, match="requires the LandClim supplement"):
        export_reports(
            ROOT,
            "reports/science/paper-accounts.csv",
            tmp_path / "export",
            paper_id="landclim-regional-reconstruction",
            include_marquer_evidence=True,
        )


def test_rehashed_workbook_change_cannot_match_frozen_table(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import io
    from zipfile import ZipFile

    output = tmp_path / "packet"
    marquer_evidence.write_evidence(ROOT, output)
    workbook = output / "marquer-workbook.xlsx"
    destination = io.BytesIO()
    changed = False
    with ZipFile(workbook) as source, ZipFile(destination, "w") as target:
        for entry in source.infolist():
            value = source.read(entry.filename)
            if (
                entry.filename.startswith("xl/worksheets/")
                and b"0.44800099999999998" in value
            ):
                value = value.replace(b"0.44800099999999998", b"0.54800099999999998", 1)
                changed = True
            target.writestr(entry, value)
    assert changed
    payload = destination.getvalue()
    workbook.write_bytes(payload)
    monkeypatch.setattr(
        marquer_evidence, "WORKBOOK_SHA", hashlib.sha256(payload).hexdigest()
    )
    monkeypatch.setattr(marquer_evidence, "WORKBOOK_BYTES", len(payload))
    with pytest.raises(ValueError, match="source values differ"):
        marquer_evidence.verify_packet(output)


def test_bound_source_check_rejects_foreign_loaded_host_module(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.sources.landclim.time_windows import marquer
    from bijux_pollenomics_dev.reader_reports import export

    checked: list[Path] = []

    def accept(root: Path, revision: str, path: Path, digest: str) -> None:
        checked.append(path)

    monkeypatch.setattr(export, "_verify_revision_input", accept)
    closure = export._bound_marquer_modules(ROOT, "a" * 40)
    assert checked
    assert any(path.endswith("/marquer.py") for path in closure)
    monkeypatch.setattr(marquer, "__file__", str(tmp_path / "foreign.py"))
    with pytest.raises(export.ExportError, match="another checkout"):
        export._bound_marquer_modules(ROOT, "a" * 40)


def test_altered_window_label_is_not_accepted(tmp_path: Path) -> None:
    output = tmp_path / "packet"
    marquer_evidence.write_evidence(ROOT, output)
    table = output / "source-values.json"
    value = json.loads(table.read_text())
    value["records"][0]["window"]["label"] = "0-100"
    table.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="source values differ"):
        marquer_evidence.verify_packet(output)
