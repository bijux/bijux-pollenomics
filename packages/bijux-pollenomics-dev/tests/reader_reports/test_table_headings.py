"""Keep table headings with their first rows in reader exports."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.reader_reports.render import ReportRenderer


def renderer(tmp_path: Path) -> ReportRenderer:
    report = tmp_path / "reports/science/paper.md"
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("# Paper\n")
    return ReportRenderer(tmp_path, report, "a" * 40)


@pytest.mark.parametrize(
    ("prefix", "command"), [("##", "section"), ("###", "subsection")]
)
def test_adjacent_linked_heading_is_in_first_table_head_once(
    tmp_path: Path, prefix: str, command: str
) -> None:
    result = renderer(tmp_path).render(
        f"{prefix} [Evidence](https://example.org/evidence)\n\n"
        "| Item | Value |\n| --- | --- |\n| first | result |\n"
    )
    before, first = result.latex.split(r"\begin{longtable}", 1)
    first_head, rest = first.split(r"\endfirsthead", 1)
    heading = "\\" + command + r"*{\href{https://example.org/evidence}{Evidence}}"
    assert heading not in before
    assert heading in first_head
    assert heading not in rest
    assert result.external_link_count == 1


def test_nonadjacent_and_title_remain_outside_table(tmp_path: Path) -> None:
    markdown = "# Title\n\n## Scope\n\nText.\n\n| A | B |\n| --- | --- |\n| a | b |\n"
    latex = renderer(tmp_path).render(markdown).latex
    before, _ = latex.split(r"\begin{longtable}", 1)
    assert r"\begin{center}" in before
    assert r"\section*{Scope}" in before


def test_empty_table_keeps_adjacent_heading_in_first_head(tmp_path: Path) -> None:
    latex = renderer(tmp_path).render("## Scope\n\n| A | B |\n| --- | --- |\n").latex
    before, rest = latex.split(r"\begin{longtable}", 1)
    first_head, _ = rest.split(r"\endfirsthead", 1)
    assert r"\section*{Scope}" not in before
    assert r"\section*{Scope}" in first_head
