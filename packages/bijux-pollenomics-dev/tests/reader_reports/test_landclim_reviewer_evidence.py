"""Check that portable reviewer evidence preserves its scientific source."""

import csv
import hashlib
import io
from pathlib import Path

import pytest

from bijux_pollenomics_dev.reader_reports import landclim_evidence as evidence
from bijux_pollenomics_dev.reader_reports.landclim_evidence import verify_evidence

ROOT = Path(__file__).resolve().parents[4]
STUDY = ROOT / "reports/science/swedish-landscape-history"


def inputs() -> tuple[bytes, bytes, bytes, bytes]:
    return (
        (STUDY / "paired-source-cells.csv").read_bytes(),
        (STUDY / "trajectories.csv").read_bytes(),
        (STUDY / "figures/recent-trajectories.svg").read_bytes(),
        (STUDY / "agricultural-indicators/trajectories.csv").read_bytes(),
    )


def test_original_source_cells_and_fixed_figure_agree() -> None:
    result = verify_evidence(*inputs())
    assert result["grid_count"] == 8
    assert result["changes_pp"]["OL"] == pytest.approx(-11.3156570213, abs=1e-8)
    assert result["changes_pp"]["AL"] == pytest.approx(-3.1178531211, abs=1e-8)


def test_missing_window_and_swapped_cereal_components_refuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cells, trajectories, figure, components = inputs()
    rows = list(csv.DictReader(io.StringIO(cells.decode())))
    header = list(rows[0])

    def data(values: list[dict[str, str]]) -> bytes:
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(stream, fieldnames=header, lineterminator="\n")
        writer.writeheader()
        writer.writerows(values)
        return stream.getvalue().encode()

    missing = data(rows[:-1])
    monkeypatch.setattr(evidence, "SOURCE_SHA", hashlib.sha256(missing).hexdigest())
    with pytest.raises(ValueError, match="membership"):
        verify_evidence(missing, trajectories, figure, components)
    rows[0]["Secale"], rows[0]["Cerealia.t"] = rows[0]["Cerealia.t"], rows[0]["Secale"]
    swapped = data(rows)
    monkeypatch.setattr(evidence, "SOURCE_SHA", hashlib.sha256(swapped).hexdigest())
    with pytest.raises(ValueError, match="component source tokens"):
        verify_evidence(swapped, trajectories, figure, components)
    rows[0]["AL"] = "99"
    inconsistent = data(rows)
    monkeypatch.setattr(
        evidence, "SOURCE_SHA", hashlib.sha256(inconsistent).hexdigest()
    )
    with pytest.raises(ValueError, match="cereal components"):
        verify_evidence(inconsistent, trajectories, figure, components)


def test_modified_plotted_line_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    cells, trajectories, figure, components = inputs()
    assert b"M 754.02 187.179355" in figure
    altered = figure.replace(b"M 754.02 187.179355", b"M 754.02 187.279355", 1)
    monkeypatch.setattr(evidence, "FIGURE_SHA", hashlib.sha256(altered).hexdigest())
    with pytest.raises(ValueError, match="plotted value"):
        verify_evidence(cells, trajectories, altered, components)


def test_paper_supplement_carries_independently_verifiable_inputs(
    tmp_path: Path,
) -> None:
    import json
    import subprocess
    import sys

    from bijux_pollenomics_dev.reader_reports.landclim_evidence import write_evidence

    output = tmp_path / "evidence"
    receipt = write_evidence(ROOT, output)
    observed = subprocess.run(
        [sys.executable, str(output / "verify.py")],
        cwd=output,
        text=True,
        capture_output=True,
        check=True,
    )
    assert json.loads(observed.stdout)["grid_count"] == 8
    assert (
        receipt["figure_sha256"]
        == "9eac121672532a7d5c349a564b2010c4d2c352a9e849390628f1c5be794f3147"
    )
    assert "CC BY 4.0" in (output / "README.md").read_text()


def test_supplement_cannot_be_attached_to_an_unrelated_paper(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.reader_reports.export import ExportError, export_reports

    with pytest.raises(ExportError, match="matching paper"):
        export_reports(
            ROOT,
            "reports/science/paper-accounts.csv",
            tmp_path / "export",
            paper_id="local-love-theory",
            include_landclim_evidence=True,
        )


def test_verifier_from_another_checkout_refuses(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="does not belong"):
        evidence.write_evidence(tmp_path, tmp_path / "packet")


def test_missing_support_cannot_be_filled_or_hidden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cells, trajectories, figure, components = inputs()
    rows = list(csv.DictReader(io.StringIO(trajectories.decode())))
    missing = next(
        r
        for r in rows
        if r["band_count"] == "5"
        and r["band_index"] == "3"
        and r["policy"] == "fixed_recent"
        and r["weighting"] == "area"
        and r["source_window"] == "0-100 BP"
    )
    missing["count"] = "1"
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    changed = stream.getvalue().encode()
    monkeypatch.setattr(evidence, "TRAJECTORY_SHA", hashlib.sha256(changed).hexdigest())
    with pytest.raises(ValueError, match="missing fixed-support"):
        verify_evidence(cells, changed, figure, components)
    monkeypatch.setattr(
        evidence, "TRAJECTORY_SHA", hashlib.sha256(trajectories).hexdigest()
    )
    hidden = figure.replace(b"No common valid grids", b"All common valid grids")
    monkeypatch.setattr(evidence, "FIGURE_SHA", hashlib.sha256(hidden).hexdigest())
    with pytest.raises(ValueError, match="hides the fixed-support gap"):
        verify_evidence(cells, trajectories, hidden, components)
