"""Check conditional score ranking and the retained comparison roster."""

from fractions import Fraction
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


def binaries(ranking: str | None, score: str | None) -> tuple[Path, Path]:
    if ranking is None or score is None:
        pytest.skip("Compiled ranking and score checkers were not selected")
    return Path(ranking), Path(score)


def test_strict_order_and_tie_controls() -> None:
    ranking, score = binaries(
        os.environ.get("BIJUX_LRA_CHRONOLOGY_RANKING_CHECKER"),
        os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"),
    )
    for value, expected in (
        (-1, "left-strict"),
        (0, "indeterminate"),
        (1, "right-strict"),
    ):
        result = certified_layered_bounds(
            ((Fraction(value),),), (), score, ranking_checker=ranking
        )
        assert result.strict_order == expected
    result = certified_layered_bounds(
        ((Fraction(-1), Fraction(1)),), (), score, ranking_checker=ranking
    )
    assert result.strict_order == "indeterminate"
    assert certified_layered_bounds(((Fraction(1),),), (), score).strict_order is None
    with pytest.raises(ValueError, match="ranking checker refused"):
        certified_layered_bounds(((Fraction(1),),), (), score, ranking_checker=score)
    forged = {
        "certificate": {
            "weights": [-1],
            "lower": [-1],
            "upper": [-1],
            "starts": [0],
            "finals": [0],
            "edges": [],
            "minimum": 0,
            "maximum": -1,
        },
        "lowerPath": [0],
        "upperPath": [0],
    }
    response = subprocess.run(
        [str(ranking)],
        input=json.dumps(forged).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    assert response.returncode != 0 and response.stdout == b"rejected\n"


def test_retained_ranking_matches_six_source_pairs() -> None:
    ranking, score = binaries(
        os.environ.get("BIJUX_LRA_CHRONOLOGY_RANKING_CHECKER"),
        os.environ.get("BIJUX_LRA_CHRONOLOGY_SCORE_CHECKER"),
    )
    result = certify_abborrtjarne(ROOT, score, ranking_checker=ranking)
    observed = {
        (row.left_method, row.right_method): row.bounds.strict_order for row in result
    }
    assert observed == {
        ("training_mean", "nearest_site"): "right-strict",
        ("training_mean", "inverse_distance_squared"): "right-strict",
        ("training_mean", "clr_rbf_ridge"): "right-strict",
        ("nearest_site", "inverse_distance_squared"): "left-strict",
        ("nearest_site", "clr_rbf_ridge"): "left-strict",
        ("inverse_distance_squared", "clr_rbf_ridge"): "right-strict",
    }
