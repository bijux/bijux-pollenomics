"""Finite-law population summaries, separate from Monte Carlo and sampling SE."""

from __future__ import annotations

from collections.abc import Callable
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from math import fsum, isfinite
from pathlib import Path
from typing import Any

from .contracts import complete_probability_support, mass
from .csv_tables import read_child_rows

EXACT_ZERO_WORK_BUDGET = 100_000


class SourceSupportLoss(ValueError):
    """A nonzero reported value is lost during numeric conversion."""


class NonfiniteChildCover(ValueError):
    """A child reported a nonfinite cover value."""


class MissingChildCover(ValueError):
    """A child reported an absent cover value without a specific numeric cause."""


class ChildStructureError(ValueError):
    """A child table does not represent the requested ordered ring geometry."""


def finite_source_value(text: str, *, percent: bool = False) -> float:
    """Refuse source tokens whose nonzero support is lost during conversion."""
    if len(text) > 256:
        raise ValueError("Source numeric token exceeds support limit")
    try:
        source = Decimal(text)
        value = float(source)
    except (InvalidOperation, OverflowError) as exc:
        raise ValueError("Invalid source numeric support") from exc
    if not source.is_finite() or not isfinite(value):
        raise NonfiniteChildCover("Nonfinite source numeric support")
    if source and value == 0:
        raise SourceSupportLoss("Nonzero source support is not representable")
    result = value / 100 if percent else value
    if value and result == 0:
        raise SourceSupportLoss("Nonzero source support is lost during unit conversion")
    return result


def legacy_v2_child_values(
    directory: Path, request: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[float]]:
    root = directory / "numerical"
    regional = read_child_rows(root / "regional_reveals/reconstruction.csv")
    local = read_child_rows(root / "local_love/cover_mean.csv")
    if len(regional) != 1:
        raise ValueError("Expected one regional output row")
    coordinates: list[dict[str, Any]] = []
    values: list[float] = []
    for taxon in request["taxa"]:
        coordinates.append(
            {
                "role": "regional",
                "taxon": taxon,
                "ring_mean_m": None,
                "unit": "fraction",
                "source_unit": "percent",
                "conversion": "divide_by_100",
            }
        )
        values.append(finite_source_value(regional[0][taxon + ".mean"], percent=True))
    for item in local:
        for taxon in request["taxa"]:
            coordinates.append(
                {
                    "role": "local",
                    "taxon": taxon,
                    "ring_mean_m": float(item["index"]),
                    "unit": "fraction",
                    "source_unit": "fraction",
                    "conversion": "identity",
                }
            )
            values.append(finite_source_value(item[taxon]))
    if not values or not all(isfinite(x) for x in values):
        raise ValueError(
            "Joint summaries require finite realized cover; no missing-to-zero conversion"
        )
    return coordinates, values


def child_values(
    directory: Path, request: dict[str, Any]
) -> tuple[list[dict[str, Any]], list[float]]:
    """Dispatch newly read child tables by their declared ring identity profile."""
    try:
        profile = (
            request.get("configuration", {})
            .get("love", {})
            .get("ring_identity_profile", "legacy-radius-v1")
        )
    except AttributeError as error:
        raise ChildStructureError("Child ring profile is malformed") from error
    if profile == "ordered-ring-id-v1":
        from .ordered_statistics import child_values as ordered_child_values

        return ordered_child_values(directory, request)
    if profile != "legacy-radius-v1":
        raise ChildStructureError("Unknown child ring profile")
    return legacy_v2_child_values(directory, request)


def summaries(
    rows: list[dict[str, Any]],
    bin_ids: list[str],
    *,
    mass_parser: Callable[[object], Fraction] = mass,
) -> dict[str, Any]:
    result = {}
    for bin_id in sorted(bin_ids):
        selected = [row for row in rows if row["bin_id"] == bin_id]
        success = [row for row in selected if row["status"] == "success"]
        available = sum((mass_parser(row["mass"]) for row in success), Fraction())
        complete = complete_probability_support(
            selected_count=len(selected),
            successful_count=len(success),
            selected_mass=sum(
                (mass_parser(row["mass"]) for row in selected), Fraction()
            ),
            successful_mass=available,
        )
        base: dict[str, Any] = {
            "requested_mass": {"numerator": 1, "denominator": 1},
            "successful_mass": {
                "numerator": available.numerator,
                "denominator": available.denominator,
            },
            "failed_mass": {
                "numerator": (1 - available).numerator,
                "denominator": (1 - available).denominator,
            },
            "complete": complete,
            "coordinates": None,
            "mean": None,
            "population_covariance": None,
            "covariance_unit": "fraction_squared",
            "intervals": None,
            "summary_profile": "supplied-finite-law-population-moments-v2",
            "monte_carlo_standard_error_claimed": False,
            "automatic_renormalization": False,
        }
        if complete:
            coordinates = success[0]["coordinates"]
            if any(row["coordinates"] != coordinates for row in success):
                raise ValueError(
                    "Joint output coordinate inventory differs across atoms"
                )
            weights = [float(mass_parser(row["mass"])) for row in success]
            vectors = [row["values"] for row in success]
            means: list[float | None] = [
                fsum(w * x[i] for w, x in zip(weights, vectors, strict=True))
                for i in range(len(coordinates))
            ]
            if not all(value is not None and isfinite(value) for value in means):
                raise ValueError("Finite-law moment arithmetic overflow")
            varying = [
                any(row[i] != vectors[0][i] for row in vectors[1:])
                for i in range(len(coordinates))
            ]
            exact_weights = [mass_parser(row["mass"]) for row in success]
            exact_columns: dict[int, tuple[Fraction, ...]] = {}
            exact_means: dict[int, Fraction] = {}
            budget = EXACT_ZERO_WORK_BUDGET
            for axis, varies in enumerate(varying):
                if not varies:
                    means[axis] = vectors[0][axis]
                elif means[axis] == 0 and any(row[axis] != 0 for row in vectors):
                    work = len(vectors)
                    if work > budget:
                        means[axis] = None
                        continue
                    budget -= work
                    column = tuple(Fraction.from_float(float(v[axis])) for v in vectors)
                    exact_columns[axis] = column
                    exact = sum(
                        (w * v for w, v in zip(exact_weights, column, strict=True)),
                        Fraction(),
                    )
                    exact_means[axis] = exact
                    rounded = float(exact)
                    means[axis] = None if exact and rounded == 0 else rounded
            # Center small differences before subtracting the rounded output mean.
            # Otherwise adjacent source values can share or lose a half-spacing.
            anchors: list[float] = []
            centers: list[float | None] = []
            for i, mean in enumerate(means):
                anchor = vectors[0][i] if varying[i] else 0.0
                if anchor and not all(isfinite(x[i] - anchor) for x in vectors):
                    anchor = 0.0
                anchors.append(anchor)
                centers.append(
                    fsum(
                        w * (x[i] - anchor)
                        for w, x in zip(weights, vectors, strict=True)
                    )
                    if mean is not None and anchor
                    else mean
                )
            covariance: list[list[float | None]] = []
            for i in range(len(coordinates)):
                line: list[float | None] = []
                for j in range(len(coordinates)):
                    if (left_center := centers[i]) is None or (
                        right_center := centers[j]
                    ) is None:
                        line.append(None)
                    elif not varying[i] or not varying[j]:
                        line.append(0.0)
                    else:
                        value = fsum(
                            w
                            * ((x[i] - anchors[i]) - left_center)
                            * ((x[j] - anchors[j]) - right_center)
                            for w, x in zip(weights, vectors, strict=True)
                        )
                        if not isfinite(value):
                            raise ValueError("Finite-law moment arithmetic overflow")
                        line.append(value)
                covariance.append(line)
            unresolved = any(value is None for line in covariance for value in line)
            for i in range(len(coordinates)):
                for j in range(i, len(coordinates)):
                    if covariance[i][j] != 0 or not varying[i] or not varying[j]:
                        continue
                    needed = {i, j} - exact_columns.keys()
                    work = len(vectors) * (1 + len(needed))
                    if work > budget:
                        covariance[i][j] = covariance[j][i] = None
                        unresolved = True
                        continue
                    budget -= work
                    for axis in needed:
                        column = tuple(
                            Fraction.from_float(float(v[axis])) for v in vectors
                        )
                        exact_columns[axis] = column
                        exact_means[axis] = sum(
                            (w * v for w, v in zip(exact_weights, column, strict=True)),
                            Fraction(),
                        )
                    cross = (
                        sum(
                            (
                                w * x * y
                                for w, x, y in zip(
                                    exact_weights,
                                    exact_columns[i],
                                    exact_columns[j],
                                    strict=True,
                                )
                            ),
                            Fraction(),
                        )
                        - exact_means[i] * exact_means[j]
                    )
                    if cross:
                        rounded = float(cross)
                        if rounded == 0:
                            covariance[i][j] = covariance[j][i] = None
                            unresolved = True
                        else:
                            covariance[i][j] = covariance[j][i] = rounded
            if any(value is None for value in means):
                base["mean_precision"] = "some_entries_numerically_unresolved"
            base.update(
                coordinates=coordinates, mean=means, population_covariance=covariance
            )
            if unresolved:
                base["covariance_precision"] = "some_entries_numerically_unresolved"
        result[bin_id] = base
    return result
