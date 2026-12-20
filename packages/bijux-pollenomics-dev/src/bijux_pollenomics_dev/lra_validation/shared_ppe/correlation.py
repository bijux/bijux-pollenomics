"""Exact certificates for a single shared correlation matrix."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

MAX_PARAMETERS = 8
MAX_STATES = 64
MAX_INPUT_BITS = 64
MAX_WORK_BITS = 8192
Rational = int | Fraction
Matrix = tuple[tuple[Fraction, ...], ...]


@dataclass(frozen=True)
class SensitivityState:
    """One identified state with standardized gradients and empirical weight."""

    identity: str
    gradient: tuple[Rational, ...]
    weight: Rational


@dataclass(frozen=True)
class Objective:
    """A declared shared-matrix objective, including its represented roster."""

    kind: str
    axes: tuple[str, ...]
    states: tuple[str, ...]
    sensitivities: tuple[tuple[Fraction, ...], ...]
    state_weights: tuple[Fraction, ...]
    contrast_weights: tuple[Fraction, ...] | None
    coefficients: Matrix


@dataclass(frozen=True)
class Bounds:
    """Dual outer bounds, primal values and their exact optimality gaps."""

    objective: Objective
    lower_correlation: Matrix
    upper_correlation: Matrix
    lower_dual: tuple[Fraction, ...]
    upper_dual: tuple[Fraction, ...]
    lower: Fraction
    lower_primal: Fraction
    upper_primal: Fraction
    upper: Fraction
    lower_gap: Fraction
    upper_gap: Fraction


@dataclass(frozen=True)
class JointContrasts:
    """One correlation and one bounded, dimensionless standardized PPE vector."""

    names: tuple[str, ...]
    objectives: tuple[Objective, ...]
    correlation: Matrix
    covariance: Matrix
    parameter_bounds: tuple[tuple[Fraction, Fraction], ...]
    parameter_vector: tuple[Fraction, ...]
    values: tuple[Fraction, ...]


def _limit(value: Fraction, bits: int = MAX_WORK_BITS) -> Fraction:
    if value.numerator.bit_length() > bits or value.denominator.bit_length() > bits:
        raise ValueError("Exact arithmetic exceeds the declared resource limit")
    return value


def _number(value: Rational) -> Fraction:
    if type(value) not in (int, Fraction):
        raise ValueError("Inputs must be explicit integers or rational fractions")
    return _limit(Fraction(value), MAX_INPUT_BITS)


def _axes(axes: tuple[str, ...]) -> None:
    if (
        type(axes) is not tuple
        or not 1 <= len(axes) <= MAX_PARAMETERS
        or any(type(x) is not str or not x.strip() for x in axes)
        or len(set(axes)) != len(axes)
    ):
        raise ValueError("Require a bounded, unique and ordered parameter axis")


def _states(
    axes: tuple[str, ...], states: tuple[SensitivityState, ...]
) -> tuple[Matrix, tuple[Fraction, ...]]:
    _axes(axes)
    if type(states) is not tuple or not 1 <= len(states) <= MAX_STATES:
        raise ValueError("Require a bounded, nonempty state roster")
    if any(
        not isinstance(state, SensitivityState)
        or type(state.identity) is not str
        or not state.identity.strip()
        or type(state.gradient) is not tuple
        or len(state.gradient) != len(axes)
        for state in states
    ) or len({state.identity for state in states}) != len(states):
        raise ValueError("State identities or sensitivity axes differ")
    gradients = tuple(tuple(_number(x) for x in state.gradient) for state in states)
    weights = tuple(_number(state.weight) for state in states)
    if any(x < 0 for x in weights) or sum(weights, Fraction()) != 1:
        raise ValueError("State weights must be nonnegative and sum exactly to one")
    return gradients, weights


def weighted_variance_objective(
    axes: tuple[str, ...], states: tuple[SensitivityState, ...]
) -> Objective:
    """Represent the weighted sum of per-state variances under one correlation."""
    gradients, weights = _states(axes, states)
    matrix = tuple(
        tuple(
            _limit(
                sum(
                    (w * g[i] * g[j] for w, g in zip(weights, gradients, strict=True)),
                    Fraction(),
                )
            )
            for j in range(len(axes))
        )
        for i in range(len(axes))
    )
    return Objective(
        "weighted-state-variances",
        axes,
        tuple(s.identity for s in states),
        gradients,
        weights,
        None,
        matrix,
    )


def contrast_variance_objective(
    axes: tuple[str, ...],
    states: tuple[SensitivityState, ...],
    contrast: tuple[tuple[str, Rational], ...],
) -> Objective:
    """Represent the variance of one signed combination sharing one vector."""
    gradients, _weights = _states(axes, states)
    if type(contrast) is not tuple or len(contrast) != len(states):
        raise ValueError("Contrast must name every represented state once")
    if any(type(pair) is not tuple or len(pair) != 2 for pair in contrast):
        raise ValueError("Contrast identities and coefficients must be paired")
    names = tuple(pair[0] for pair in contrast)
    if names != tuple(state.identity for state in states):
        raise ValueError("Contrast state order differs from the declared roster")
    weights = tuple(_number(pair[1]) for pair in contrast)
    combined = tuple(
        _limit(
            sum((w * g[i] for w, g in zip(weights, gradients, strict=True)), Fraction())
        )
        for i in range(len(axes))
    )
    matrix = tuple(tuple(_limit(a * b) for b in combined) for a in combined)
    return Objective(
        "shared-vector-contrast", axes, names, gradients, _weights, weights, matrix
    )


def _matrix(
    values: tuple[tuple[Rational, ...], ...], n: int, *, computed: bool = False
) -> Matrix:
    if (
        type(values) is not tuple
        or len(values) != n
        or any(type(row) is not tuple or len(row) != n for row in values)
    ):
        raise ValueError("Matrix dimensions differ from the declared axis")
    if computed:
        if any(type(x) not in (int, Fraction) for row in values for x in row):
            raise ValueError("Matrix entries must be explicit rational values")
        result = tuple(tuple(_limit(Fraction(x)) for x in row) for row in values)
    else:
        result = tuple(tuple(_number(x) for x in row) for row in values)
    if any(result[i][j] != result[j][i] for i in range(n) for j in range(i)):
        raise ValueError("Matrix must be exactly symmetric")
    return result


def _positive_semidefinite(matrix: Matrix) -> bool:
    """Apply exact symmetric Schur complements, including singular pivots."""
    work = [list(row) for row in matrix]
    n = len(work)
    for k in range(n):
        pivot = work[k][k]
        if pivot < 0:
            return False
        if pivot == 0:
            if any(work[k][j] != 0 for j in range(k + 1, n)):
                return False
            continue
        for i in range(k + 1, n):
            for j in range(i, n):
                value = _limit(work[i][j] - work[i][k] * work[k][j] / pivot)
                work[i][j] = work[j][i] = value
    return True


def _trace_product(left: Matrix, right: Matrix) -> Fraction:
    n = len(left)
    return _limit(
        sum((left[i][j] * right[i][j] for i in range(n) for j in range(n)), Fraction())
    )


def _objective_matrix(objective: Objective) -> Matrix:
    """Rebuild the named represented objective before checking it."""
    if not isinstance(objective, Objective):
        raise ValueError("An explicit represented objective is required")
    _axes(objective.axes)
    n = len(objective.axes)
    matrix = _matrix(objective.coefficients, n, computed=True)
    if not (
        type(objective.states) is tuple
        and type(objective.sensitivities) is tuple
        and type(objective.state_weights) is tuple
        and len(objective.states)
        == len(objective.sensitivities)
        == len(objective.state_weights)
    ):
        raise ValueError("Objective roster and sensitivities differ")
    states = tuple(
        SensitivityState(identity, gradient, weight)
        for identity, gradient, weight in zip(
            objective.states,
            objective.sensitivities,
            objective.state_weights,
            strict=True,
        )
    )
    if (
        objective.kind == "weighted-state-variances"
        and objective.contrast_weights is None
    ):
        rebuilt = weighted_variance_objective(objective.axes, states)
    elif (
        objective.kind == "shared-vector-contrast"
        and type(objective.contrast_weights) is tuple
        and len(objective.contrast_weights) == len(states)
    ):
        rebuilt = contrast_variance_objective(
            objective.axes,
            states,
            tuple(zip(objective.states, objective.contrast_weights, strict=True)),
        )
    else:
        raise ValueError("Objective kind and contrast roster differ")
    if rebuilt != objective:
        raise ValueError("Objective coefficients differ from declared sensitivities")
    return matrix


def _correlation(values: tuple[tuple[Rational, ...], ...], n: int) -> Matrix:
    correlation = _matrix(values, n)
    if any(correlation[i][i] != 1 for i in range(n)) or not _positive_semidefinite(
        correlation
    ):
        raise ValueError("Correlation witness must be PSD with unit diagonal")
    return correlation


def verify_bounds(
    objective: Objective,
    lower_correlation: tuple[tuple[Rational, ...], ...],
    upper_correlation: tuple[tuple[Rational, ...], ...],
    lower_dual: tuple[Rational, ...],
    upper_dual: tuple[Rational, ...],
) -> Bounds:
    """Check feasible primal matrices and semidefinite diagonal dual bounds."""
    matrix = _objective_matrix(objective)
    n = len(objective.axes)
    lower = _correlation(lower_correlation, n)
    upper = _correlation(upper_correlation, n)
    if (
        type(lower_dual) is not tuple
        or type(upper_dual) is not tuple
        or len(lower_dual) != n
        or len(upper_dual) != n
    ):
        raise ValueError("Dual axes differ")
    if any(type(x) not in (int, Fraction) for x in (*lower_dual, *upper_dual)):
        raise ValueError("Dual entries must be explicit rational values")
    lo = tuple(_limit(Fraction(x)) for x in lower_dual)
    hi = tuple(_limit(Fraction(x)) for x in upper_dual)
    lower_slack = tuple(
        tuple(_limit(matrix[i][j] - (lo[i] if i == j else 0)) for j in range(n))
        for i in range(n)
    )
    upper_slack = tuple(
        tuple(_limit((hi[i] if i == j else 0) - matrix[i][j]) for j in range(n))
        for i in range(n)
    )
    if not _positive_semidefinite(lower_slack) or not _positive_semidefinite(
        upper_slack
    ):
        raise ValueError("Dual slack must be positive semidefinite")
    lower_bound = _limit(sum(lo, Fraction()))
    upper_bound = _limit(sum(hi, Fraction()))
    lower_value, upper_value = (
        _trace_product(matrix, lower),
        _trace_product(matrix, upper),
    )
    if not lower_bound <= lower_value <= upper_value <= upper_bound:
        raise ValueError("Primal and dual bounds are inconsistent")
    return Bounds(
        objective,
        lower,
        upper,
        lo,
        hi,
        lower_bound,
        lower_value,
        upper_value,
        upper_bound,
        _limit(lower_value - lower_bound),
        _limit(upper_bound - upper_value),
    )


def evaluate_joint_contrasts(
    named: tuple[tuple[str, Objective], ...],
    correlation: tuple[tuple[Rational, ...], ...],
    parameter_bounds: tuple[tuple[Rational, Rational], ...],
    parameter_vector: tuple[Rational, ...],
) -> JointContrasts:
    """Use one correlation and standardized dimensionless PPE perturbation vector."""
    if type(named) is not tuple or not 1 <= len(named) <= MAX_STATES:
        raise ValueError("Require a bounded nonempty named contrast roster")
    if any(type(item) is not tuple or len(item) != 2 for item in named):
        raise ValueError("Require named contrast pairs")
    if any(type(name) is not str or not name.strip() for name, _ in named):
        raise ValueError("Require named contrasts")
    names = tuple(name for name, _ in named)
    if len(set(names)) != len(names):
        raise ValueError("Contrast identities must be unique")
    objectives = tuple(item[1] for item in named)
    for item in objectives:
        _objective_matrix(item)
        if item.kind != "shared-vector-contrast":
            raise ValueError("Joint evaluation requires signed contrast objectives")
    first = objectives[0]
    if any(
        (item.axes, item.states, item.sensitivities, item.state_weights)
        != (first.axes, first.states, first.sensitivities, first.state_weights)
        for item in objectives[1:]
    ):
        raise ValueError("Joint contrasts must share the same represented roster")
    n = len(first.axes)
    matrix = _correlation(correlation, n)
    if (
        type(parameter_bounds) is not tuple
        or len(parameter_bounds) != n
        or type(parameter_vector) is not tuple
        or len(parameter_vector) != n
        or any(type(item) is not tuple or len(item) != 2 for item in parameter_bounds)
    ):
        raise ValueError("Parameter bounds and vector must match the ordered axis")
    bounds = tuple((_number(lo), _number(hi)) for lo, hi in parameter_bounds)
    vector = tuple(_number(value) for value in parameter_vector)
    if any(
        lo > hi or not lo <= value <= hi
        for (lo, hi), value in zip(bounds, vector, strict=True)
    ):
        raise ValueError("Parameter vector is outside the declared bounds")
    gradients = []
    for item in objectives:
        weights = item.contrast_weights
        assert weights is not None
        gradients.append(
            tuple(
                _limit(
                    sum(
                        (
                            w * row[i]
                            for w, row in zip(weights, item.sensitivities, strict=True)
                        ),
                        Fraction(),
                    )
                )
                for i in range(n)
            )
        )
    values = tuple(
        _limit(sum((a * b for a, b in zip(g, vector, strict=True)), Fraction()))
        for g in gradients
    )
    covariance = tuple(
        tuple(
            _limit(
                sum(
                    (g[i] * matrix[i][j] * h[j] for i in range(n) for j in range(n)),
                    Fraction(),
                )
            )
            for h in gradients
        )
        for g in gradients
    )
    return JointContrasts(names, objectives, matrix, covariance, bounds, vector, values)
