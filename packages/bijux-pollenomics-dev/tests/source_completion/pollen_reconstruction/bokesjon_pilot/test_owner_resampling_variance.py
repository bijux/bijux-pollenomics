"""Source-owner sensitivity reports the correct finite-law variance."""

from __future__ import annotations

from fractions import Fraction
from itertools import product
import json
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
    sample_weighting,
)


def _ordered_values(
    counts: list[list[int]], factors: list[float], ppe: list[float]
) -> list[Fraction]:
    weights = [
        Fraction.from_float(factors[i]) * Fraction.from_float(ppe[i]) for i in range(2)
    ]
    result = []
    for draw in product(range(3), repeat=3):
        pooled = [sum(counts[index][taxon] for index in draw) for taxon in range(2)]
        first = Fraction(pooled[0]) / weights[0]
        second = Fraction(pooled[1]) / weights[1]
        result.append(100 * first / (first + second))
    return result


def test_exact_owner_variance_uses_ordered_law_and_population_denominator() -> None:
    counts = [[9, 1], [2, 9], [1, 1]]
    result = sample_weighting._owner_resampling(
        counts, [1.0, 1.0], [1.0, 1.0], [1, 2, 3]
    )
    ordered = _ordered_values(counts, [1.0, 1.0], [1.0, 1.0])
    mean = sum(ordered, Fraction()) / 27
    squared = sum(((value - mean) ** 2 for value in ordered), Fraction())
    assert (
        Fraction(result["population_variance_betula_percent_squared"]) == squared / 27
    )
    assert (
        Fraction(result["population_variance_betula_percent_squared"]) != squared / 26
    )
    unique = [Fraction(row["betula_percent"]) for row in result["outcomes"]]
    unique_mean = sum(unique, Fraction()) / len(unique)
    wrong = sum(((value - unique_mean) ** 2 for value in unique), Fraction()) / len(
        unique
    )
    assert Fraction(result["population_variance_betula_percent_squared"]) != wrong
    values = {
        tuple(row["sample_ids"]): Fraction(row["betula_percent"])
        for row in result["outcomes"]
    }
    draws = np.random.default_rng(19).integers(0, 3, size=(256, 3))
    sampled = [
        values[tuple(sorted(int(index) + 1 for index in draw))] for draw in draws
    ]
    sample_mean = sum(sampled, Fraction()) / len(sampled)
    sample_ss = sum(((value - sample_mean) ** 2 for value in sampled), Fraction())
    assert (
        Fraction(result["seeded_sample"]["sample_variance_betula_percent_squared"])
        == sample_ss / 255
    )
    assert (
        Fraction(result["seeded_sample"]["sample_variance_betula_percent_squared"])
        != sample_ss / 256
    )


def test_bokesjon_variance_is_serialized_from_public_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = Path(__file__).resolve().parents[6]
    if not (root / sample_weighting.REQUEST).is_file():
        pytest.skip("Bokesjon source checkout was not selected")
    original = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return original(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    output = tmp_path / "comparison"
    result = sample_weighting.run(root, output, owner_resampling=True)
    saved = json.loads((output / "result.json").read_text())
    assert saved == result
    assert result["source_sample_ids"] == [552419, 552422, 552421]
    request = json.loads((root / sample_weighting.REQUEST).read_text())
    ppe = [
        float(
            next(row["ppe"] for row in request["parameters"] if row["taxon"] == taxon)
        )
        for taxon in ("Betula", "Ulmus")
    ]
    ordered = _ordered_values(
        result["source_panel_counts"], result["deposition_factors"], ppe
    )
    mean = sum(ordered, Fraction()) / 27
    variance = sum(((value - mean) ** 2 for value in ordered), Fraction()) / 27
    law = saved["owner_resampling"]
    assert Fraction(law["population_variance_betula_percent_squared"]) == variance
    # The 27 ordered draws are equally weighted; distinct multiset rows are not.
    normalized = [value / 100 for value in ordered]
    assert len(normalized) == 27 and all(0 <= value <= 1 for value in normalized)
    normalized_mean = sum(normalized, Fraction()) / 27
    total = 27 * normalized_mean
    whole = total.numerator // total.denominator
    remainder = total - whole
    sharp = (whole + remainder**2) / 27 - normalized_mean**2
    assert variance / 10_000 <= sharp < normalized_mean * (1 - normalized_mean)
    assert "same-core" in law["scope"]
