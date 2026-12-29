"""Exercise exact group coverage decisions through the final evaluator."""

from dataclasses import replace
import json
from typing import Any

import pytest

from bijux_pollenomics.analysis.lra_validation.contracts import ValidationRefusal
from bijux_pollenomics.analysis.lra_validation.evaluation.api import (
    evaluate_final,
    validate_evaluation_policy,
)
from bijux_pollenomics.analysis.lra_validation.evaluation.contracts import (
    EvaluationResult,
)

from .support import (
    ACCESS,
    bind_prediction,
    policy_payload,
    rows_fixture,
    scope_fixture,
)


def _evaluate(
    hits: int,
    total: int,
    *,
    duplicate_miss: bool = False,
    mixed_last: bool = False,
    partial: bool = False,
    missing: bool = False,
    omitted: bool = False,
) -> tuple[EvaluationResult, list[dict[str, Any]]]:
    old = scope_fixture()
    sites = list(old.sites[:2])
    support = old.sites[2].support
    assert support is not None
    for i in range(total + int(duplicate_miss)):
        group = min(i, total - 1)
        sites.append(
            replace(
                old.sites[2],
                record_id=f"t{i}",
                site_id=f"siteX{group}",
                group_id=f"x{group}",
                block_id=f"bx{group}",
                bin_id=f"bin{i}",
                vegetation_observation_id=f"vX{i}",
                pollen_observation_id=f"pX{i}",
                support=replace(
                    support,
                    longitude=10 + group / 10,
                    footprint_sha256=f"{group + 10:064x}",
                ),
            )
        )
    fold = replace(
        old.folds[0],
        test_record_ids=tuple(s.record_id for s in sites[2:]),
        test_group_ids=tuple(f"x{j}" for j in range(total)),
    )
    scope = replace(
        old,
        sites=tuple(sites),
        folds=(fold,),
        dependency_graph=tuple((s.record_id, ()) for s in sites),
    )
    spec = policy_payload(scope)
    for cell in spec["cells"]:
        cell.update(nominal_predictive_coverage=0.75, coverage_tolerance=0.05)
    policy = validate_evaluation_policy(spec, scope=scope, first_test_access_at=ACCESS)
    rows = []
    for row in rows_fixture(scope):
        index = int(row.record_id[1:])
        if omitted and index == total - 1:
            continue
        if row.interval:
            limits = (
                row.interval.limits
                if index < hits
                else (("a", 0.1, 0.3), ("b", 0.7, 0.9))
            )
            if partial and index == hits:
                limits = (("a", 0.4, 0.8), ("b", 0.7, 0.9))
            if mixed_last and index == total:
                limits = row.interval.limits
            interval = (
                None
                if missing and index == 0
                else replace(row.interval, nominal_coverage=0.75, limits=limits)
            )
            row = bind_prediction(replace(row, interval=interval))
        rows.append(row)
    result = evaluate_final(policy, scope=scope, rows=tuple(rows))
    return result, json.loads(result.canonical_result_json)["cells"]


@pytest.mark.parametrize(
    ("hits", "total", "expected"),
    [
        (69, 100, False),
        (7, 10, True),
        (71, 100, True),
        (3, 4, True),
        (79, 100, True),
        (4, 5, True),
        (81, 100, False),
    ],
)
def test_coverage_boundaries_on_both_targets(
    hits: int, total: int, expected: bool
) -> None:
    result, cells = _evaluate(hits, total)
    assert len(cells) == 2
    assert all(cell["paired_scored_groups"] == total for cell in cells)
    assert all(cell["criteria"]["predictive_coverage"] is expected for cell in cells)
    assert all(
        all(
            value
            for key, value in cell["criteria"].items()
            if key != "predictive_coverage"
        )
        for cell in cells
    )
    assert result.status == ("passed" if expected else "failed")


def test_unequal_group_sizes_preserve_group_weight() -> None:
    result, cells = _evaluate(4, 5, duplicate_miss=True)
    assert result.status == "passed"
    assert all(
        cell["predictive_coverage"] == 0.8 and cell["paired_scored_groups"] == 5
        for cell in cells
    )


def test_mixed_coverage_in_unequal_group_uses_its_own_record_mean() -> None:
    result, cells = _evaluate(3, 5, duplicate_miss=True, mixed_last=True)
    assert result.status == "passed"
    assert all(
        cell["predictive_coverage"] == 0.7
        and cell["paired_scored_groups"] == 5
        and cell["criteria"]["predictive_coverage"]
        for cell in cells
    )


def test_partial_taxon_hits_remain_exact_before_group_averaging() -> None:
    result, cells = _evaluate(3, 5, partial=True)
    assert result.status == "passed"
    assert all(
        cell["predictive_coverage"] == 0.7 and cell["criteria"]["predictive_coverage"]
        for cell in cells
    )


def test_missing_interval_is_ineligible() -> None:
    result, cells = _evaluate(4, 5, missing=True)
    assert result.status == "ineligible"
    assert all(
        cell["predictive_coverage"] is None
        and not cell["criteria"]["predictive_coverage"]
        for cell in cells
    )


def test_omitted_required_group_is_refused() -> None:
    with pytest.raises(ValidationRefusal):
        _evaluate(4, 5, omitted=True)
