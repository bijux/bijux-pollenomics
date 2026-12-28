"""Verify the finite law and the intact paired source boundary."""

from hashlib import sha256
import os
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.method_certification.author_site_crossed_variance import (
    _encoded,
    _paired_inputs,
    _roster_law,
)
from bijux_pollenomics_dev.source_completion.method_certification.crossed_variance import (
    certify_variance,
    variance_request,
)


def test_six_site_roster_weights_keep_repeated_owners() -> None:
    """Keep ordered-slot mass when grouping equivalent site rosters."""
    law = _roster_law(6)
    assert len(law) == 462
    assert sum(law.values()) == 6**6
    assert law[(0, 0, 0, 0, 0, 0)] == 1
    assert law[(0, 0, 0, 0, 0, 1)] == 6
    assert law[(0, 1, 2, 3, 4, 5)] == 720
    assert _roster_law(1) == {(0,): 1}


def test_crossed_moments_keep_draw_occurrences_and_interaction() -> None:
    """Retain repeated draw mass and identify a changed conditional response."""
    repeated = np.array([[0.0, 1.0, 1.0]], dtype=np.float64)
    compressed = np.array([[0.0, 1.0]], dtype=np.float64)
    request = variance_request(repeated, [1], [1, 1, 1])
    assert request["moments"] == variance_request(compressed, [1], [1, 2])["moments"]
    assert request["moments"] == {"total": 6, "row": 0, "column": 6, "interaction": 0}
    draws_only = np.array([[0.0, 1.0], [0.0, 1.0]], dtype=np.float64)
    crossed = np.array([[1.0, 0.0], [0.0, 1.0]], dtype=np.float64)
    assert variance_request(draws_only, [1, 1], [1, 1])["moments"] == {
        "total": 16,
        "row": 0,
        "column": 16,
        "interaction": 0,
    }
    assert variance_request(crossed, [1, 1], [1, 1])["moments"] == {
        "total": 16,
        "row": 0,
        "column": 0,
        "interaction": 16,
    }


def test_changed_count_ppe_pairing_cannot_preserve_source_authority() -> None:
    """Refuse reordered PPE even when both sets of marginal draws are intact."""
    ppe_draws = [[1.0, 2.0], [1.0, 3.0]]
    original = {
        "site_indices": [[0, 1], [1, 0]],
        "count_draws_by_original_site": [[[1, 0], [0, 1]], [[0, 1], [1, 0]]],
        "shared_ppe_draws": ppe_draws,
    }
    qualified = {"draws_sha256": sha256(_encoded(original)).hexdigest()}
    changed = {**original, "shared_ppe_draws": ppe_draws[::-1]}
    with pytest.raises(ValueError, match="replaced or rearranged"):
        _paired_inputs({}, _encoded(changed), qualified)


def test_crossed_compiled_reader_rejects_altered_moment() -> None:
    """Check a real executable against correct and altered centered numerators."""
    binary = os.environ.get("BIJUX_LRA_CROSSED_VARIANCE_CHECKER")
    if not binary:
        pytest.skip("compiled crossed-variance checker is not configured")
    request = variance_request(np.array([[0.0, 1.0], [1.0, 1.0]]), [1, 1], [1, 1])
    summary = certify_variance(request, Path(binary))
    assert summary["variance"] == {
        "total": "3/16",
        "row": "1/16",
        "column": "1/16",
        "interaction": "1/16",
    }
    assert summary["within_site_roster_variance"] == "1/8"
    request["moments"]["interaction"] = 0
    with pytest.raises(ValueError, match="checker refused"):
        certify_variance(request, Path(binary))
