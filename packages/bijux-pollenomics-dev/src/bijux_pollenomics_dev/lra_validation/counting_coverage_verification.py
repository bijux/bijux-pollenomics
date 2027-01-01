"""Verify all retained counting draws and marginals using scalar equations."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
from pathlib import Path
from typing import Any

_WALD_Z = 1.959963984540054
_PROTOCOL_SHA256 = "8c3b4cd0349f17d63e02d9713b841d35cff280d69aa5442f0ec6b3ea84aed22e"
_RETAINED_DRAWS_SHA256 = (
    "a1702023111a8c25d7da90d57992870d2f7fdb1e480bc811930b71c1765e58e3"
)


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def _flag(value: str, field: str) -> bool:
    _require(value in {"True", "False"}, f"Invalid {field} flag")
    return value == "True"


def verify_counting_coverage(
    *, repository: Path, protocol_path: Path, products: Path, output: Path
) -> dict[str, Any]:
    """Recompute all quotient derivatives without importing the inverse engine."""
    repository = repository.resolve()
    if any(
        not p.resolve().is_relative_to(repository)
        for p in (protocol_path, products, output)
    ):
        raise ValueError(
            "Counting review inputs and output must be owned by the repository"
        )
    if output.exists() or not output.resolve().is_relative_to(repository / "artifacts"):
        raise ValueError("Counting review output must be an absent artifacts file")
    paths = [
        protocol_path,
        products / "report.json",
        products / "replicate-taxon-results.csv",
        products / "actual-multinomial-draws.jsonl",
    ]
    captured = {p: p.read_bytes() for p in paths}
    _require(
        hashlib.sha256(captured[protocol_path]).hexdigest() == _PROTOCOL_SHA256,
        "Counting review protocol differs from the frozen contract",
    )
    protocol: dict[str, Any] = json.loads(captured[protocol_path])
    pins = {
        (
            "protocol.json" if p == protocol_path else "products/" + p.name
        ): hashlib.sha256(captured[p]).hexdigest()
        for p in paths
    }
    rows = list(
        csv.DictReader(
            io.StringIO(
                captured[products / "replicate-taxon-results.csv"].decode("utf-8"),
                newline="",
            )
        )
    )
    index = {(r["case"], int(r["replicate"]), r["taxon"]): r for r in rows}
    cases = {c["name"]: c for c in protocol["cases"]}
    truths = {t["name"]: t["vector"] for t in protocol["truths"]}
    axis = protocol["taxon_axis"]
    replicates = protocol["replicates_per_case"]
    _require(
        len(cases) == len(protocol["cases"]) and bool(cases),
        "Duplicate or empty case roster",
    )
    _require(len(truths) == len(protocol["truths"]), "Duplicate truth roster")
    _require(
        len(axis) == len(set(axis)) and bool(axis), "Duplicate or empty taxon roster"
    )
    _require(type(replicates) is int and replicates > 1, "Invalid replicate roster")
    expected_draws = {(name, rep) for name in cases for rep in range(replicates)}
    expected_rows = {
        (name, rep, taxon) for name, rep in expected_draws for taxon in axis
    }
    _require(
        len(index) == len(rows) and set(index) == expected_rows,
        "Marginal keys do not match the protocol roster",
    )
    ppe = protocol["source_ppe"]
    totals = protocol["fixed_panel_totals"]
    max_cover = max_variance = 0.0
    seen_draws: set[tuple[str, int]] = set()
    comparison_count = 0
    for line in captured[products / "actual-multinomial-draws.jsonl"].splitlines():
        draw = json.loads(line)
        key = (draw["case"], draw["replicate"])
        _require(
            type(draw["replicate"]) is int
            and key in expected_draws
            and key not in seen_draws,
            "Duplicate or unexpected draw key",
        )
        seen_draws.add(key)
        counts = draw["site_counts"]
        _require(len(counts) == len(totals), "Draw site count differs")
        _require(
            all(
                len(row) == len(axis)
                and sum(row) == n
                and all(type(v) is int and v >= 0 for v in row)
                for row, n in zip(counts, totals, strict=True)
            ),
            "Invalid fixed-total multinomial draw",
        )
        case = cases[draw["case"]]
        truth = truths[case["truth"]]
        factors = [
            [
                1.0
                / (
                    k
                    * p
                    * (
                        1.5
                        if case["assumed_deposition"]
                        == "multiply_only_Alnus_column_by_1.5"
                        and j == 0
                        else 1.0
                    )
                )
                for j, (k, p) in enumerate(zip(site, ppe, strict=True))
            ]
            for site in protocol["fixed_deposition"]
        ]
        weights = [
            math.fsum(counts[s][j] * factors[s][j] for s in range(len(totals)))
            for j in range(len(axis))
        ]
        weight_sum = math.fsum(weights)
        for i, taxon in enumerate(axis):
            cover = weights[i] / weight_sum
            # Independent marginal multinomial quadratic form, expanded in counts.
            variance = 0.0
            for s, n in enumerate(totals):
                derivative = [
                    factors[s][j] * ((1.0 if i == j else 0.0) - cover) / weight_sum
                    for j in range(len(axis))
                ]
                variance += (
                    math.fsum(
                        counts[s][j] * derivative[j] ** 2 for j in range(len(axis))
                    )
                    - math.fsum(counts[s][j] * derivative[j] for j in range(len(axis)))
                    ** 2
                    / n
                )
            row = index[(draw["case"], draw["replicate"], taxon)]
            max_cover = max(max_cover, abs(cover - float(row["cover"])))
            max_variance = max(
                max_variance, abs(variance - float(row["counting_variance"]))
            )
            _require(
                math.isclose(cover, float(row["cover"]), rel_tol=2e-12, abs_tol=2e-14),
                "Stored cover differs from scalar estimate",
            )
            _require(
                math.isclose(
                    variance,
                    float(row["counting_variance"]),
                    rel_tol=2e-12,
                    abs_tol=2e-18,
                ),
                "Stored variance differs from scalar estimate",
            )
            se = float(row["standard_error"])
            _require(
                math.isfinite(se)
                and se >= 0
                and math.isclose(
                    se**2,
                    variance,
                    rel_tol=2e-12,
                    abs_tol=2e-18,
                ),
                "Stored standard error differs from scalar variance",
            )
            _require(float(row["truth"]) == truth[i], "Stored truth differs")
            estimate = float(row["cover"])
            lower, upper = estimate - _WALD_Z * se, estimate + _WALD_Z * se
            _require(
                math.isclose(
                    float(row["unclipped_wald_lower"]),
                    lower,
                    rel_tol=2e-12,
                    abs_tol=2e-14,
                )
                and math.isclose(
                    float(row["unclipped_wald_upper"]),
                    upper,
                    rel_tol=2e-12,
                    abs_tol=2e-14,
                ),
                "Wald interval differs from estimate and standard error",
            )
            _require(
                _flag(row["truth_covered"], "truth coverage")
                == (lower <= truth[i] <= upper),
                "Wald coverage flag differs",
            )
            pooled = sum(c[i] for c in counts)
            _require(int(row["pooled_count"]) == pooled, "Pooled count differs")
            _require(
                _flag(row["zero_pooled_count"], "zero pooled count") == (pooled == 0),
                "Zero pooled count flag differs",
            )
            _require(
                _flag(row["zero_standard_error"], "zero standard error")
                == (se == 0.0)
                == (variance == 0.0),
                "Zero standard error flag differs",
            )
            comparison_count += 2
    _require(seen_draws == expected_draws, "Draw keys do not match the protocol roster")
    report = json.loads(captured[products / "report.json"])
    _require(
        len(report["cases"]) == len(cases)
        and {case["case"]["name"] for case in report["cases"]} == set(cases),
        "Report case roster differs",
    )
    for case in report["cases"]:
        _require(
            case["case"] == cases[case["case"]["name"]],
            "Report case definition differs",
        )
        _require(
            case["attempts"] == case["accepted"] == replicates
            and case["refusals"] == [],
            "Report attempt or refusal count differs",
        )
        _require(
            len(case["metrics"]) == len(axis)
            and {metric["taxon"] for metric in case["metrics"]} == set(axis),
            "Report taxon roster differs",
        )
        for metric in case["metrics"]:
            selected = [
                r
                for r in rows
                if r["case"] == case["case"]["name"] and r["taxon"] == metric["taxon"]
            ]
            _require(
                len(selected) == metric["accepted"] == replicates,
                "Report accepted count differs",
            )
            _require(
                sum(r["truth_covered"] == "True" for r in selected)
                == metric["covered"],
                "Report coverage count differs",
            )
            _require(
                sum(r["zero_standard_error"] == "True" for r in selected)
                == metric["zero_standard_error_replicates"],
                "Report zero standard error count differs",
            )
            _require(
                sum(r["zero_pooled_count"] == "True" for r in selected)
                == metric["zero_pooled_count_replicates"],
                "Report zero pooled count differs",
            )
            coverage = metric["covered"] / replicates
            _require(
                math.isclose(
                    metric["coverage"], coverage, rel_tol=2e-12, abs_tol=2e-14
                ),
                "Report coverage differs",
            )
            _require(
                math.isclose(
                    metric["coverage_monte_carlo_standard_error"],
                    math.sqrt(coverage * (1 - coverage) / replicates),
                    rel_tol=2e-12,
                    abs_tol=2e-14,
                ),
                "Report Monte Carlo standard error differs",
            )
            estimates = [float(row["cover"]) for row in selected]
            target = float(selected[0]["truth"])
            mean = math.fsum(estimates) / replicates
            summaries = {
                "bias": mean - target,
                "rmse": math.sqrt(
                    math.fsum((value - target) ** 2 for value in estimates) / replicates
                ),
                "empirical_variance": math.fsum(
                    (value - mean) ** 2 for value in estimates
                )
                / (replicates - 1),
                "mean_plugin_counting_variance": math.fsum(
                    float(row["counting_variance"]) for row in selected
                )
                / replicates,
            }
            for name, expected_value in summaries.items():
                _require(
                    math.isclose(
                        metric[name], expected_value, rel_tol=2e-12, abs_tol=2e-14
                    ),
                    f"Report {name} differs",
                )
    _require(
        pins
        == {
            (
                "protocol.json" if p == protocol_path else "products/" + p.name
            ): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in paths
        },
        "Counting review sources changed during verification",
    )
    _require(
        pins["products/actual-multinomial-draws.jsonl"] == _RETAINED_DRAWS_SHA256,
        "Counting review draw source differs from the retained historical packet",
    )
    result = {
        "native_exit": 0,
        "scope": "Independent scalar review of retained synthetic counting diagnostics; no empirical truth or coverage certification.",
        "draws_reviewed": len(seen_draws),
        "marginals_reviewed": comparison_count // 2,
        "scalar_cover_and_variance_comparisons": comparison_count,
        "max_cover_absolute_difference": max_cover,
        "max_variance_absolute_difference": max_variance,
        "source_pins_unchanged": pins,
        "poor_outcomes_preserved": True,
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    return result


def main() -> int:
    """Write the independent all-values review separately from numerical products."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--protocol", required=True, type=Path)
    parser.add_argument("--products", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = verify_counting_coverage(
        repository=args.repository,
        protocol_path=args.protocol,
        products=args.products,
        output=args.output,
    )
    print(json.dumps({k: v for k, v in result.items() if k != "source_pins_unchanged"}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
