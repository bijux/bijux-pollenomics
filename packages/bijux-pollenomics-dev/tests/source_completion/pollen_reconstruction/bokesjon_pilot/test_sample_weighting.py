"""Sample weighting must retain source support and exercise the host reader."""

from copy import deepcopy
from fractions import Fraction
import hashlib
from itertools import product
import json
import os
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_weighting,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_contributions,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def test_equal_sample_mean_is_not_pooled_counts() -> None:
    result = sample_weighting.summarize(
        [[90, 10], [1, 9], [1, 1]], [1.0, 1.0], [1.0, 1.0]
    )
    assert result["equal_sample_betula_percent"] == pytest.approx(50)
    assert result["pooled_betula_percent"] == pytest.approx(100 * 92 / 112)
    assert result["difference_pp"] == pytest.approx(50 - 100 * 92 / 112)
    with pytest.raises(ValueError):
        sample_weighting.summarize([[9, 1], [1, None]], [1.0, 1.0], [1.0, 1.0])  # type: ignore[list-item]


def test_weighted_checker_requires_normalization_checker(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="requires the normalization checker"):
        sample_weighting.run(
            tmp_path,
            tmp_path / "result",
            weighted_normalization_checker=tmp_path / "checker",
        )
    assert not (tmp_path / "result").exists()


def test_decimal_checker_requires_weighted_checker(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="requires the weighted checker"):
        sample_weighting.run(
            tmp_path, tmp_path / "result", decimal_residual_checker=tmp_path / "checker"
        )
    assert not (tmp_path / "result").exists()


def test_resampling_checker_requires_its_inputs(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="requires owner resampling"):
        sample_weighting.run(
            tmp_path, tmp_path / "result", resampling_checker=tmp_path / "checker"
        )
    assert not (tmp_path / "result").exists()


def test_owner_resampling_retains_ordered_multiplicity() -> None:
    counts = [[9, 1], [2, 9], [1, 1]]
    result = sample_weighting._owner_resampling(
        counts, [1.0, 1.0], [1.0, 1.0], [1, 2, 3]
    )
    outcomes = result["outcomes"]
    assert len(outcomes) == 10
    assert sorted(row["multiplicity"] for row in outcomes) == [
        1,
        1,
        1,
        3,
        3,
        3,
        3,
        3,
        3,
        6,
    ]
    assert sum(Fraction(row["probability"]) for row in outcomes) == 1
    ordered = []
    for draw in product(range(3), repeat=3):
        first = sum(counts[index][0] for index in draw)
        total = sum(sum(counts[index]) for index in draw)
        ordered.append(Fraction(100 * first, total))
    expected = sum(ordered, Fraction()) / 27
    assert Fraction(result["expected_betula_percent"]) == expected
    assert (
        Fraction(result["expected_betula_percent"])
        != sum((Fraction(row["betula_percent"]) for row in outcomes), Fraction()) / 10
    )
    draw_values = {
        tuple(row["sample_ids"]): Fraction(row["betula_percent"]) for row in outcomes
    }
    rng = np.random.default_rng(19)
    draws = rng.integers(0, 3, size=(256, 3))
    seeded = sum(
        (
            draw_values[tuple(sorted(int(index) + 1 for index in draw))]
            for draw in draws
        ),
        Fraction(),
    ) / len(draws)
    assert Fraction(result["seeded_sample"]["mean_betula_percent"]) == seeded
    with pytest.raises(ValueError, match="three"):
        sample_weighting._owner_resampling(counts[:2], [1.0, 1.0], [1.0, 1.0], [1, 2])
    with pytest.raises(ValueError, match="distinct"):
        sample_weighting._owner_resampling(counts, [1.0, 1.0], [1.0, 1.0], [1, 1, 3])


@pytest.mark.parametrize("broken", [[float("nan"), 50.0], [50.0, 49.0]])
def test_owner_resampling_refuses_invalid_model_axes(
    monkeypatch: pytest.MonkeyPatch, broken: list[float]
) -> None:
    monkeypatch.setattr(
        sample_weighting, "reveals_cover", lambda *args, **kwargs: broken
    )
    with pytest.raises(ValueError, match="exact rational"):
        sample_weighting._owner_resampling(
            [[1, 1], [1, 1], [1, 1]], [1.0, 1.0], [1.0, 1.0], [1, 2, 3]
        )


def test_exact_unrounded_reference_checks_both_taxon_axes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    counts = [[202, 7], [153, 4]]
    factors = [0.2945208330227387, 0.23580255968120864]
    ppe = [5.106, 1.27]
    sample_weighting._verify_unrounded_reveals(counts, factors, ppe)

    actual = reveals_cover

    def swapped(*args: object, **kwargs: object) -> object:
        return actual(*args, **kwargs)[::-1]  # type: ignore[arg-type]

    monkeypatch.setattr(sample_weighting, "reveals_cover", swapped)
    with pytest.raises(ValueError, match="exact rational"):
        sample_weighting._verify_unrounded_reveals(counts, factors, ppe)


def test_checked_unrounded_values_bind_both_reported_axes() -> None:
    sample_weighting._verify_reported_axes([[60.123, 39.877]], [[60.1234, 39.8766]])
    with pytest.raises(ValueError, match="Host axes"):
        sample_weighting._verify_reported_axes([[60.123, 39.0]], [[60.1234, 39.8766]])
    with pytest.raises(ValueError):
        sample_weighting._verify_reported_axes([[60.123]], [[60.1234, 39.8766]])


def test_retained_bokesjon_window_runs_actual_host_reader(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    repository = Path(path)
    result = sample_weighting.run(repository, tmp_path / "comparison")
    assert result["dependency_lock_custody"]["historical_lock_sha256"] == (
        "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b"
    )
    assert (
        result["dependency_lock_custody"]["current_lock_sha256"]
        == hashlib.sha256((repository / "uv.lock").read_bytes()).hexdigest()
    )
    assert result["source_sample_ids"] == [552419, 552422, 552421]
    assert result["equal_sample_betula_percent"] == pytest.approx(53.0649247)
    assert result["pooled_betula_percent"] == pytest.approx(51.9470573)
    assert result["difference_pp"] > 1
    assert len(result["products"]) == 4
    assert "owner_resampling" not in result
    assert "normalization_witness_sha256" not in result


def test_retained_bokesjon_owner_resampling_is_opt_in(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    result = sample_weighting.run(
        Path(path), tmp_path / "resampling", owner_resampling=True
    )
    assert result["source_sample_ids"] == [552419, 552422, 552421]
    law = result["owner_resampling"]
    assert law["ordered_draws"] == 27
    assert float(Fraction(law["expected_betula_percent"])) == pytest.approx(
        52.2485360721
    )
    assert len(law["outcomes"]) == 10


def test_output_symlink_is_refused(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    output = tmp_path / "link"
    output.symlink_to(tmp_path / "absent")
    with pytest.raises(ReportRebuildError, match="absent"):
        sample_weighting.run(Path(path), output)


def test_substituted_historical_request_is_refused_before_execution(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if path is None:
        pytest.skip("public source checkout was not selected")
    repository = Path(path)
    payload = json.loads((repository / sample_weighting.REQUEST).read_bytes())
    payload["configuration"]["seed"] += 1
    substituted = tmp_path / "request.json"
    substituted.write_text(json.dumps(payload))
    monkeypatch.setattr(sample_weighting, "REQUEST", substituted)
    with pytest.raises(ValueError, match="host request identity differs"):
        sample_weighting.run(repository, tmp_path / "refused")
    assert not (tmp_path / "refused").exists()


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
    monkeypatch.setattr(sample_weighting, "read_contributions", lambda _r, **_k: source)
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

    def changed(repository: Path, **_kwargs: object) -> dict[str, object]:
        nonlocal calls
        calls += 1
        result = original(repository, sites=("BOKE",))
        if calls == 2:
            result["sites"]["BOKE"]["samples"][0]["pollen_N"] += 1
        return result

    monkeypatch.setattr(sample_weighting, "read_contributions", changed)
    output = tmp_path / "changed"
    with pytest.raises(ValueError, match="changed during comparison"):
        sample_weighting.run(Path(path), output)
    assert not (output / "result.json").exists()
