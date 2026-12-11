"""Budget accounting for caller supplied numerical solvers."""

from __future__ import annotations

from collections.abc import Callable

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.optimization.solver import OptimizationResult, optimize_box


@pytest.mark.parametrize("swallow_budget", [False, True])
def test_custom_backend_budget_caps_calls_and_retains_best_failure(
    swallow_budget: bool,
) -> None:
    evaluated: list[np.ndarray] = []

    def objective(candidate: np.ndarray) -> float:
        evaluated.append(candidate.copy())
        return float(np.dot(candidate, candidate))

    class SearchOptimizer:
        def solve(
            self,
            objective: Callable[[np.ndarray], float],
            *args: object,
            **kwargs: object,
        ) -> OptimizationResult:
            assert kwargs["tolerance"] == 0.125
            assert kwargs["max_evaluations"] == 2
            for candidate in ([0.8, 0.8], [0.5, 0.5], [0.1, 0.1]):
                try:
                    objective(np.asarray(candidate))
                except Exception:
                    if not swallow_budget:
                        raise
            return OptimizationResult(
                np.array([0.1, 0.1]), 0.02, 9, 9, True, "", "custom"
            )

    result = optimize_box(
        objective,
        np.zeros(2),
        np.ones(2),
        optimizer=SearchOptimizer(),
        max_evaluations=2,
        tolerance=0.125,
    )
    assert result.nfev == 2
    assert result.certification_nfev == 1
    assert len(evaluated) == result.nfev + result.certification_nfev
    assert not result.success
    assert result.nit == 0
    assert "completed iterations unavailable" in result.message
    np.testing.assert_array_equal(result.x, [0.5, 0.5])
    assert result.fun == 0.5


def test_legacy_custom_solver_signature_and_search_counts_remain_supported() -> None:
    class LegacyOptimizer:
        def solve(
            self,
            objective: Callable[[np.ndarray], float],
            lower: np.ndarray,
            upper: np.ndarray,
            *,
            rng: np.random.Generator,
            maxiter: int,
            popsize: int,
        ) -> OptimizationResult:
            assert maxiter == 200 and popsize == 10
            candidate = (lower + upper) / 2
            return OptimizationResult(
                candidate, objective(candidate), 1, 1, True, "", "legacy"
            )

    result = optimize_box(
        lambda x: float(x.sum()),
        np.zeros(2),
        np.ones(2),
        optimizer=LegacyOptimizer(),
        max_evaluations=1,
    )
    assert result.success
    assert result.nfev == 1
    assert result.as_dict()["certification_nfev"] == 1


@pytest.mark.parametrize("observed,reported", [(1, 99), (1, 2), (0, 1), (0, 0)])
def test_unbudgeted_backend_refuses_inconsistent_or_absent_search(
    observed: int, reported: int
) -> None:
    class CustomOptimizer:
        def solve(
            self,
            objective: Callable[[np.ndarray], float],
            *args: object,
            **kwargs: object,
        ) -> OptimizationResult:
            candidate = np.array([0.5, 0.5])
            for _ in range(observed):
                objective(candidate)
            return OptimizationResult(candidate, 0.5, 1, reported, True, "", "custom")

    with pytest.raises(ValidationError, match="nfev"):
        optimize_box(
            lambda x: float(np.dot(x, x)),
            np.zeros(2),
            np.ones(2),
            optimizer=CustomOptimizer(),
        )


def test_unbudgeted_backend_keeps_terminal_result_separate_from_search_best() -> None:
    evaluations: list[float] = []

    def objective(candidate: np.ndarray) -> float:
        value = float(np.dot(candidate, candidate))
        evaluations.append(value)
        return value

    class CustomOptimizer:
        def solve(
            self,
            objective: Callable[[np.ndarray], float],
            *args: object,
            **kwargs: object,
        ) -> OptimizationResult:
            objective(np.array([0.1, 0.1]))
            terminal = np.array([0.5, 0.5])
            value = objective(terminal)
            return OptimizationResult(terminal, value, 2, 2, False, "stopped", "custom")

    result = optimize_box(
        objective, np.zeros(2), np.ones(2), optimizer=CustomOptimizer()
    )
    np.testing.assert_array_equal(result.x, [0.5, 0.5])
    assert result.fun == 0.5 and not result.success
    assert (result.nfev, result.certification_nfev) == (2, 1)
    assert evaluations == pytest.approx([0.02, 0.5, 0.5])
