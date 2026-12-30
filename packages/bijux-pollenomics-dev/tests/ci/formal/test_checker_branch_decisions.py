"""Exercise typed checker decisions without claiming verified JSON decoding."""

import json
import os
from pathlib import Path
import subprocess

import pytest


def _run(checker: Path, payload: object) -> tuple[int, bytes]:
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(payload).encode(),
        capture_output=True,
        check=False,
        timeout=15,
    )
    return result.returncode, result.stdout


def test_age_window_branch_decisions() -> None:
    selected = os.environ.get("BIJUX_LRA_AGE_CHECKER")
    if selected is None:
        pytest.skip("governed age-window checker was not selected")
    checker = Path(selected)
    base = {
        "numerator": 2700,
        "denominator": 1,
        "lower": 2700,
        "upper": 3200,
        "selected": True,
    }
    assert _run(checker, base) == (0, b"accepted\n")
    assert _run(checker, base | {"output": "branch"}) == (0, b"selected\n")
    outside = base | {"numerator": 3200, "selected": False}
    assert _run(checker, outside) == (0, b"accepted\n")
    assert _run(checker, outside | {"output": "branch"}) == (0, b"excluded\n")
    for change in (
        {"selected": False},
        {"denominator": 0},
        {"upper": 2700},
        {"output": "unknown"},
        {"output": None},
    ):
        assert _run(checker, base | change) == (1, b"rejected\n")
    result = subprocess.run(
        [str(checker)], input=b"{", capture_output=True, check=False, timeout=15
    )
    assert (result.returncode, result.stdout) == (1, b"rejected\n")


def test_finite_direction_branch_decisions() -> None:
    selected = os.environ.get("BIJUX_LRA_FINITE_DIRECTION_CHECKER")
    if selected is None:
        pytest.skip("governed finite-direction checker was not selected")
    checker = Path(selected)
    axis = ["a", "b", "c"]
    for first, second, expected in (
        ((1, 2, 2), (2, 1, 1), (0, b"increasing\n")),
        ((2, 1, 1), (1, 2, 2), (0, b"decreasing\n")),
        ((1, 2, 2), (2, 4, 4), (0, b"equal\n")),
        ((1, 3, 1), (1, 1, 3), (2, b"unsupported-mixed\n")),
    ):
        rows = [
            {"taxon": name, "first": a, "second": b, "weight": 1}
            for name, a, b in zip(axis, first, second, strict=True)
        ]
        request = {"first_axis": axis, "second_axis": axis, "focal": "a", "rows": rows}
        assert _run(checker, request) == expected
    assert _run(checker, request | {"focal": "missing"}) == (1, b"rejected\n")


def test_playback_partition_matches_source_producer() -> None:
    from bijux_pollenomics.reporting.map_playback.source_chronology import (
        _partition_oldest_to_present,
    )

    selected = os.environ.get("BIJUX_LRA_PLAYBACK_PARTITION_CHECKER")
    if selected is None:
        pytest.skip("governed playback-partition checker was not selected")
    checker = Path(selected)

    def request(younger: float, older: float) -> dict[str, object]:
        frames = _partition_oldest_to_present(younger, older, width_bp=100)
        bounds = [
            younger,
            older,
            *(v for frame in frames for v in (frame.younger_bp, frame.older_bp)),
        ]
        ratios = [
            (value, 1) if isinstance(value, int) else value.as_integer_ratio()
            for value in bounds
        ]
        scale = max(denominator for _, denominator in ratios)
        numbers = [
            numerator * (scale // denominator) for numerator, denominator in ratios
        ]
        return {
            "scale": scale,
            "younger": numbers[0],
            "older": numbers[1],
            "frames": [
                {"younger": numbers[index], "older": numbers[index + 1]}
                for index in range(2, len(numbers), 2)
            ],
        }

    for lower, upper in ((0.2, 100.2), (0.2, 300.2), (0.2, 0.2)):
        assert _run(checker, request(lower, upper)) == (0, b"accepted\n")
    full = request(0.2, 300.2)
    frames = full["frames"]
    assert isinstance(frames, list)
    for altered in (frames[1:], frames[:-1], frames[:1] + frames[2:]):
        assert _run(checker, full | {"frames": altered}) == (1, b"rejected\n")
    assert _run(checker, full | {"scale": 0}) == (1, b"rejected\n")
    assert _run(checker, full | {"frames": []}) == (1, b"rejected\n")
    assert _run(checker, {"frames": "not a list"}) == (1, b"rejected\n")


def test_sead_capture_posture_matches_source_producer() -> None:
    from bijux_pollenomics.collection.sources.sead.review.inventory import (
        inventory_summary,
    )

    selected = os.environ.get("BIJUX_LRA_SEAD_CAPTURE_POSTURE_CHECKER")
    if selected is None:
        pytest.skip("governed SEAD capture posture checker was not selected")
    checker = Path(selected)
    families = (
        "dating_range_rows",
        "relative_period_rows",
        "analysis_entity_age_rows",
        "geochronology_rows",
        "dendro_date_rows",
    )
    scalar_examples: list[tuple[dict[str, object], int]] = [
        ({"time_start_bp": 10, "time_end_bp": 10}, 1),
        ({"time_start_bp": 50, "time_end_bp": 10}, 1),
        ({"time_start_bp": -10, "time_end_bp": 0}, 1),
        ({"time_start_bp": None, "time_end_bp": 10}, 0),
        ({"time_start_bp": 1.0, "time_end_bp": 2.0}, 0),
        ({"time_start_bp": True, "time_end_bp": False}, 0),
    ]
    # Legacy capture counts integer endpoints without validating chronology.
    for row, expected in scalar_examples:
        assert inventory_summary([row])["numeric_interval_row_count"] == expected
    examples: list[list[dict[str, object]]] = [
        [],
        [{}],
        *[[row] for row, _ in scalar_examples],
    ]
    examples.extend([[{family: [{}]}] for family in families])
    for rows in examples:
        summary = inventory_summary(rows)
        request = {
            "numeric": summary["numeric_interval_row_count"],
            "dating": summary["dating_range_row_count"],
            "relative": summary["relative_period_row_count"],
            "entityAge": summary["analysis_entity_age_row_count"],
            "geochronology": summary["geochronology_row_count"],
            "dendro": summary["dendro_date_row_count"],
            "reported": summary["temporal_capture_posture"]
            == "linked_chronology_captured",
        }
        assert _run(checker, [request]) == (0, b"accepted\n")
        assert _run(checker, [request | {"reported": not request["reported"]}]) == (
            1,
            b"rejected\n",
        )
    assert _run(checker, [{"numeric": -1}]) == (1, b"rejected\n")
