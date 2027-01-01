"""Exact residual-loss comparisons over a finite shared covariance family."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction


def _valid_axes(axes: tuple[str, str]) -> bool:
    return (
        len(axes) == 2
        and all(isinstance(axis, str) and axis.strip() for axis in axes)
        and len(set(axes)) == 2
    )


@dataclass(frozen=True)
class ResidualModel:
    """A model identity and residuals on one explicitly shared two-axis domain."""

    source_id: str
    residual: tuple[Fraction, Fraction]
    axes: tuple[str, str]

    def __post_init__(self) -> None:
        if (
            not self.source_id.strip()
            or len(self.residual) != 2
            or any(type(value) is not Fraction for value in self.residual)
        ):
            raise ValueError("model identity and two exact residuals are required")


@dataclass(frozen=True)
class DiagonalCovariance:
    """A positive definite diagonal covariance on the same declared axes."""

    state_id: str
    variance: tuple[Fraction, Fraction]
    axes: tuple[str, str]

    def __post_init__(self) -> None:
        if (
            not self.state_id.strip()
            or len(self.variance) != 2
            or any(type(value) is not Fraction or value <= 0 for value in self.variance)
        ):
            raise ValueError("covariance requires two positive exact variances")


@dataclass(frozen=True)
class LossDifference:
    """Left minus right GLS residual loss for one common covariance state."""

    covariance_id: str
    left_loss: Fraction
    right_loss: Fraction

    @property
    def difference(self) -> Fraction:
        return self.left_loss - self.right_loss


def compare_residual_losses(
    left: ResidualModel,
    right: ResidualModel,
    family: tuple[DiagonalCovariance, ...],
) -> tuple[LossDifference, ...]:
    """Evaluate every shared covariance state; lower residual loss is better.

    This is the generalized squared residual, not a full Gaussian likelihood.
    A common log-determinant would cancel in the per-state model difference.
    """
    if left.source_id == right.source_id:
        raise ValueError("model identities must be distinct")
    if not family or len({state.state_id for state in family}) != len(family):
        raise ValueError("covariance family must be nonempty with unique identities")
    if left.axes != right.axes or any(state.axes != left.axes for state in family):
        raise ValueError("model and covariance axes must match exactly")
    return tuple(
        LossDifference(state.state_id, _loss(left, state), _loss(right, state))
        for state in family
    )


def _loss(model: ResidualModel, state: DiagonalCovariance) -> Fraction:
    return sum(
        (
            value**2 / variance
            for value, variance in zip(model.residual, state.variance, strict=True)
        ),
        Fraction(0),
    )


def loss_difference_extrema(
    rows: tuple[LossDifference, ...],
) -> tuple[LossDifference, LossDifference]:
    """Return attaining shared-state witnesses for the finite difference range."""
    if not rows or len({row.covariance_id for row in rows}) != len(rows):
        raise ValueError("loss rows must have nonempty unique covariance identities")
    return min(rows, key=lambda row: row.difference), max(
        rows, key=lambda row: row.difference
    )
