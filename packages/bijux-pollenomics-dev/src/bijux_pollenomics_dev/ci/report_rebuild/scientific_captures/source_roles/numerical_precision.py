"""Bind reviewed numerical precision changes to their dated source evidence."""

from __future__ import annotations

import hashlib
from pathlib import Path

from ...contracts import JsonObject, ReportRebuildError
from ...ownership import _regular_confined_file
from ...retained_source import SourceCapsule

METRICS_SOURCE = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py"
_HISTORICAL_SHA256 = "8c90297434e12dc5d5c14a2bed1857c9f19fbdbbdccd54d1454f3bb112ea5219"
_HISTORICAL_BYTES = 9355
_PRE_DEVIANCE_SHA256 = (
    "f2c3fd6df3c63a12bd43d76b8e903f5c88b1654c3abad45e5ae8ed7e567e8aa2"
)
_QUALIFIED_CAPTURES = {
    "data/method-certification/author-optimizer-diagnostic-source-capture": (
        "f865795aac7585e56c4cf44faac84496d339e1c176fc6ee111cba3cbc9b4ce93",
        "executions/optimizer-diagnostics/first-party-inputs/",
    ),
    "data/surface-reference/swedish-direct-pollen-source-capture": (
        "fed646a3620b7266f8ab87dd44cdbfac72461179d74df29410460deb81672449",
        "original-source/source/",
    ),
}

_OLD_RETURN = b"""    return sqrt(
        0.5
        * sum(
            (sqrt(prediction[taxon]) - sqrt(observation[taxon])) ** 2
            for taxon in prediction
        )
    )"""
_NEW_RETURN = b"""    # Rationalize the root difference before taking its scaled Euclidean norm.
    # Separate square roots can coincide for distinct adjacent fractions, and
    # squaring a representable root difference can underflow before the norm.
    return hypot(
        *(
            (prediction[taxon] - observation[taxon])
            / (sqrt(prediction[taxon]) + sqrt(observation[taxon]))
            if prediction[taxon] or observation[taxon]
            else 0.0
            for taxon in prediction
        )
    ) / sqrt(2.0)"""


_HISTORICAL_PROFILE_SPANS: tuple[tuple[bytes, bytes], ...] = (
    (b"from typing import Literal\n", b""),
    (
        b'HellingerArithmeticProfile = Literal["stable", "source-compatible-22c6e480"]\n\n\n',
        b"",
    ),
    (
        b'def hellinger_distance(\n    predicted: Mapping[str, float],\n    observed: Mapping[str, float],\n    *,\n    arithmetic_profile: HellingerArithmeticProfile = "stable",\n) -> float:\n    """Distance on a shared taxon axis with explicit arithmetic provenance.\n\n    The stable default preserves small representable distances. The source-compatible\n    profile retains the arithmetic order of the named historical source, including\n    its cancellation and underflow limitations; it supplies no tolerance allowance.\n    """\n    if arithmetic_profile not in ("stable", "source-compatible-22c6e480"):\n        raise ValueError("Unknown Hellinger arithmetic profile")\n',
        b'def hellinger_distance(\n    predicted: Mapping[str, float], observed: Mapping[str, float]\n) -> float:\n    """Distance between two closed compositions on the same named taxon axis."""\n',
    ),
    (
        b'    if arithmetic_profile == "source-compatible-22c6e480":\n        # The source used Python 3.11\'s left-to-right float sum. Accumulate\n        # explicitly because newer Python versions compensate builtin sum.\n        total = 0.0\n        for taxon in prediction:\n            total += (sqrt(prediction[taxon]) - sqrt(observation[taxon])) ** 2\n        return sqrt(0.5 * total)\n',
        b"",
    ),
)


_DEVIANCE_PROFILE_SPANS: tuple[tuple[bytes, bytes], ...] = (
    (
        b'''PollenDevianceProfile = Literal["bounded-decimal", "source-compatible-f2c3fd6d"]


def score_pollen(
    predicted: Mapping[str, float],
    observed_counts: Mapping[str, int | None],
    *,
    deviance_profile: PollenDevianceProfile = "bounded-decimal",
) -> CompositionScore:
    """Score raw counts against frozen predicted composition, conditioning on total.

    Multinomial deviance is 2*sum(count*ln(count/(total*probability))). Zero observed
    counts contribute zero, without pseudocounts. A positive count predicted with
    zero probability has infinite deviance, represented by an explicit failure
    flag and null numeric field so persisted JSON remains standards-compliant.
    The default encloses the likelihood ratio before rounding. The historical
    profile preserves the log-difference arithmetic of the recorded source.
    """
    if deviance_profile not in ("bounded-decimal", "source-compatible-f2c3fd6d"):
        raise ValueError("Unknown pollen deviance arithmetic profile")
''',
        b'''def score_pollen(
    predicted: Mapping[str, float], observed_counts: Mapping[str, int | None]
) -> CompositionScore:
    """Score raw counts against frozen predicted composition, conditioning on total.

    Multinomial deviance is 2*sum(count*ln(count/(total*probability))). Zero observed
    counts contribute zero, without pseudocounts. A positive count predicted with
    zero probability has infinite deviance, represented by an explicit failure
    flag and null numeric field so persisted JSON remains standards-compliant.
    """
''',
    ),
    (
        b"""    deviance: float | None = None
    if not impossible:
        if deviance_profile == "source-compatible-f2c3fd6d":
            deviance = max(
                0.0,
                2
                * sum(
                    count * (log(count / total) - log(prediction[key]))
                    for key, count in counts.items()
                    if count > 0
                ),
            )
        else:
            from .pollen_deviance import certified_pollen_deviance

            deviance = certified_pollen_deviance(
                [
                    (counts[key], prediction[key])
                    for key in sorted(counts)
                    if counts[key]
                ],
                total,
            )
""",
        b"""    deviance = (
        None
        if impossible
        else max(
            0.0,
            2
            * sum(
                count * (log(count / total) - log(prediction[key]))
                for key, count in counts.items()
                if count > 0
            ),
        )
    )
""",
    ),
)


_COMPOSITION_ADMISSION_SHA256 = (
    "192cc3bff608e9c889483aa97c42d471fc0803a35feee91f9930d67c150a5c8b"
)
_COMPOSITION_ADMISSION_SPANS: tuple[tuple[bytes, bytes], ...] = (
    (
        (
            b"        return {field: getattr(self, field) for field in self.__dataclass_fields__}\n"
            b"\n"
            b"\n"
            b"@dataclass(frozen=True)\n"
            b"class CompositionAdmission:\n"
            b'    """Validated fractions and their signed binary64 mass residual."""\n'
            b"\n"
            b"    fractions: dict[str, float]\n"
            b"    mass_residual: float\n"
            b"\n"
            b"\n"
            b"def admit_composition(\n"
            b"    values: Mapping[str, float], *, historical_arithmetic: bool = False\n"
            b") -> CompositionAdmission:\n"
            b'    """Validate the declared axis without altering supplied fraction values.\n'
            b"\n"
            b"    The existing absolute tolerance is an admission policy, not a numerical\n"
            b"    error bound for every producer. The residual includes subtraction of one in\n"
            b"    the compensated sum; weighted producers still require their own qualification.\n"
            b'    """\n'
            b"    if not values:\n"
            b"        raise ValidationRefusal(\n"
            b'            "empty_composition", "Composition must name at least one taxon"\n'
        ),
        (
            b"        return {field: getattr(self, field) for field in self.__dataclass_fields__}\n"
            b"\n"
            b"\n"
            b"def closed_composition(values: Mapping[str, float]) -> dict[str, float]:\n"
            b'    """Require named fractions with an explicit closed taxon denominator."""\n'
            b"    if not values:\n"
            b"        raise ValidationRefusal(\n"
            b'            "empty_composition", "Composition must name at least one taxon"\n'
        ),
    ),
    (
        (
            b"        raise ValidationRefusal(\n"
            b'            "invalid_composition", "Negative or out-of-range fractions cannot be scored"\n'
            b"        )\n"
            b"    residual = fsum(chain(result.values(), (-1.0,)))\n"
            b"    admitted = (\n"
            b"        isclose(sum(result.values()), 1.0, rel_tol=0, abs_tol=1e-9)\n"
            b"        if historical_arithmetic\n"
            b"        else abs(residual) <= 1e-9\n"
            b"    )\n"
            b"    if not admitted:\n"
            b"        raise ValidationRefusal(\n"
            b'            "unclosed_composition",\n'
            b'            "Fractions must sum to one without implicit renormalization. "\n'
            b'            f"Signed mass residual: {residual:.17g}",\n'
            b"        )\n"
            b"    return CompositionAdmission(result, residual)\n"
            b"\n"
            b"\n"
            b"def closed_composition(\n"
            b"    values: Mapping[str, float], *, historical_arithmetic: bool = False\n"
            b") -> dict[str, float]:\n"
            b'    """Require named fractions with an explicit closed taxon denominator."""\n'
            b"    return admit_composition(\n"
            b"        values, historical_arithmetic=historical_arithmetic\n"
            b"    ).fractions\n"
            b"\n"
            b"\n"
            b"def _checked_unit_distance(\n"
        ),
        (
            b"        raise ValidationRefusal(\n"
            b'            "invalid_composition", "Negative or out-of-range fractions cannot be scored"\n'
            b"        )\n"
            b"    if not isclose(sum(result.values()), 1.0, rel_tol=0, abs_tol=1e-9):\n"
            b"        raise ValidationRefusal(\n"
            b'            "unclosed_composition",\n'
            b'            "Fractions must sum to one without implicit renormalization",\n'
            b"        )\n"
            b"    return result\n"
            b"\n"
            b"\n"
            b"def _checked_unit_distance(\n"
        ),
    ),
    (
        (
            b'    """\n'
            b'    if arithmetic_profile not in ("stable", "source-compatible-22c6e480"):\n'
            b'        raise ValueError("Unknown Hellinger arithmetic profile")\n'
            b'    historical = arithmetic_profile == "source-compatible-22c6e480"\n'
            b"    prediction = closed_composition(predicted, historical_arithmetic=historical)\n"
            b"    observation = closed_composition(observed, historical_arithmetic=historical)\n"
            b"    if set(prediction) != set(observation):\n"
            b"        raise ValidationRefusal(\n"
            b'            "taxon_denominator_mismatch", "Hellinger taxon keys must match"\n'
        ),
        (
            b'    """\n'
            b'    if arithmetic_profile not in ("stable", "source-compatible-22c6e480"):\n'
            b'        raise ValueError("Unknown Hellinger arithmetic profile")\n'
            b"    prediction = closed_composition(predicted)\n"
            b"    observation = closed_composition(observed)\n"
            b"    if set(prediction) != set(observation):\n"
            b"        raise ValidationRefusal(\n"
            b'            "taxon_denominator_mismatch", "Hellinger taxon keys must match"\n'
        ),
    ),
    (
        (
            b"    *,\n"
            b"    historical_arithmetic: bool = False,\n"
            b") -> CompositionScore:\n"
            b"    prediction = closed_composition(\n"
            b"        predicted, historical_arithmetic=historical_arithmetic\n"
            b"    )\n"
            b"    if set(prediction) != set(observed):\n"
            b"        raise ValidationRefusal(\n"
            b'            "taxon_denominator_mismatch",\n'
        ),
        (
            b"    *,\n"
            b"    historical_arithmetic: bool = False,\n"
            b") -> CompositionScore:\n"
            b"    prediction = closed_composition(predicted)\n"
            b"    if set(prediction) != set(observed):\n"
            b"        raise ValidationRefusal(\n"
            b'            "taxon_denominator_mismatch",\n'
        ),
    ),
    (
        (
            b"        for key, value in observed.items()\n"
            b"        if value is not None\n"
            b"    }\n"
            b"    if any(value < 0 or value > 1 for value in present.values()) or (\n"
            b"        sum(present.values()) > 1 + 1e-9\n"
            b"        if historical_arithmetic\n"
            b"        else fsum(chain(present.values(), (-1.0,))) > 1e-9\n"
            b"    ):\n"
            b"        raise ValidationRefusal(\n"
            b'            "invalid_composition",\n'
        ),
        (
            b"        for key, value in observed.items()\n"
            b"        if value is not None\n"
            b"    }\n"
            b"    if (\n"
            b"        any(value < 0 or value > 1 for value in present.values())\n"
            b"        or sum(present.values()) > 1 + 1e-9\n"
            b"    ):\n"
            b"        raise ValidationRefusal(\n"
            b'            "invalid_composition",\n'
        ),
    ),
    (
        (
            b"            None,\n"
            b"            None,\n"
            b"        )\n"
            b"    closed_composition(present, historical_arithmetic=historical_arithmetic)\n"
            b"    errors = [prediction[key] - present[key] for key in sorted(prediction)]\n"
            b"    n = len(errors)\n"
            b"    mean_squared_error = sum(value * value for value in errors) / n\n"
        ),
        (
            b"            None,\n"
            b"            None,\n"
            b"        )\n"
            b"    closed_composition(present)\n"
            b"    errors = [prediction[key] - present[key] for key in sorted(prediction)]\n"
            b"    n = len(errors)\n"
            b"    mean_squared_error = sum(value * value for value in errors) / n\n"
        ),
    ),
    (
        (
            b'    """\n'
            b'    if deviance_profile not in ("bounded-decimal", "source-compatible-f2c3fd6d"):\n'
            b'        raise ValueError("Unknown pollen deviance arithmetic profile")\n'
            b'    historical_arithmetic = deviance_profile == "source-compatible-f2c3fd6d"\n'
            b"    prediction = closed_composition(\n"
            b"        predicted, historical_arithmetic=historical_arithmetic\n"
            b"    )\n"
            b"    if set(prediction) != set(observed_counts):\n"
            b"        raise ValidationRefusal(\n"
            b'            "taxon_denominator_mismatch", "Pollen count keys must match predicted taxa"\n'
        ),
        (
            b'    """\n'
            b'    if deviance_profile not in ("bounded-decimal", "source-compatible-f2c3fd6d"):\n'
            b'        raise ValueError("Unknown pollen deviance arithmetic profile")\n'
            b"    prediction = closed_composition(predicted)\n"
            b'    historical_arithmetic = deviance_profile == "source-compatible-f2c3fd6d"\n'
            b"    if set(prediction) != set(observed_counts):\n"
            b"        raise ValidationRefusal(\n"
            b'            "taxon_denominator_mismatch", "Pollen count keys must match predicted taxa"\n'
        ),
    ),
)


_UNIT_DISTANCE_METRICS_SHA256 = (
    "461498f2a52e6f50046f181b8a4339d2d5c754421245c46df9b0ac181036c60a"
)
_PRE_UNIT_DISTANCE_METRICS_SHA256 = (
    "d78c21139d920a782301765c03fea2de1dc033bd6953c57dbcb05f66c24b0915"
)

_UNIT_DISTANCE_SPANS: tuple[tuple[bytes, bytes], ...] = (
    (
        (
            b"from collections.abc import Mapping\n"
            b"from dataclasses import dataclass, replace\n"
            b"from itertools import chain\n"
            b"from math import fsum, hypot, isclose, isqrt, ldexp, log, sqrt\n"
            b"from sys import float_info\n"
            b"from typing import Literal\n"
        ),
        (
            b"from collections.abc import Mapping\n"
            b"from dataclasses import dataclass, replace\n"
            b"from math import hypot, isclose, isqrt, ldexp, log, sqrt\n"
            b"from sys import float_info\n"
            b"from typing import Literal\n"
        ),
    ),
    (
        (
            b"\n"
            b"\n"
            b"def _checked_unit_distance(\n"
            b"    value: float,\n"
            b"    method: str,\n"
            b"    prediction: Mapping[str, float],\n"
            b"    observation: Mapping[str, float],\n"
            b") -> float:\n"
            b"    if not 0.0 <= value <= 1.0:\n"
            b"        prediction_residual = fsum(chain(prediction.values(), (-1.0,)))\n"
            b"        observation_residual = fsum(chain(observation.values(), (-1.0,)))\n"
            b"        raise ValidationRefusal(\n"
            b'            "distance_outside_unit_interval",\n'
            b'            f"{method} is outside [0, 1]: {value:.17g}. Signed mass residuals: "\n'
            b'            f"predicted {prediction_residual:.17g}, observed {observation_residual:.17g}",\n'
            b"        )\n"
            b"    return value\n"
            b"\n"
            b"\n"
            b'HellingerArithmeticProfile = Literal["stable", "source-compatible-22c6e480"]\n'
            b"\n"
        ),
        (
            b"\n"
            b"\n"
            b'HellingerArithmeticProfile = Literal["stable", "source-compatible-22c6e480"]\n'
            b"\n"
        ),
    ),
    (
        (
            b'    """Distance on a shared taxon axis with explicit arithmetic provenance.\n'
            b"\n"
            b"    The stable default preserves small representable distances and refuses\n"
            b"    results outside the unit interval. The source-compatible profile retains\n"
            b"    the arithmetic order of the named historical source, including\n"
            b"    its cancellation and underflow limitations; it supplies no tolerance allowance.\n"
            b'    """\n'
        ),
        (
            b'    """Distance on a shared taxon axis with explicit arithmetic provenance.\n'
            b"\n"
            b"    The stable default preserves small representable distances. The source-compatible\n"
            b"    profile retains the arithmetic order of the named historical source, including\n"
            b"    its cancellation and underflow limitations; it supplies no tolerance allowance.\n"
            b'    """\n'
        ),
    ),
    (
        (
            b"    # Separate square roots can coincide for distinct adjacent fractions, and\n"
            b"    # squaring a representable root difference can underflow before the norm.\n"
            b"    distance = hypot(\n"
            b"        *(\n"
            b"            (prediction[taxon] - observation[taxon])\n"
        ),
        (
            b"    # Separate square roots can coincide for distinct adjacent fractions, and\n"
            b"    # squaring a representable root difference can underflow before the norm.\n"
            b"    return hypot(\n"
            b"        *(\n"
            b"            (prediction[taxon] - observation[taxon])\n"
        ),
    ),
    (
        (
            b"        )\n"
            b"    ) / sqrt(2.0)\n"
            b"    if distance > 1.0:\n"
            b"        # Near the upper endpoint, subtract twice the square-root overlap\n"
            b"        # from the combined mass without rounding that mass separately.\n"
            b"        overlap = (\n"
            b"            -2.0 * sqrt(prediction[taxon]) * sqrt(observation[taxon])\n"
            b"            for taxon in prediction\n"
            b"        )\n"
            b"        residual = fsum(\n"
            b"            chain(prediction.values(), observation.values(), (-2.0,), overlap)\n"
            b"        )\n"
            b"        distance = sqrt(1.0 + 0.5 * residual)\n"
            b"    return _checked_unit_distance(\n"
            b'        distance, "Hellinger distance", prediction, observation\n'
            b"    )\n"
            b"\n"
            b"\n"
        ),
        (b"        )\n    ) / sqrt(2.0)\n\n\n"),
    ),
    (
        (
            b"\n"
            b"def _score(\n"
            b"    target: str,\n"
            b"    predicted: Mapping[str, float],\n"
            b"    observed: Mapping[str, float | None],\n"
            b"    *,\n"
            b"    historical_arithmetic: bool = False,\n"
            b") -> CompositionScore:\n"
            b"    prediction = closed_composition(predicted)\n"
        ),
        (
            b"\n"
            b"def _score(\n"
            b"    target: str, predicted: Mapping[str, float], observed: Mapping[str, float | None]\n"
            b") -> CompositionScore:\n"
            b"    prediction = closed_composition(predicted)\n"
        ),
    ),
    (
        (
            b"            # The margin covers rounded seam crossings; integer units stay below 2**53.\n"
            b"            rmse = _round_subnormal_boundary_rmse(errors)\n"
            b"    absolute_error = [abs(value) for value in errors]\n"
            b"    variation = 0.5 * sum(absolute_error)\n"
            b"    if not historical_arithmetic and variation > 1.0:\n"
            b"        # Recheck from the original components so each subtraction contributes\n"
            b"        # both binary64 operands to the compensated upper-bound calculation.\n"
            b"        variation = _checked_unit_distance(\n"
            b"            0.5\n"
            b"            * fsum(\n"
            b"                component\n"
            b"                for key in prediction\n"
            b"                for component in (\n"
            b"                    max(prediction[key], present[key]),\n"
            b"                    -min(prediction[key], present[key]),\n"
            b"                )\n"
            b"            ),\n"
            b'            "Total variation",\n'
            b"            prediction,\n"
            b"            present,\n"
            b"        )\n"
            b"    return CompositionScore(\n"
            b"        target,\n"
        ),
        (
            b"            # The margin covers rounded seam crossings; integer units stay below 2**53.\n"
            b"            rmse = _round_subnormal_boundary_rmse(errors)\n"
            b"    return CompositionScore(\n"
            b"        target,\n"
        ),
    ),
    (
        (
            b"        n,\n"
            b"        (),\n"
            b"        sum(absolute_error) / n,\n"
            b"        rmse,\n"
            b"        sum(errors) / n,\n"
            b"        variation,\n"
            b"        signed_error_by_taxon=tuple(\n"
            b"            (key, prediction[key] - present[key]) for key in sorted(prediction)\n"
        ),
        (
            b"        n,\n"
            b"        (),\n"
            b"        sum(abs(value) for value in errors) / n,\n"
            b"        rmse,\n"
            b"        sum(errors) / n,\n"
            b"        0.5 * sum(abs(value) for value in errors),\n"
            b"        signed_error_by_taxon=tuple(\n"
            b"            (key, prediction[key] - present[key]) for key in sorted(prediction)\n"
        ),
    ),
    (
        (
            b'        raise ValueError("Unknown pollen deviance arithmetic profile")\n'
            b"    prediction = closed_composition(predicted)\n"
            b'    historical_arithmetic = deviance_profile == "source-compatible-f2c3fd6d"\n'
            b"    if set(prediction) != set(observed_counts):\n"
            b"        raise ValidationRefusal(\n"
        ),
        (
            b'        raise ValueError("Unknown pollen deviance arithmetic profile")\n'
            b"    prediction = closed_composition(predicted)\n"
            b"    if set(prediction) != set(observed_counts):\n"
            b"        raise ValidationRefusal(\n"
        ),
    ),
    (
        (
            b"        prediction,\n"
            b"        {key: count / total for key, count in counts.items()},\n"
            b"        historical_arithmetic=historical_arithmetic,\n"
            b"    )\n"
            b"    impossible = any(\n"
        ),
        (
            b"        prediction,\n"
            b"        {key: count / total for key, count in counts.items()},\n"
            b"    )\n"
            b"    impossible = any(\n"
        ),
    ),
)


def _unit_distance_basis(current: bytes) -> bytes | None:
    """Reconstruct the reviewed predecessor without altering any archived source."""
    if b"def _checked_unit_distance(" not in current:
        return current
    if hashlib.sha256(current).hexdigest() != _UNIT_DISTANCE_METRICS_SHA256:
        return None
    basis = current
    for inserted, original in _UNIT_DISTANCE_SPANS:
        if basis.count(inserted) != 1:
            return None
        basis = basis.replace(inserted, original, 1)
    if hashlib.sha256(basis).hexdigest() != _PRE_UNIT_DISTANCE_METRICS_SHA256:
        return None
    return basis


def pollen_deviance_profile_basis(current: bytes) -> bytes | None:
    """Reverse the pinned admission, distance and deviance changes in order."""
    if b"class CompositionAdmission:" in current:
        if hashlib.sha256(current).hexdigest() != _COMPOSITION_ADMISSION_SHA256:
            return None
        for inserted, original in _COMPOSITION_ADMISSION_SPANS:
            if current.count(inserted) != 1:
                return None
            current = current.replace(inserted, original, 1)
        if hashlib.sha256(current).hexdigest() != _UNIT_DISTANCE_METRICS_SHA256:
            return None
    current_basis = _unit_distance_basis(current)
    if current_basis is None:
        return None
    current = current_basis
    if b"PollenDevianceProfile" not in current:
        return current
    if len(current) > 16 * 1024:
        return None
    basis = current
    for inserted, original in _DEVIANCE_PROFILE_SPANS:
        if basis.count(inserted) != 1:
            return None
        basis = basis.replace(inserted, original, 1)
    if hashlib.sha256(basis).hexdigest() != _PRE_DEVIANCE_SHA256:
        return None
    return basis


def stable_hellinger_profile_basis(current: bytes) -> bytes | None:
    """Remove only the declared opt-in profile while retaining every stable byte."""
    if not current or len(current) > 16 * 1024:
        return None
    if b"HellingerArithmeticProfile = Literal[" not in current:
        return current
    basis = current
    for inserted, original in _HISTORICAL_PROFILE_SPANS:
        if basis.count(inserted) != 1:
            return None
        basis = basis.replace(inserted, original, 1)
    return basis


def hellinger_precision_extension_matches(historical: bytes, current: bytes) -> bool:
    """Reconstruct every old byte by reversing only the reviewed Hellinger span."""
    prior = pollen_deviance_profile_basis(current)
    basis = None if prior is None else stable_hellinger_profile_basis(prior)
    return (
        basis is not None
        and len(historical) == _HISTORICAL_BYTES
        and hashlib.sha256(historical).hexdigest() == _HISTORICAL_SHA256
        and len(current) <= 16 * 1024
        and historical.count(_OLD_RETURN) == 1
        and basis.count(_NEW_RETURN) == 1
        and basis.replace(_NEW_RETURN, _OLD_RETURN, 1) == historical
    )


def validated_hellinger_precision_source(
    repository: Path,
    historical: JsonObject,
    logical: str,
    source_buffer: SourceCapsule,
) -> JsonObject:
    """Preserve dated outputs while admitting one explicitly bound precision change."""
    binding = _QUALIFIED_CAPTURES.get(source_buffer.prefix)
    expected = {"sha256": _HISTORICAL_SHA256, "bytes": _HISTORICAL_BYTES}
    if (
        binding is None
        or repository != repository.resolve()
        or source_buffer.repository != repository
        or source_buffer.descriptor.capture.get("sha256") != binding[0]
        or set(historical) != {"path", "sha256", "bytes"}
        or type(historical.get("bytes")) is not int
        or historical != {"path": METRICS_SOURCE, **expected}
        or logical != binding[1] + METRICS_SOURCE
        or logical not in source_buffer.detached
        or source_buffer.descriptor.members.get(logical) != expected
        or [
            path
            for group in source_buffer.descriptor.groups
            for member, path in group["resolved_paths"]
            if member == logical
        ]
        != [METRICS_SOURCE]
    ):
        raise ReportRebuildError("Hellinger precision source binding differs")
    source_buffer.fresh()
    captured = source_buffer.read_source(logical)
    current_file = _regular_confined_file(repository, METRICS_SOURCE, "current metrics")
    before = current_file.stat()
    if before.st_nlink != 1 or not 0 < before.st_size <= 16 * 1024:
        raise ReportRebuildError("Current metrics must be bounded and single-link")
    current = current_file.read_bytes()
    if not hellinger_precision_extension_matches(captured, current):
        raise ReportRebuildError("Metrics differ beyond the finite precision laws")
    source_buffer.fresh()
    again = _regular_confined_file(repository, METRICS_SOURCE, "current metrics")
    after = again.stat()
    fields = (
        "st_dev",
        "st_ino",
        "st_mode",
        "st_nlink",
        "st_size",
        "st_mtime_ns",
        "st_ctime_ns",
    )
    if (
        any(getattr(before, field) != getattr(after, field) for field in fields)
        or again.read_bytes() != current
    ):
        raise ReportRebuildError("Current metrics changed during correspondence")
    return {
        "path": METRICS_SOURCE,
        "classification": "finite_hellinger_precision_extension",
        "original_member": logical,
        "original_sha256": _HISTORICAL_SHA256,
        "original_bytes": _HISTORICAL_BYTES,
        "whole_old_module_reconstructed": True,
        "current_regular_single_link_and_stable": True,
        "historical_numeric_outputs_regenerated": False,
        "default_arithmetic_profile": "stable",
        "explicit_historical_profile_available": b"HellingerArithmeticProfile = Literal["
        in current,
        "historical_profile_requires_explicit_selection": True,
        **(
            {"historical_pollen_deviance_profile": "source-compatible-f2c3fd6d"}
            if b"PollenDevianceProfile" in current
            else {}
        ),
        **(
            {"current_unit_distance_admission": "compensated_unit_interval_check"}
            if b"def _checked_unit_distance(" in current
            else {}
        ),
        **(
            {
                "current_composition_admission": "compensated_mass_residual_with_explicit_historical_profile"
            }
            if b"class CompositionAdmission:" in current
            else {}
        ),
        "historical_native_software_equal_current_claimed": False,
        "saved_output_equality_from_source_law_claimed": False,
        "scope": "The default uses the reviewed rationalized Hellinger root difference and scaled hypot norm. A separately named opt-in historical arithmetic branch, exact profile declaration and stable default header can be removed only by the finite complete-source inverse. Reversing that addition and the existing precision span reconstructs every authenticated old source byte. The explicit historical profile is not silently selected or equated with stable-default results. Historical outputs and native epochs remain literal; current analytical and retained-pair metric checks are separate software qualification, not a new model execution.",
    }
