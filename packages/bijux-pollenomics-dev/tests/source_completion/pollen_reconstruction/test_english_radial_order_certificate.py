"""Exact finite ring order on pinned and synthetic represented coefficients."""

from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    english_distance_order as subject,
)


def test_compiled_ring_order_binds_pinned_receiver() -> None:
    """Use one pinned response pair and test meaningful refusal controls."""
    checker = os.environ.get("BIJUX_LRA_RING_CUMULATIVE_ORDER_CHECKER")
    if not checker:
        pytest.skip("formal ring order checker not selected")
    root = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    path = (
        root
        / "docs/report/pollen-reconstruction/author-lra-constrained/circular-receiver-domain/report.json"
    )
    account = subject.inspect_report(path, checker=checker)
    assert account["comparisons"] == {"ahead": 6315, "tie": 210, "not_ordered": 0}
    raw = path.read_bytes()
    assert hashlib.sha256(raw).hexdigest() == subject.REPORT_SHA256
    report = json.loads(raw, parse_float=Fraction)
    taxa = report["taxa"]
    table = report["response_tables"]["author:COMERSLA"]
    assert table["target"] == "author:COMERSLA"
    assert len(taxa) == len(set(taxa)) == 30
    left_index, right_index = taxa.index("Abies.alba"), taxa.index("Castanea")
    left = [row[left_index] for row in table["full_k"]]
    right = [row[right_index] for row in table["full_k"]]
    left_int, right_int = subject.checked_response_order(left, right, checker)
    assert len(left_int) == len(right_int) == 4
    weights = (9, 4, -1, -3)
    left_mean = sum(x * w for x, w in zip(left, weights, strict=True)) / sum(left)
    right_mean = sum(x * w for x, w in zip(right, weights, strict=True)) / sum(right)
    assert left_mean >= right_mean

    mixed = [Fraction(1, 2), Fraction(1, 3), Fraction(1, 5), Fraction(1, 7)]
    tie = [x * Fraction(3, 11) for x in mixed]
    subject.checked_response_order(mixed, tie, checker)
    with pytest.raises(ValueError, match="not cumulatively ordered"):
        subject.checked_response_order(right, left, checker)
    for invalid in ([0, 1, 1, 1], [-1, 1, 1, 1], [True, 1, 1, 1]):
        with pytest.raises(ValueError):
            subject.checked_response_order(invalid, mixed, checker)
    # Nonmonotone weights can reverse a checked cumulative dominance.
    faster, slower = [4, 1, 1, 1], [1, 1, 1, 4]
    subject.checked_response_order(faster, slower, checker)
    assert sum(x * w for x, w in zip(faster, (0, 0, 0, 1), strict=True)) < sum(
        x * w for x, w in zip(slower, (0, 0, 0, 1), strict=True)
    )
    bad = {
        "left": {"first": 1, "second": 1, "third": 1, "fourth": 0},
        "right": {"first": 1, "second": 1, "third": 1, "fourth": 1},
    }
    result = subprocess.run(
        [checker],
        input=json.dumps({"pairs": [bad]}).encode(),
        capture_output=True,
        check=False,
    )
    assert result.returncode != 0
    valid = {
        "left": {"first": 4, "second": 1, "third": 1, "fourth": 1},
        "right": {"first": 1, "second": 1, "third": 1, "fourth": 4},
    }
    requests: list[dict[str, object]] = [
        {"pairs": []},
        {"pairs": [valid] * 129},
        {"pairs": [valid, bad]},
        {"pairs": [{"left": valid["right"], "right": valid["left"]}]},
        {"pairs": None},
    ]
    for request in requests:
        refused = subprocess.run(
            [checker],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
        )
        assert refused.returncode != 0
    for pairs in ([], [(mixed, tie)] * 129):
        with pytest.raises(ValueError, match="batch"):
            subject.checked_response_pairs(pairs, checker)
