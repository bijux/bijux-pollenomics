"""Check conditional source-owned zero-resolution plans and refusal paths."""

from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess

import pytest

from bijux_pollenomics_dev.lra_validation import deepest_resolution_plan as plan_module
from bijux_pollenomics_dev.lra_validation.deepest_pollen import deepest_possibilities
from bijux_pollenomics_dev.lra_validation.deepest_resolution_plan import (
    checked_zero_resolution_plan,
    checked_zero_resolution_plans,
    source_zero_resolution_plan,
    source_zero_resolution_plans,
)

ROOT = next(
    p
    for p in Path(__file__).resolve().parents
    if (p / "packages/bijux-pollenomics/pyproject.toml").is_file()
)
REPORT = ROOT / "docs/report/propagation/source-first-observed/report.json"
DIGEST = "9d399326f4c9a476df31a062a7f97aeb9f97570dbbf0477449e29d840c75cb45"


def test_source_plans_with_compiled_checker() -> None:
    binary = os.environ.get("BIJUX_LRA_DEEPEST_PLAN_CHECKER")
    if binary is None:
        pytest.skip("Compiled deepest plan checker was not selected")
    checker = Path(binary)
    raw = REPORT.read_bytes()
    assert sha256(raw).hexdigest() == DIGEST
    source = json.loads(raw)
    counts = {}
    first = None
    batch = []
    expected: list[tuple[tuple[str, ...], bool]] = []
    for site in source["sites"]:
        count = 0
        for inventory in site["feature_sample_inventories"]:
            rows = inventory["rows"]
            states = tuple(
                None
                if row["observation"] is None
                else row["observation"]["source_value"] > 0
                for row in rows
            )
            ids = tuple(row["sample_id"] for row in rows)
            outcome = deepest_possibilities(states)
            selected = tuple(ids[i] for i in outcome.earlier_unknowns)
            batch.append((states, ids, selected))
            expected.append(((), True))
            if selected:
                batch.append((states, ids, selected[1:]))
                expected.append(((selected[0],), False))
                if first is None:
                    first = (site["site_id"], inventory["variable_id"], selected)
            count += 1
        counts[site["site_id"]] = count
    assert len(batch) == 231
    plans = checked_zero_resolution_plans(tuple(batch), checker)
    assert len(plans) == len(expected)
    for plan, (remaining, unique) in zip(plans, expected, strict=True):
        assert plan.remaining_predecessors == remaining
        assert plan.reported_positive_unique is unique
    assert counts == {"neotoma:site:12": 58, "neotoma:site:3009": 70}
    assert first is not None
    site_id, variable_id, selected = first
    source_partial, source_full = source_zero_resolution_plans(
        ROOT,
        ((site_id, variable_id, selected[1:]), (site_id, variable_id, selected)),
        checker,
    )
    assert source_partial["remaining_predecessor_sample_ids"] == [selected[0]]
    assert source_partial["reported_positive_unique"] is False
    assert source_full["remaining_predecessor_sample_ids"] == []
    assert source_full["reported_positive_unique"] is True
    assert source_full == source_zero_resolution_plan(
        ROOT, site_id, variable_id, selected, checker
    )


def test_plan_checker_refuses_invalid_requests() -> None:
    binary = os.environ.get("BIJUX_LRA_DEEPEST_PLAN_CHECKER")
    if binary is None:
        pytest.skip("Compiled deepest plan checker was not selected")
    checker = Path(binary)
    states = (None, True, None)
    ids = ("deep", "known", "later")
    plan = checked_zero_resolution_plan(states, ids, ("deep", "later"), checker)
    assert plan.remaining_predecessors == ()
    assert plan.selected_outside_predecessors == ("later",)
    assert plan.reported_positive_unique is True
    no_positive = checked_zero_resolution_plan((None,), ("only",), ("only",), checker)
    assert no_positive.reported_positive_unique is None
    for selected in (("missing",), ("known",), ("deep", "deep")):
        with pytest.raises(ValueError):
            checked_zero_resolution_plan(states, ids, selected, checker)
    request = {
        "values": [0, 2, 0],
        "mask": [True, False, False],
        "remaining": 0,
        "reported": 1,
    }

    def run(payload: object) -> tuple[int, bytes]:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            check=False,
            timeout=60,
        )
        return result.returncode, result.stdout

    assert run(request) == (0, b"accepted\n")
    assert run([request, request]) == (0, b"accepted\n")
    assert run([]) == (1, b"rejected\n")
    assert run([request] * 1025) == (1, b"rejected\n")
    assert run([request, request | {"remaining": 1}]) == (1, b"rejected\n")
    assert run(
        [request, {key: value for key, value in request.items() if key != "reported"}]
    ) == (1, b"rejected\n")
    batch = checked_zero_resolution_plans(((states, ids, ("deep", "later")),), checker)
    assert batch == (plan,)
    with pytest.raises(ValueError, match="checker refused"):
        checked_zero_resolution_plans(
            ((states, ids, ("deep",)),), Path("/usr/bin/false")
        )
    with pytest.raises(ValueError, match="batch"):
        source_zero_resolution_plans(ROOT, (), checker)
    with pytest.raises(ValueError, match="batch"):
        checked_zero_resolution_plans((), checker)
    with pytest.raises(ValueError, match="unknown"):
        checked_zero_resolution_plans(((states, ids, ("known",)),), checker)
    mutations: tuple[dict[str, object], ...] = (
        {"remaining": 1},
        {"reported": 0},
        {"mask": []},
        {"values": [3, 2, 0]},
    )
    for changes in mutations:
        assert run(request | changes) == (1, b"rejected\n")
    missing = dict(request)
    del missing["reported"]
    assert run(missing) == (1, b"rejected\n")


def test_source_batch_refuses_an_unknown_owner_before_checking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    source: dict[str, object] = {
        "sites": [
            {
                "site_id": "site",
                "feature_sample_inventories": [
                    {
                        "variable_id": "variable",
                        "rows": [{"sample_id": "sample", "observation": None}],
                    }
                ],
            }
        ]
    }
    reconstructions: list[Path] = []

    def readiness(root: Path) -> dict[str, object]:
        reconstructions.append(root)
        return source

    monkeypatch.setattr(plan_module, "_source_readiness", readiness)
    with pytest.raises(ValueError, match="Source site identity"):
        source_zero_resolution_plans(
            ROOT,
            (("site", "variable", ()), ("missing", "variable", ())),
            Path("/usr/bin/false"),
        )
    assert reconstructions == [ROOT]
