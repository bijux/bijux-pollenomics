"""The benchmark comparison must preserve source support and refusal scope."""

from pathlib import Path

import pytest

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison import (
    southern_benchmark,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.southern_benchmark import (
    assess,
    window_relation,
)


def test_window_overlap_does_not_make_support_equal() -> None:
    assert window_relation((0, 100), (0, 100)) == "same_bounds"
    assert window_relation((0, 100), (0, 50)) == "overlap_not_equal"
    assert window_relation((0, 100), (50, 100)) == "overlap_not_equal"
    assert window_relation((0, 100), (100, 200)) == "no_positive_width_overlap"
    with pytest.raises(ValueError, match="increase"):
        window_relation((100, 0), (0, 50))


def test_actual_retained_case_remains_refused() -> None:
    root = Path(__file__).resolve().parents[6]
    result = assess(root)
    assert result["decision"] == "refused"
    assert result["retained_dataset"] == 54001
    assert result["retained_operation"] == "reveals"
    assert result["retained_taxa"] == ["Betula", "Fraxinus", "Ulmus"]
    assert result["retained_window_bp"] == [0, 100]
    assert [x["relation"] for x in result["selected_article_windows"]].count(
        "overlap_not_equal"
    ) == 2
    assert not any(
        x["relation"] == "same_bounds" for x in result["selected_article_windows"]
    )


def test_reopened_request_must_match_verified_product(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    def changed_request(path: Path, *, max_bytes: int) -> bytes:
        data = read_regular_file(path, max_bytes=max_bytes)
        return data + b" " if path.name == "request.json" else data

    monkeypatch.setattr(southern_benchmark, "read_regular_file", changed_request)
    root = Path(__file__).resolve().parents[6]
    with pytest.raises(ValueError, match="request identity differs"):
        assess(root)
