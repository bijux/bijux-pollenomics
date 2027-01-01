"""The multi-site account must preserve gaps and distinguish missing support."""

import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.sead import site_comparison as comparison


def test_retained_pairwise_overlap_does_not_imply_common_year() -> None:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    result = comparison.compare_site_support(repository, ("3817", "4093", "4178"))
    assert result["common_phases_bp"] == []
    assert result["common_witness_bp"] is None
    assert len(result["pairwise"]) == 3
    assert all(pair["common_phases_bp"] for pair in result["pairwise"])
    assert [pair["common_phases_bp"][0][0] for pair in result["pairwise"]] == [
        69,
        71,
        72,
    ]
    assert not result["missing_source_site_ids"]
    assert not result["unsupported_source_site_ids"]


def test_intersection_keeps_endpoints_and_gaps() -> None:
    assert comparison._intersection([(1, 2), (5, 7)], [(2, 5)]) == [(2, 2), (5, 5)]
    assert comparison._intersection([(1, 2)], [(3, 4)]) == []


def test_changed_retained_source_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    read_bytes = Path.read_bytes

    def changed(path: Path) -> bytes:
        data = read_bytes(path)
        if path.name == "nordic_temporal_evidence.geojson":
            return data + b" "
        return data

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="retained source digest differs"):
        comparison.compare_site_support(repository, ("3817", "4093"))


def test_intersection_matches_finite_sets_exhaustively() -> None:
    def phases(mask: int) -> list[tuple[int, int]]:
        values = [tick for tick in range(5) if mask & (1 << tick)]
        result: list[tuple[int, int]] = []
        for tick in values:
            if result and result[-1][1] + 1 == tick:
                result[-1] = (result[-1][0], tick)
            else:
                result.append((tick, tick))
        return result

    for left in range(32):
        for right in range(32):
            assert comparison._intersection(phases(left), phases(right)) == phases(
                left & right
            )


def test_missing_and_unsupported_do_not_become_empty_intersections(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        comparison,
        "retained",
        lambda _: {
            "site_source_ids": {"a": "1", "b": "2", "c": "3"},
            "sites": {
                "a": {"phases": [(1, 3), (7, 8)]},
                "b": {"phases": [(3, 7)]},
                "c": {"phases": []},
            },
        },
    )
    result = comparison.compare_site_support(Path("."), ("1", "2"))
    assert result["common_phases_bp"] == [(3, 3), (7, 7)]
    assert result["common_witness_bp"] == 3
    result = comparison.compare_site_support(Path("."), ("1", "2", "3", "missing"))
    assert result["common_phases_bp"] is None
    assert result["missing_source_site_ids"] == ["missing"]
    assert result["unsupported_source_site_ids"] == ["3"]
    assert [site["status"] for site in result["sites"]] == [
        "supported",
        "supported",
        "unsupported",
        "missing",
    ]
    assert result["sites"][0]["site_uuid"] == "a"
    assert result["sites"][0]["phases_bp"] == [(1, 3), (7, 8)]
    assert result["pairwise"][0]["common_phases_bp"] == [(3, 3), (7, 7)]
    no_comparison = comparison.compare_site_support(
        Path("."), ("3", "missing"), checker=Path("/usr/bin/false")
    )
    assert no_comparison["intersection_check"] == "no comparisons"
    assert no_comparison["pairwise"] == []


def test_checked_synthetic_support_requires_a_nonempty_witness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checker_name = os.environ.get("BIJUX_LRA_SEAD_COMMON_SUPPORT_CHECKER")
    if not checker_name:
        pytest.skip("Compiled SEAD common-support checker was not selected")
    checker = Path(checker_name)
    for raw in (b"[]", b"{", b"{}"):
        result = subprocess.run(
            [checker], input=raw, capture_output=True, check=False, timeout=30
        )
        assert (result.returncode, result.stdout) == (1, b"rejected\n")
    monkeypatch.setattr(
        comparison,
        "retained",
        lambda _: {
            "site_source_ids": {"a": "1", "b": "2"},
            "sites": {
                "a": {"phases": [(1, 3), (7, 8)]},
                "b": {"phases": [(3, 7)]},
            },
        },
    )
    checked = comparison.compare_site_support(Path("."), ("1", "2"), checker=checker)
    assert checked["intersection_check"] == "checked"
    assert checked["common_phases_bp"] == [(3, 3), (7, 7)]
    monkeypatch.setattr(comparison, "_intersection", lambda _left, _right: [])
    with pytest.raises(ValueError, match="checker refused"):
        comparison.compare_site_support(Path("."), ("1", "2"), checker=checker)


def test_changed_source_support_changes_the_comparison(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source: dict[str, Any] = {
        "site_source_ids": {"a": "1", "b": "2"},
        "sites": {"a": {"phases": [(1, 3)]}, "b": {"phases": [(3, 5)]}},
    }
    monkeypatch.setattr(comparison, "retained", lambda _: source)
    assert (
        comparison.compare_site_support(Path("."), ("1", "2"))["common_witness_bp"] == 3
    )
    source["sites"]["b"]["phases"] = [(4, 5)]
    assert (
        comparison.compare_site_support(Path("."), ("1", "2"))["common_phases_bp"] == []
    )


def test_three_sites_share_an_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        comparison,
        "retained",
        lambda _: {
            "site_source_ids": {"a": "1", "b": "2", "c": "3"},
            "sites": {
                "a": {"phases": [(0, 2)]},
                "b": {"phases": [(2, 4)]},
                "c": {"phases": [(1, 2), (7, 8)]},
            },
        },
    )
    result = comparison.compare_site_support(Path("."), ("1", "2", "3"))
    assert result["common_phases_bp"] == [(2, 2)]
    assert result["common_witness_bp"] == 2


@pytest.mark.parametrize("sites", [(), ("1",), ("1", "1"), ("1", "")])
def test_invalid_site_roster_is_refused(sites: tuple[str, ...]) -> None:
    with pytest.raises(ValueError, match="distinct nonempty"):
        comparison.compare_site_support(Path("."), sites)


def test_checked_retained_common_support(monkeypatch: pytest.MonkeyPatch) -> None:
    checker_name = os.environ.get("BIJUX_LRA_SEAD_COMMON_SUPPORT_CHECKER")
    if not checker_name:
        pytest.skip("Compiled SEAD common-support checker was not selected")
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    repository = Path(os.environ.get("BIJUX_SEAD_SUPPORT_SOURCE", str(repository)))
    checker = Path(checker_name)
    result = comparison.compare_site_support(
        repository, ("3817", "4093", "4178"), checker=checker
    )
    assert result["intersection_check"] == "checked"
    assert result["common_phases_bp"] == []
    assert [pair["common_phases_bp"][0][0] for pair in result["pairwise"]] == [
        69,
        71,
        72,
    ]
    monkeypatch.setattr(comparison, "_intersection", lambda _left, _right: [])
    with pytest.raises(ValueError, match="checker refused"):
        comparison.compare_site_support(
            repository, ("3817", "4093", "4178"), checker=checker
        )
