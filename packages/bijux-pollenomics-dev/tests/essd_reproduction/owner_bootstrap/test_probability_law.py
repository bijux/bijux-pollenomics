"""Check an explicit finite owner law and the retained author cohort."""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
from collections import Counter
from fractions import Fraction
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.publication import (
    bootstrap_cover_variance_with_draws,
)

RECEIPT_SHA256 = "947a0b65ea9237a285fefcb2a71e9d6cc3e02fd5493e77dad5f64c3e09d639f7"


def validate_law(
    owners: tuple[str, ...],
    words: list[tuple[str, ...]],
    weights: dict[tuple[int, ...], Fraction],
) -> None:
    """Require precisely the ordered uniform population and its class masses."""
    if not owners or len(set(owners)) != len(owners):
        raise ValueError("owners must be nonempty and unique")
    expected = set(itertools.product(owners, repeat=len(owners)))
    if len(words) != len(expected) or set(words) != expected:
        raise ValueError("ordered population differs")
    counts = Counter(tuple(word.count(owner) for owner in owners) for word in words)
    denominator = len(owners) ** len(owners)
    expected_weights = {
        key: Fraction(
            math.factorial(len(owners)),
            denominator * math.prod(math.factorial(n) for n in key),
        )
        for key in counts
    }
    if weights != expected_weights or sum(weights.values(), Fraction()) != 1:
        raise ValueError("multiplicity weights differ")


def test_ordered_law_and_adverse_populations() -> None:
    owners = ("a", "b", "c")
    words = list(itertools.product(owners, repeat=3))
    counts = Counter(tuple(word.count(owner) for owner in owners) for word in words)
    weights = {key: Fraction(value, 27) for key, value in counts.items()}
    validate_law(owners, words, weights)
    with pytest.raises(ValueError, match="population"):
        validate_law(owners, words[:-1], weights)
    with pytest.raises(ValueError, match="population"):
        validate_law(owners, words[:-1] + words[:1], weights)
    with pytest.raises(ValueError, match="population"):
        validate_law(("a", "b", "changed"), words, weights)
    wrong = dict(weights)
    wrong[(1, 1, 1)] = Fraction(5, 27)
    with pytest.raises(ValueError, match="weights"):
        validate_law(owners, words, wrong)
    with pytest.raises(ValueError, match="weights"):
        validate_law(
            owners, words, {key: Fraction(value, 26) for key, value in counts.items()}
        )


@pytest.mark.parametrize("size", range(1, 7))
def test_class_weights_match_explicit_words(size: int) -> None:
    owners = tuple(str(i) for i in range(size))
    words = list(itertools.product(owners, repeat=size))
    counts = Counter(tuple(word.count(owner) for owner in owners) for word in words)
    validate_law(
        owners,
        words,
        {key: Fraction(count, size**size) for key, count in counts.items()},
    )


def test_consumer_refuses_zero_denominator() -> None:
    with np.errstate(divide="ignore", invalid="ignore"):
        with pytest.raises(ValidationError, match="nonfinite"):
            bootstrap_cover_variance_with_draws(
                np.zeros((2, 2)),
                np.ones((2, 2)),
                np.ones(2),
                np.zeros((1000, 2), dtype=int),
            )


def test_retained_six_owner_consumer() -> None:
    configured = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not configured:
        pytest.skip("author-reference capsule not provided")
    root = Path(configured)
    receipt_path = root / "reference/receipt.json"
    assert hashlib.sha256(receipt_path.read_bytes()).hexdigest() == RECEIPT_SHA256
    receipt = json.loads(receipt_path.read_bytes())
    source = root / "author"
    for name, digest in receipt["input_files"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest
    for name, digest in receipt["output_files"].items():
        assert (
            hashlib.sha256((root / "reference" / name).read_bytes()).hexdigest()
            == digest
        )
    working = source / "run.REVEALS.files"
    names = (working / "site.list.512.csv").read_text().splitlines()
    tables = [pd.read_csv(working / name, index_col=0) for name in names]
    params = pd.read_csv(working / "av-RPP.all.landclimII.csv", index_col=0)
    crosswalk = pd.read_csv(root / "reference/taxon-name-crosswalk.csv")
    assert params.index.tolist() == crosswalk["source"].tolist()
    assert all(
        table.index[2:].tolist() == crosswalk["prepared"].tolist() for table in tables
    )
    present = [i for i, table in enumerate(tables) if table.iloc[2:, 1].sum() > 0]
    assert present == [0, 2, 3, 4, 7, 8]
    owners = tuple(names[i] for i in present)
    assert all(name.strip() and name == name.strip() for name in owners)
    assert len(set(owners)) == len(owners)
    counts = np.stack([tables[i].iloc[2:, 1].to_numpy(dtype=float) for i in present])
    ppe = params["alpha"].to_numpy(dtype=float)
    speed = params["vg"].to_numpy(dtype=float)
    assert all(tables[i].iloc[1, 1] == 2 for i in present)
    deposition = np.stack(
        [
            publication_deposition(
                speed, float(cast(float, tables[i].iloc[0, 1])), "lake", 3, 100000
            )
            for i in present
        ]
    )
    draws = np.asarray(list(itertools.product(range(6), repeat=6)), dtype=int)
    assert draws.shape == (46656, 6)
    classes = Counter(tuple(row.tolist().count(i) for i in range(6)) for row in draws)
    assert len(classes) == 462
    assert sum(classes.values()) == 6**6
    assert all(
        value == math.factorial(6) // math.prod(math.factorial(x) for x in key)
        for key, value in classes.items()
    )
    saved = np.loadtxt(
        root / "reference/512/bootstrap-bin-2.csv", delimiter=",", dtype=int, ndmin=2
    )
    inverse = {site: index for index, site in enumerate(present)}
    assert saved.shape == (1000, 6)
    sample = np.array([[inverse[x] for x in row] for row in saved], dtype=int)
    mean, variance, closed_sample = bootstrap_cover_variance_with_draws(
        counts, deposition, ppe, sample
    )
    reference_mean = pd.read_csv(root / "reference/512/regional-cover.csv", index_col=0)
    reference_se = pd.read_csv(root / "reference/512/regional-se.csv", index_col=0)
    assert reference_mean.index.tolist() == params.index.tolist()
    assert reference_se.index.tolist() == params.index.tolist()
    assert reference_mean.columns.tolist() == tables[0].columns.tolist()
    assert reference_se.columns.tolist() == tables[0].columns.tolist()
    np.testing.assert_allclose(mean, reference_mean.iloc[:, 1], rtol=1e-10, atol=1e-11)
    np.testing.assert_allclose(
        np.sqrt(variance), reference_se.iloc[:, 1], rtol=1e-9, atol=5e-8
    )
    # The source summary assumes 1000 draws. Padding only enables evaluating its
    # per-row closed output; summaries from those padded batches are discarded.
    pieces = []
    for start in range(0, len(draws), 1000):
        batch = draws[start : start + 1000]
        real = len(batch)
        padded = np.concatenate([batch, np.repeat(batch[:1], 1000 - real, axis=0)])
        _, _, closed = bootstrap_cover_variance_with_draws(
            counts, deposition, ppe, padded
        )
        pieces.append(closed[:real])
    all_closed = np.concatenate(pieces)
    focal = params.index.tolist().index("Betula")
    values = [Fraction.from_float(float(value)) for value in all_closed[:, focal]]
    expectation = sum(values, Fraction()) / len(values)
    population_variance = sum((value - expectation) ** 2 for value in values) / len(
        values
    )
    assert population_variance > 0
    assert float(expectation) == pytest.approx(0.0006456338203184278, abs=1e-15)
    assert math.sqrt(float(population_variance)) == pytest.approx(
        0.00037537930259002266, abs=1e-15
    )
    assert float(closed_sample[:, focal].mean()) == pytest.approx(
        0.0006653736012742105, abs=1e-15
    )
    assert float(mean[focal]) == pytest.approx(0.0006564001558227075, abs=1e-15)
    assert math.sqrt(float(variance[focal])) == pytest.approx(
        0.000436791409709749, abs=1e-15
    )
    assert abs(float(expectation) - float(closed_sample[:, focal].mean())) > 1e-8
    assert abs(float(mean[focal]) - float(closed_sample[:, focal].mean())) > 1e-8
    assert variance[focal] > 0
    assert hashlib.sha256(receipt_path.read_bytes()).hexdigest() == RECEIPT_SHA256
    for name, digest in receipt["input_files"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest
    for name, digest in receipt["output_files"].items():
        assert (
            hashlib.sha256((root / "reference" / name).read_bytes()).hexdigest()
            == digest
        )
    print(
        "owners",
        len(owners),
        "words",
        len(draws),
        "classes",
        len(classes),
        "Betula population mean",
        float(expectation),
        "population sd",
        math.sqrt(float(population_variance)),
        "saved Vx mean",
        closed_sample[:, focal].mean(),
        "saved source mean",
        mean[focal],
        "saved source sd",
        math.sqrt(variance[focal]),
    )
