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
    reader = (output / "README.md").read_text()
    assert "CC BY 4.0" in reader
    assert "[0.000000, 28.418637]" in reader
    assert "spatial ranges" in reader
    assert receipt["ol_contrast_sd_bounds_pp"] == ["0.000000", "28.418637"]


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


def test_supplement_reads_explicit_study_outputs_and_refuses_changed_bytes(
    tmp_path: Path,
) -> None:
    """Rebuilt data reach the packet only when they match the retained identities."""
    sources = inputs()
    study = tmp_path / "study"
    figures = tmp_path / "figures"
    indicators = tmp_path / "indicators"
    for directory in (study, figures, indicators):
        directory.mkdir()
    (study / "trajectories.csv").write_bytes(sources[1])
    (figures / "recent-trajectories.svg").write_bytes(sources[2])
    (indicators / "trajectories.csv").write_bytes(sources[3])
    packet = tmp_path / "packet"
    evidence.write_evidence(
        ROOT, packet, study=study, figures=figures, indicators=indicators
    )
    assert (packet / "trajectories.csv").read_bytes() == sources[1]
    assert (packet / "recent-trajectories.svg").read_bytes() == sources[2]
    assert (packet / "component-trajectories.csv").read_bytes() == sources[3]
    for index, path in enumerate(
        (
            study / "trajectories.csv",
            figures / "recent-trajectories.svg",
            indicators / "trajectories.csv",
        ),
        start=1,
    ):
        original = path.read_bytes()
        path.write_bytes(original + b"changed")
        refused = tmp_path / f"refused-{index}"
        with pytest.raises(ValueError, match="input identity differs"):
            evidence.write_evidence(
                ROOT, refused, study=study, figures=figures, indicators=indicators
            )
        assert not refused.exists()
        path.write_bytes(original)


def test_partial_rebuilt_evidence_selection_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="all LandClim evidence directories"):
        evidence.write_evidence(ROOT, tmp_path / "refused", study=tmp_path)
    assert not (tmp_path / "refused").exists()


def test_cli_routes_all_rebuilt_evidence_directories(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import sys

    from bijux_pollenomics_dev.reader_reports import __main__ as cli

    received: dict[str, object] = {}

    def fake_export(*args: object, **kwargs: object) -> Path:
        received.update(kwargs)
        return tmp_path / "packet"

    monkeypatch.setattr(cli, "export_reports", fake_export)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "reader_reports",
            "--repository",
            str(ROOT),
            "--inventory",
            "inventory.csv",
            "--output",
            "artifacts/paper",
            "--paper-id",
            "landclim-regional-reconstruction",
            "--include-landclim-evidence",
            "--landclim-study",
            str(tmp_path / "study"),
            "--landclim-figures",
            str(tmp_path / "figures"),
            "--landclim-indicators",
            str(tmp_path / "indicators"),
        ],
    )
    cli.main()
    assert received["landclim_study"] == tmp_path / "study"
    assert received["landclim_figures"] == tmp_path / "figures"
    assert received["landclim_indicators"] == tmp_path / "indicators"
    monkeypatch.setattr(sys, "argv", sys.argv[:-2])
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2


def test_supplement_consumes_selected_source_tokens_and_refuses_bad_input(
    tmp_path: Path,
) -> None:
    cells, trajectories, figure, components = inputs()
    study, figures, indicators = (
        tmp_path / name for name in ("study", "figures", "indicators")
    )
    for directory in (study, figures, indicators):
        directory.mkdir()
    (study / "trajectories.csv").write_bytes(trajectories)
    (figures / "recent-trajectories.svg").write_bytes(figure)
    (indicators / "trajectories.csv").write_bytes(components)
    source = tmp_path / "source.csv"
    source.write_bytes(cells)
    packet = tmp_path / "packet"
    options = {
        "study": study,
        "figures": figures,
        "indicators": indicators,
        "source_tokens": source,
    }
    evidence.write_evidence(ROOT, packet, **options)
    assert (packet / "source-token-cells.csv").read_bytes() == cells
    source.write_bytes(cells + b"changed")
    with pytest.raises(ValueError, match="input identity differs"):
        evidence.write_evidence(ROOT, tmp_path / "altered", **options)
    source.unlink()
    with pytest.raises(ValueError, match="missing or unsafe"):
        evidence.write_evidence(ROOT, tmp_path / "missing", **options)
    with pytest.raises(ValueError, match="all LandClim evidence directories"):
        evidence.write_evidence(ROOT, tmp_path / "partial", source_tokens=source)
    assert not any(
        (tmp_path / name).exists() for name in ("altered", "missing", "partial")
    )


def test_cli_routes_source_token_file(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    import sys

    from bijux_pollenomics_dev.reader_reports import __main__ as cli

    received: dict[str, object] = {}

    def capture(*args: object, **kwargs: object) -> Path:
        received.update(kwargs)
        return tmp_path / "export"

    monkeypatch.setattr(cli, "export_reports", capture)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "reader_reports",
            "--repository",
            str(ROOT),
            "--inventory",
            "inventory.csv",
            "--output",
            "artifacts/paper",
            "--paper-id",
            "landclim-regional-reconstruction",
            "--include-landclim-evidence",
            "--landclim-study",
            str(tmp_path / "study"),
            "--landclim-figures",
            str(tmp_path / "figures"),
            "--landclim-indicators",
            str(tmp_path / "indicators"),
            "--landclim-source-tokens",
            str(tmp_path / "source.csv"),
        ],
    )
    cli.main()
    assert received["landclim_source_tokens"] == tmp_path / "source.csv"
    monkeypatch.setattr(
        sys,
        "argv",
        sys.argv[: sys.argv.index("--landclim-study")]
        + ["--landclim-source-tokens", str(tmp_path / "source.csv")],
    )
    with pytest.raises(SystemExit) as exc:
        cli.main()
    assert exc.value.code == 2


def test_exporter_refuses_source_tokens_without_rebuilt_directories(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.reader_reports.export import ExportError, export_reports

    with pytest.raises(ExportError, match="all LandClim evidence directories"):
        export_reports(
            ROOT,
            "reports/science/paper-accounts.csv",
            tmp_path / "export",
            paper_id="landclim-regional-reconstruction",
            include_landclim_evidence=True,
            landclim_source_tokens=tmp_path / "source.csv",
        )


def test_marginal_sd_bounds_cover_perfect_correlations() -> None:
    from fractions import Fraction

    bounds = evidence.marginal_sd_bounds
    assert bounds([(Fraction(1), "1"), (Fraction(-1), "1")]) == (
        Fraction(0),
        Fraction(2),
    )
    assert bounds([(Fraction(1), "3"), (Fraction(-1), "1")]) == (
        Fraction(2),
        Fraction(4),
    )
    assert bounds([(Fraction(1), "3"), (Fraction(-1), "2"), (Fraction(1), "1")]) == (
        Fraction(0),
        Fraction(6),
    )
    with pytest.raises(ValueError, match="standard error"):
        bounds([(Fraction(1), "")])
    with pytest.raises(ValueError, match="standard error"):
        bounds([(Fraction(1), "-1")])


def test_paired_ol_sd_bounds_use_source_standard_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cells, trajectories, figure, components = inputs()
    result = verify_evidence(cells, trajectories, figure, components)
    assert result["ol_contrast_sd_bounds_pp"] == ["0.000000", "28.418637"]
    assert result["ol_spatial_ranges_pp"] == {
        "100-350 BP": pytest.approx([33.8381901340672, 83.687672619345]),
        "0-100 BP": pytest.approx([26.1875918656277, 89.8378153551851]),
    }
    rows = list(csv.DictReader(io.StringIO(cells.decode())))
    rows[0]["OL_se"] = ""
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    missing = stream.getvalue().encode()
    monkeypatch.setattr(evidence, "SOURCE_SHA", hashlib.sha256(missing).hexdigest())
    with pytest.raises(ValueError, match="standard error"):
        verify_evidence(missing, trajectories, figure, components)
