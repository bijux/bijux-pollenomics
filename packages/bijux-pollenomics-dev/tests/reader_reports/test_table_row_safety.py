"""Reject table rows that cannot safely fit in reader PDF pages."""

from pathlib import Path
import shutil
import subprocess
import xml.etree.ElementTree as ET

import pytest

from bijux_pollenomics_dev.reader_reports.render import ReportRenderer, document_latex


def test_oversized_table_row_is_refused_before_pdf_is_accepted(tmp_path: Path) -> None:
    compiler = shutil.which("xelatex")
    if compiler is None:
        pytest.skip("XeLaTeX is required to exercise PDF output")
    report = tmp_path / "paper.md"
    report.write_text("# Paper\n", encoding="utf-8")
    markdown = (
        "## Scope\n\n| Name | Details |\n| --- | --- |\n| A | "
        + "oversized words " * 1000
        + " |\n"
    )
    rendered = ReportRenderer(tmp_path, report, "a" * 40).render(markdown)
    (tmp_path / "report.tex").write_text(
        document_latex(rendered.latex, "Paper", "paper.md", "0" * 64), encoding="utf-8"
    )
    result = subprocess.run(
        [compiler, "-interaction=nonstopmode", "-halt-on-error", "report.tex"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode != 0, "oversized table row compiled successfully"
    assert "Table row exceeds safe page height" in result.stdout


@pytest.mark.parametrize("columns", [2, 5])
def test_ordinary_linked_table_preserves_text_and_annotations(
    tmp_path: Path, columns: int
) -> None:
    compiler = shutil.which("xelatex")
    pdftext = shutil.which("pdftotext")
    pdfinfo = shutil.which("pdfinfo")
    if compiler is None or pdftext is None or pdfinfo is None:
        pytest.skip("XeLaTeX and Poppler are required to inspect PDF content")
    report = tmp_path / "paper.md"
    report.write_text("# Paper\n", encoding="utf-8")
    header = "| " + " | ".join(["Header"] * columns) + " |\n"
    separator = "| " + " | ".join(["---"] * columns) + " |\n"
    cells = [
        "[Body link](https://example.org/body?q=long_value)",
        "Unique body marker",
    ] + ["value"] * (columns - 2)
    markdown = (
        "### [Linked heading](https://example.org/heading)\n\n"
        + header
        + separator
        + "| "
        + " | ".join(cells)
        + " |\n"
    )
    rendered = ReportRenderer(tmp_path, report, "a" * 40).render(markdown)
    (tmp_path / "report.tex").write_text(
        document_latex(rendered.latex, "Paper", "paper.md", "0" * 64), encoding="utf-8"
    )
    result = subprocess.run(
        [compiler, "-interaction=nonstopmode", "-halt-on-error", "report.tex"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout
    text = subprocess.check_output(
        [pdftext, "-layout", "report.pdf", "-"], cwd=tmp_path, text=True
    )
    assert text.count("Linked heading") == 1
    assert text.count("Unique body marker") == 1
    urls = subprocess.check_output(
        [pdfinfo, "-url", "report.pdf"], cwd=tmp_path, text=True
    )
    assert urls.count("https://example.org/heading") == 1
    assert urls.count("https://example.org/body?q=long_value") == 1


def test_continued_table_keeps_every_row(tmp_path: Path) -> None:
    compiler = shutil.which("xelatex")
    pdftext = shutil.which("pdftotext")
    if compiler is None or pdftext is None:
        pytest.skip("XeLaTeX and Poppler are required to inspect PDF content")
    report = tmp_path / "paper.md"
    report.write_text("# Paper\n", encoding="utf-8")
    rows = "".join(f"| Marker{i:03d} | short value |\n" for i in range(100))
    markdown = "## Scope\n\n| Header | Value |\n| --- | --- |\n" + rows
    rendered = ReportRenderer(tmp_path, report, "a" * 40).render(markdown)
    (tmp_path / "report.tex").write_text(
        document_latex(rendered.latex, "Paper", "paper.md", "0" * 64), encoding="utf-8"
    )
    result = subprocess.run(
        [compiler, "-interaction=nonstopmode", "-halt-on-error", "report.tex"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout
    text = subprocess.check_output(
        [pdftext, "-layout", "report.pdf", "-"], cwd=tmp_path, text=True
    )
    assert text.count("Scope") == 1
    assert text.count("Header") >= 2
    assert all(text.count(f"Marker{i:03d}") == 1 for i in range(100))


@pytest.mark.parametrize("where", ["heading", "header", "five-column-body"])
def test_oversized_heading_header_and_narrow_row_refuse(
    tmp_path: Path, where: str
) -> None:
    compiler = shutil.which("xelatex")
    if compiler is None:
        pytest.skip("XeLaTeX is required to exercise PDF output")
    report = tmp_path / "paper.md"
    report.write_text("# Paper\n", encoding="utf-8")
    huge = "extended unbounded content " * 1000
    if where == "heading":
        markdown = "## " + huge + "\n\n| Header | Value |\n| --- | --- |\n| a | b |\n"
    elif where == "header":
        markdown = "| " + huge + " | Header |\n| --- | --- |\n| a | b |\n"
    else:
        markdown = (
            "| A | B | C | D | E |\n| --- | --- | --- | --- | --- |\n| a | "
            + huge
            + " | c | d | e |\n"
        )
    rendered = ReportRenderer(tmp_path, report, "a" * 40).render(markdown)
    (tmp_path / "report.tex").write_text(
        document_latex(rendered.latex, "Paper", "paper.md", "0" * 64), encoding="utf-8"
    )
    result = subprocess.run(
        [compiler, "-interaction=nonstopmode", "-halt-on-error", "report.tex"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode != 0
    assert "Table row exceeds safe page height" in result.stdout


def test_near_boundary_row_is_complete_or_explicitly_refused(tmp_path: Path) -> None:
    compiler = shutil.which("xelatex")
    pdftext = shutil.which("pdftotext")
    if compiler is None or pdftext is None:
        pytest.skip("XeLaTeX and Poppler are required to inspect PDF content")
    report = tmp_path / "paper.md"
    report.write_text("# Paper\n", encoding="utf-8")

    def compile_count(count: int) -> tuple[subprocess.CompletedProcess[str], Path]:
        case = tmp_path / f"case-{count}"
        case.mkdir()
        cells = " ".join(f"Word{i:04d}" for i in range(count))
        markdown = (
            "## Scope\n\n| Header | Value |\n| --- | --- |\n| A | " + cells + " |\n"
        )
        rendered = ReportRenderer(tmp_path, report, "a" * 40).render(markdown)
        (case / "report.tex").write_text(
            document_latex(rendered.latex, "Paper", "paper.md", "0" * 64),
            encoding="utf-8",
        )
        result = subprocess.run(
            [compiler, "-interaction=nonstopmode", "-halt-on-error", "report.tex"],
            cwd=case,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        return result, case

    low, high = 1, 1000
    low_result, low_case = compile_count(low)
    high_result, _ = compile_count(high)
    assert low_result.returncode == 0, low_result.stdout
    assert (
        high_result.returncode != 0
        and "Table row exceeds safe page height" in high_result.stdout
    )
    while high - low > 1:
        middle = (low + high) // 2
        result, case = compile_count(middle)
        if result.returncode == 0:
            low, low_case = middle, case
        else:
            assert "Table row exceeds safe page height" in result.stdout
            high = middle
    text = subprocess.check_output(
        [pdftext, "-layout", "report.pdf", "-"], cwd=low_case, text=True
    )
    assert all(text.count(f"Word{i:04d}") == 1 for i in range(low))
    xml = subprocess.check_output([pdftext, "-bbox", "report.pdf", "-"], cwd=low_case)
    tree = ET.fromstring(xml)
    namespace = {"x": "http://www.w3.org/1999/xhtml"}
    seen: set[str] = set()
    for page in tree.findall(".//x:page", namespace):
        width, height = float(page.attrib["width"]), float(page.attrib["height"])
        for word in page.findall(".//x:word", namespace):
            if word.text and word.text.startswith("Word"):
                seen.add(word.text)
                assert (
                    0
                    <= float(word.attrib["xMin"])
                    <= float(word.attrib["xMax"])
                    <= width
                )
                assert (
                    0
                    <= float(word.attrib["yMin"])
                    <= float(word.attrib["yMax"])
                    <= height
                )
    assert seen == {f"Word{i:04d}" for i in range(low)}


def test_export_refuses_unbreakable_numeric_table_value(tmp_path: Path) -> None:
    import hashlib
    import os
    from pathlib import PurePosixPath

    from bijux_pollenomics_dev.reader_reports.export import ExportError, _compile_paper
    from bijux_pollenomics_dev.reader_reports.source import Paper

    if shutil.which("latexmk") is None or shutil.which("xelatex") is None:
        pytest.skip("XeLaTeX and latexmk are required to exercise PDF export")
    source = tmp_path / "paper.md"
    source.write_text(
        "# Paper\n\n| Header | Value |\n| --- | --- |\n| A | " + "1" * 500 + " |\n",
        encoding="utf-8",
    )
    data = source.read_bytes()
    paper = Paper(
        "paper",
        PurePosixPath("paper.md"),
        source,
        hashlib.sha256(data).hexdigest(),
        "",
        "",
    )
    output = tmp_path / "output"
    output.mkdir()
    with pytest.raises(ExportError, match="overfull horizontal box"):
        _compile_paper(tmp_path, paper, output, "a" * 40, "0", dict(os.environ))


def test_compiler_log_requires_regular_complete_output_and_rejects_split_overflow(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_dev.reader_reports.export import (
        ExportError,
        _validate_compiler_log,
    )

    log = tmp_path / "report.log"
    with pytest.raises(ExportError, match="regular compiler log"):
        _validate_compiler_log(log)
    log.write_bytes(b"not complete")
    with pytest.raises(ExportError, match="log is incomplete"):
        _validate_compiler_log(log)
    log.write_bytes(b"Output written on report.xdv (1 page).\n")
    _validate_compiler_log(log)
    log.write_bytes(
        b"x" * (65536 - 5) + b"Overfull \\hbox" + b"Output written on report.xdv"
    )
    with pytest.raises(ExportError, match="overfull horizontal box"):
        _validate_compiler_log(log)
    log.unlink()
    log.symlink_to(tmp_path / "missing")
    with pytest.raises(ExportError, match="regular compiler log"):
        _validate_compiler_log(log)
