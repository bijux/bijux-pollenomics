"""Sample weighting must retain source support and exercise the host reader."""

from copy import deepcopy
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_weighting,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_contributions,
)


def test_equal_sample_mean_is_not_pooled_counts() -> None:
    result = sample_weighting.summarize(
        [[90, 10], [1, 9], [1, 1]], [1.0, 1.0], [1.0, 1.0]
    )
    assert result["equal_sample_betula_percent"] == pytest.approx(50)
    assert result["pooled_betula_percent"] == pytest.approx(100 * 92 / 112)
    assert result["difference_pp"] == pytest.approx(50 - 100 * 92 / 112)
    with pytest.raises(ValueError):
        sample_weighting.summarize([[9, 1], [1, None]], [1.0, 1.0], [1.0, 1.0])  # type: ignore[list-item]


def test_retained_bokesjon_window_runs_actual_host_reader(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    repository = Path(path)
    result = sample_weighting.run(repository, tmp_path / "comparison")
    assert result["source_sample_ids"] == [552419, 552422, 552421]
    assert result["equal_sample_betula_percent"] == pytest.approx(53.0649247)
    assert result["pooled_betula_percent"] == pytest.approx(51.9470573)
    assert result["difference_pp"] > 1
    assert len(result["products"]) == 4


def test_output_symlink_is_refused(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    output = tmp_path / "link"
    output.symlink_to(tmp_path / "absent")
    with pytest.raises(ReportRebuildError, match="absent"):
        sample_weighting.run(Path(path), output)


@pytest.mark.parametrize("damage", ["owner", "missing_count"])
def test_source_support_is_checked_before_running_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, damage: str
) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    repository = Path(path)
    source = deepcopy(read_contributions(repository))
    if damage == "owner":
        source["sites"]["BOKE"]["samples"][0]["sample_id"] = -1
    else:
        source["sites"]["BOKE"]["samples"][0]["panel_counts"]["Betula"] = None
    monkeypatch.setattr(sample_weighting, "read_contributions", lambda _: source)
    with pytest.raises(ValueError, match="owners differ|count is missing"):
        sample_weighting.run(repository, tmp_path / "refused")
    assert not (tmp_path / "refused").exists()


def test_changed_source_support_refuses_completion(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    original = read_contributions
    calls = 0

    def changed(repository: Path) -> dict[str, object]:
        nonlocal calls
        calls += 1
        result = original(repository)
        if calls == 2:
            result["sites"]["BOKE"]["samples"][0]["pollen_N"] += 1
        return result

    monkeypatch.setattr(sample_weighting, "read_contributions", changed)
    output = tmp_path / "changed"
    with pytest.raises(ValueError, match="changed during comparison"):
        sample_weighting.run(Path(path), output)
    assert not (output / "result.json").exists()
