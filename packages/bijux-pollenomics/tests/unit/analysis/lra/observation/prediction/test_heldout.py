"""Exact held-out laws and physical ownership controls."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.observation.prediction.heldout import (
    Atom,
    calibrated_regions,
    comparison_svg,
    predictive,
    synthetic_joint,
    validate_lineage,
)


def test_shared_nuisance_and_calibrated_region() -> None:
    table, conditional = predictive(synthetic_joint(), True)
    assert table == {False: F(3, 8), True: F(5, 8)}
    assert conditional == {
        "joint-state-0": {False: F(3, 4), True: F(1, 4)},
        "joint-state-1": {False: F(1, 4), True: F(3, 4)},
    }
    assert calibrated_regions(conditional, F(1, 4)) == ((False, True),)
    region = calibrated_regions({"known": conditional["joint-state-1"]}, F(1, 4))
    assert region == ((True,),)
    assert False not in region[0]
    assert "5/8" in comparison_svg() and "1/2" in comparison_svg()


def test_lineage_refuses_alias_and_missing_identity() -> None:
    mapping = {
        "archive-training": "core-A",
        "alternate-training-name": "core-A",
        "archive-test": "core-B",
    }
    validate_lineage(("archive-training",), "archive-test", mapping)
    with pytest.raises(ValueError, match="overlaps"):
        validate_lineage(("archive-training",), "alternate-training-name", mapping)
    with pytest.raises(ValueError, match="physical-unit"):
        validate_lineage(
            ("archive-training",),
            "archive-test",
            {"archive-training": "core-A", "archive-test": " core-A "},
        )
    with pytest.raises(ValueError, match="mapping"):
        validate_lineage(("archive-training",), "unknown", mapping)


def test_invalid_or_impossible_laws_are_refused() -> None:
    with pytest.raises(ValueError, match="zero probability"):
        predictive((Atom("z", False, True, F(1)),), True)
    with pytest.raises(ValueError, match="normalized"):
        predictive((Atom("z", True, True, F(1, 2)),), True)
    with pytest.raises(ValueError, match="normalized"):
        calibrated_regions({"z": {False: F(0), True: F(2)}}, F(1, 4))
