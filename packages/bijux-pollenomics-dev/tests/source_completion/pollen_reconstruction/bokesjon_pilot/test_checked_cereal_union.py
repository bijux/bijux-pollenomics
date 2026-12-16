"""Bind conditional union arithmetic to the retained KRAG cereal reader."""

from __future__ import annotations

from copy import deepcopy
import json
import os
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_sedge_review,
)


def _check(executable: Path, request: object) -> bool:
    response = subprocess.run(
        [str(executable)],
        input=json.dumps(request).encode(),
        capture_output=True,
        timeout=15,
        check=False,
    )
    if (response.returncode, response.stdout) not in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
    ):
        pytest.fail("Conditional union checker returned an invalid response")
    return response.returncode == 0


def test_krag_conditional_cereal_union_shadow() -> None:
    selected = os.environ.get("BIJUX_LRA_CEREAL_UNION_CHECKER")
    if selected is None:
        pytest.skip("Compiled conditional union checker was not selected")
    executable = Path(selected)
    root = Path.cwd()
    result = read_sedge_review(root)
    assert (
        result["source_sha256"]
        == "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"
    )
    assert result["reported_cereal_nisp"] == 30
    assert result["cereal_union_bounds"] == {"lower": 27, "upper": None}
    assert result["cereal_ppe_excluded_unique_grains"] is None
    assert (
        "distinct sample owners counting disjoint grains"
        in result["cereal_union_condition"]
    )
    rows: list[dict[str, Any]] = []
    for sample in result["samples"]:
        first = sample["cereal_undifferentiated"]
        second = sample["cereal_type"]
        bounds = sample["cereal_union_bounds"]
        for cell in (first, second):
            if cell["count"] is None:
                assert cell["state"].startswith("omitted_")
            else:
                assert type(cell["count"]) is int and cell["count"] >= 0
                assert cell["state"] in ("reported_positive", "reported_zero")
        rows.append(
            {
                "owner": sample["sample_id"],
                "first": first["count"],
                "second": second["count"],
                "lower": bounds["lower"],
                "upper": bounds["upper"],
            }
        )
    assert [(r["first"], r["second"], r["lower"], r["upper"]) for r in rows] == [
        (None, 4, 4, None),
        (1, 6, 6, 7),
        (None, 11, 11, None),
        (2, 6, 6, 8),
    ]
    request = {"rows": rows, "disjoint": True, **result["cereal_union_bounds"]}
    assert _check(executable, request)
    assert _check(executable, {**request, "rows": list(reversed(rows))})
    for altered in (
        {**request, "disjoint": False},
        {**request, "lower": 30},
        {**request, "upper": 30},
        {**request, "rows": [*rows, rows[0]]},
        {**request, "rows": []},
    ):
        assert not _check(executable, altered)
    changed = deepcopy(request)
    changed["rows"][0]["second"] += 1
    assert not _check(executable, changed)
    zero = {"owner": 1, "first": 0, "second": 4, "lower": 4, "upper": 4}
    omitted = {"owner": 1, "first": None, "second": 4, "lower": 4, "upper": None}
    assert _check(
        executable, {"rows": [zero], "disjoint": True, "lower": 4, "upper": 4}
    )
    assert _check(
        executable, {"rows": [omitted], "disjoint": True, "lower": 4, "upper": None}
    )
    assert not _check(
        executable, {"rows": [omitted], "disjoint": True, "lower": 4, "upper": 4}
    )

    # Two fully reported owners: overlap 0..2 yields the first union 8..6,
    # while overlap 0..1 yields the second union 7..6. The resulting sums
    # all lie in the declared 12..15 interval under disjoint ownership.
    known = [
        {"owner": 1, "first": 2, "second": 6, "lower": 6, "upper": 8},
        {"owner": 2, "first": 1, "second": 6, "lower": 6, "upper": 7},
    ]
    complete = {"rows": known, "disjoint": True, "lower": 12, "upper": 15}
    assert _check(executable, complete)
    assert {8 - left + 7 - right for left in range(3) for right in range(2)} == {
        12,
        13,
        14,
        15,
    }
    assert not _check(executable, {**complete, "lower": 13})
    assert not _check(executable, {**complete, "upper": 14})
    for index, endpoint, wrong in ((0, "lower", 7), (0, "upper", 7)):
        altered = deepcopy(complete)
        altered["rows"][index][endpoint] = wrong
        assert not _check(executable, altered)


def test_finite_owner_union_uses_retained_rows_and_declared_capacity() -> None:
    import sys

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.finite_cereal_union import (
        check_finite_owner,
    )

    selected = os.environ.get("BIJUX_LRA_CEREAL_UNION_CHECKER")
    if selected is None:
        pytest.skip("Compiled conditional union checker was not selected")
    binary = Path(selected)
    for target in (6, 7):
        result = check_finite_owner(
            Path.cwd(), owner=233253, capacity=7, target=target, checker=binary
        )
        assert (
            result["cereal_undifferentiated_count"],
            result["cereal_type_count"],
            result["target_union"],
        ) == (
            1,
            6,
            target,
        )
        assert (
            result["source_sha256"]
            == "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc"
        )
    assert (
        check_finite_owner(
            Path.cwd(), owner=233253, capacity=6, target=6, checker=binary
        )["target_union"]
        == 6
    )
    for owner, capacity, target in (
        (233253, 6, 7),
        (233253, 7, 5),
        (233254, 20, 11),
        (999, 7, 6),
    ):
        with pytest.raises(ValueError):
            check_finite_owner(
                Path.cwd(),
                owner=owner,
                capacity=capacity,
                target=target,
                checker=binary,
            )
    cli = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.finite_cereal_union",
            str(Path.cwd()),
            "--checker",
            str(binary),
            "--owner",
            "233255",
            "--capacity",
            "7",
            "--target",
            "7",
        ],
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert cli.returncode == 0, cli.stderr.decode()
    assert json.loads(cli.stdout)["sample_id"] == 233255


def test_finite_owner_checker_refuses_changed_owner_bounds_and_protocol() -> None:
    selected = os.environ.get("BIJUX_LRA_CEREAL_UNION_CHECKER")
    if selected is None:
        pytest.skip("Compiled conditional union checker was not selected")
    binary = Path(selected)
    row = {"owner": 1, "first": 2, "second": 3, "lower": 3, "upper": 5}
    request: dict[str, Any] = {
        "rows": [row],
        "disjoint": True,
        "lower": 3,
        "upper": 5,
        "finite_owner": {"row": 0, "owner": 1, "capacity": 4, "target": 4},
    }

    def run(value: dict[str, Any]) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(binary)],
            input=json.dumps(value).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"finite-owner-accepted\n")
    fully_overlapping = deepcopy(request)
    fully_overlapping["finite_owner"].update(capacity=3, target=3)
    assert run(fully_overlapping) == (0, b"finite-owner-accepted\n")
    for field, value in (
        ("owner", 2),
        ("row", 1),
        ("capacity", 3),
        ("target", 2),
        ("target", 6),
    ):
        changed = deepcopy(request)
        changed["finite_owner"][field] = value
        assert run(changed) == (1, b"rejected\n")
    for bad in (None, dict[str, object](), "bad"):
        changed = deepcopy(request)
        changed["finite_owner"] = bad
        assert run(changed) == (1, b"rejected\n")
    legacy = deepcopy(request)
    del legacy["finite_owner"]
    assert run(legacy) == (0, b"accepted\n")
    empty = {
        "rows": [{"owner": 1, "first": 0, "second": 0, "lower": 0, "upper": 0}],
        "disjoint": True,
        "lower": 0,
        "upper": 0,
        "finite_owner": {"row": 0, "owner": 1, "capacity": 0, "target": 0},
    }
    assert run(empty) == (0, b"finite-owner-accepted\n")


def test_legacy_checker_acknowledgment_cannot_qualify_finite_owner(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.finite_cereal_union import (
        check_finite_owner,
    )

    monkeypatch.setattr(
        subprocess,
        "run",
        lambda args, **_kwargs: subprocess.CompletedProcess(
            args, 0, b"accepted\n", b""
        ),
    )
    with pytest.raises(ValueError, match="checker refused"):
        check_finite_owner(
            Path.cwd(), owner=233253, capacity=7, target=6, checker=Path("legacy")
        )
