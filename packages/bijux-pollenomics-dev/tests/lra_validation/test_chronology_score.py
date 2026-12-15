"""Check finite score certificates against exhaustive and retained controls."""

from fractions import Fraction
from itertools import product
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation.chronology_score import (
    certified_layered_bounds,
)
from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.joint_score_certification import (
    certify_abborrtjarne,
)

ROOT = Path(__file__).resolve().parents[4]


def checker(selected: str | None) -> Path:
    if selected is None:
        pytest.skip("Compiled chronology-score checker was not selected")
    return Path(selected)


def test_layered_bounds_match_exhaustive_paths_and_refuse_bad_graph() -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"))
    layers = (
        (Fraction(1), Fraction(1), None),
        (Fraction(-2), Fraction(0), Fraction(5)),
        (Fraction(1), Fraction(1)),
    )
    edges = (((0, 1), (0, 1), (2,)), ((0,), (1,), (0,)))
    result = certified_layered_bounds(layers, edges, binary)
    paths = [
        (i, j, k)
        for i, j, k in product(range(3), range(3), range(2))
        if layers[0][i] is not None and j in edges[0][i] and k in edges[1][j]
    ]

    def score(path: tuple[int, ...]) -> Fraction:
        selected = [layers[k][i] for k, i in enumerate(path)]
        assert all(value is not None for value in selected)
        return sum((value for value in selected if value is not None), Fraction())

    costs = [score(path) for path in paths]
    assert (result.minimum, result.maximum, result.path_count) == (
        min(costs),
        max(costs),
        len(paths),
    )
    assert result.lower_path in paths and result.upper_path in paths
    assert score(result.lower_path) == result.minimum
    assert score(result.upper_path) == result.maximum
    changed = certified_layered_bounds(layers, (((1,), (1,), (2,)), edges[1]), binary)
    assert changed.minimum == changed.maximum == 2 and changed.path_count == 2
    with pytest.raises(ValueError, match="destination"):
        certified_layered_bounds(layers, (((0, 0), (0,), ()), edges[1]), binary)
    with pytest.raises(ValueError, match="No complete"):
        certified_layered_bounds(((None,), (Fraction(1),)), (((0,),),), binary)


def test_certificate_rejects_changed_bounds_edges_and_witness(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"))
    original = subprocess.run
    requests = []

    def capture(
        args: list[str],
        *,
        input: bytes,
        capture_output: bool,
        check: bool,
        timeout: int,
    ) -> subprocess.CompletedProcess[bytes]:
        requests.append(json.loads(input))
        return original(
            args,
            input=input,
            capture_output=capture_output,
            check=check,
            timeout=timeout,
        )

    monkeypatch.setattr(subprocess, "run", capture)
    certified_layered_bounds(((Fraction(0),), (Fraction(2),)), (((0,),),), binary)
    request = requests[0]
    for mutation in ("minimum", "weight", "edge", "witness"):
        changed = json.loads(json.dumps(request))
        if mutation == "minimum":
            changed["certificate"]["minimum"] += 1
        elif mutation == "weight":
            changed["certificate"]["weights"][1] += 1
        elif mutation == "edge":
            changed["certificate"]["edges"] = []
        else:
            changed["lowerPath"] = [0]
        response = original(
            [str(binary)],
            input=json.dumps(changed).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        assert response.returncode != 0 and response.stdout == b"rejected\n"


def test_retained_six_score_ranges_and_source_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    binary = checker(os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"))
    actual = certify_abborrtjarne(ROOT, binary)
    saved = json.loads(
        (
            ROOT
            / "reports/science/chronology/abborrtjarne-joint-prediction-age-sensitivity.json"
        ).read_bytes()
    )
    expected = saved["paired_equal_bin_mae_difference_bounds"]
    assert len(actual) == len(expected) == 6
    assert all(not row.bounds.path_count_certified for row in actual)
    for row in actual:
        reference = next(
            item
            for item in expected
            if item["left_method"] == row.left_method
            and item["right_method"] == row.right_method
        )
        for key, value in (
            ("lower", row.bounds.minimum),
            ("upper", row.bounds.maximum),
        ):
            fraction = reference[key]["value"]
            assert value == Fraction(fraction["numerator"], fraction["denominator"])
        assert row.bounds.path_count == 123480
        assert len(row.lower_samples) == len(row.upper_samples) == 4
    from bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order import (
        abborrtjarne_prediction_sensitivity as source,
    )

    monkeypatch.setitem(source.INPUTS, source.PREDICTIONS, "0" * 64)
    with pytest.raises(ValueError, match="Source identity"):
        certify_abborrtjarne(ROOT, binary)
