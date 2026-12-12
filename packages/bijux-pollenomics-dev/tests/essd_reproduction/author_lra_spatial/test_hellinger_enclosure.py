"""Test independent rational enclosures without opening outcome tables."""

from fractions import Fraction
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.essd_reproduction.author_lra_spatial.verification.hellinger_enclosure import (
    CANDIDATE_SHA,
    INPUT_SHA,
    _root,
    enclose,
    verify,
    verify_files,
)


def _packet() -> tuple[dict[str, Any], list[dict[str, Any]]]:
    context = {
        "context_id": "one",
        "kind": "outer",
        "target": "target",
        "outer_target": "target",
        "scientific_refs": {"source": "declared"},
        "predictors": [
            {"group_id": "a", "covers_by_ring": [[1.0, 0.0], [1.0, 0.0]]},
            {"group_id": "b", "covers_by_ring": [[0.0, 1.0], [0.0, 1.0]]},
        ],
    }
    inputs = {
        "taxa": ["x", "y"],
        "support": {"taxa": ["x", "y"]},
        "contexts": [context],
    }
    candidates = [
        {
            "context_id": "one",
            "kind": "outer",
            "target": "target",
            "outer_target": "target",
            "scientific_refs": {"source": "declared"},
            "length_scale_km": scale,
            "status": "predicted",
            "weights": {"a": 0.5, "b": 0.5},
            "vegetation_fraction": [0.5, 0.5],
        }
        for scale in (20.0, 100.0)
    ]
    return inputs, candidates


def test_exact_roots_and_disjoint_minimizer() -> None:
    for value in (Fraction(), Fraction(1, 4), Fraction(2), Fraction(1, 10**100)):
        low, high = _root(value)
        assert low * low <= value <= high * high
    intervals, exact = enclose([[1.0, 0.0], [0.0, 1.0]], [1.0, 2.0])
    assert exact == 2
    assert intervals == [
        (Fraction(1, 5), Fraction(1, 5)),
        (Fraction(4, 5), Fraction(4, 5)),
    ]
    # Exact Cauchy identity for several feasible competitor square roots.
    for x, y in (
        (Fraction(1), Fraction(0)),
        (Fraction(0), Fraction(1)),
        (Fraction(3, 5), Fraction(4, 5)),
    ):
        assert x * x + y * y == 1
        assert (x + 2 * y) ** 2 + (2 * x - y) ** 2 == 5
        assert (x + 2 * y) ** 2 <= 5


def test_valid_packet_and_nonexact_closure_are_distinct() -> None:
    inputs, candidates = _packet()
    result = verify(inputs, candidates)
    assert result == {
        "contexts": 1,
        "candidates": 2,
        "checked_predictor_rows": 4,
        "exactly_closed_predictor_rows": 4,
        "exactly_closed_weight_vectors": 2,
        "exactly_closed_outputs": 2,
    }
    _, closed = enclose([[0.1, 0.9]], [1.0])
    assert closed == 0


@pytest.mark.parametrize("weights", [[0.0, 0.0], [-1.0, 2.0], [float("nan"), 1.0]])
def test_invalid_weights_refused(weights: list[float]) -> None:
    with pytest.raises(ValueError):
        enclose([[1.0, 0.0], [0.0, 1.0]], weights)


def test_bad_closure_and_axes_refused() -> None:
    with pytest.raises(ValueError, match="closure"):
        enclose([[0.1, 0.8]], [1.0])
    with pytest.raises(ValueError, match="within zero and one"):
        enclose([[1.0000000005, 0.0]], [1.0])
    with pytest.raises(ValueError, match="axes"):
        enclose([[1.0], [0.5, 0.5]], [1.0, 1.0])
    inputs, candidates = _packet()
    with pytest.raises(ValueError, match="Nonempty"):
        verify({**inputs, "contexts": []}, [])
    inputs["support"]["taxa"] = ["y", "x"]
    with pytest.raises(ValueError, match="taxa"):
        verify(inputs, candidates)


@pytest.mark.parametrize(
    "mutation", ["output", "zero", "identity", "missing", "references"]
)
def test_changed_product_refused(mutation: str) -> None:
    inputs, candidates = _packet()
    if mutation == "output":
        candidates[0]["vegetation_fraction"][0] += 0.01
    elif mutation == "zero":
        inputs["contexts"][0]["predictors"][1]["covers_by_ring"][1] = [1.0, 0.0]
        candidates[0]["vegetation_fraction"] = [1.0, 1e-20]
    elif mutation == "identity":
        candidates[0]["weights"] = {"a": 0.5, "unexpected": 0.5}
    elif mutation == "missing":
        candidates.pop()
    else:
        candidates[0]["scientific_refs"] = {"source": "altered"}
    with pytest.raises(ValueError):
        verify(inputs, candidates)


def test_tampered_source_hash_refused(tmp_path: Path) -> None:
    first, second = tmp_path / "inputs", tmp_path / "candidates"
    first.write_text("{}")
    second.write_text("[]")
    with pytest.raises(ValueError, match="identity"):
        verify_files(first, second)


def test_retained_objects_when_available() -> None:
    selected = os.environ.get("BIJUX_HELLINGER_OBJECT_STORE")
    if selected is None:
        pytest.skip("Private retained source object store not selected")
    root = Path(selected)
    result = verify_files(
        root / INPUT_SHA[:2] / INPUT_SHA, root / CANDIDATE_SHA[:2] / CANDIDATE_SHA
    )
    assert result == {
        "contexts": 225,
        "candidates": 450,
        "checked_predictor_rows": 5430,
        "exactly_closed_predictor_rows": 0,
        "exactly_closed_weight_vectors": 22,
        "exactly_closed_outputs": 0,
    }
