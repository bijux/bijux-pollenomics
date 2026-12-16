"""Check a local inverse slope on an explicitly selected calibration branch."""

from dataclasses import dataclass
from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess

from .checked_calibration import checked_interpolate
from .intcal_bracketing import BracketedValue, _IntCalCurve


@dataclass(frozen=True)
class InverseMeanSensitivity:
    """One represented branch, source identity and exact inverse mean slope."""

    curve_sha256: str
    bracket: BracketedValue
    age_per_mean_unit: Fraction


def checked_inverse_mean_sensitivity(
    curve: _IntCalCurve,
    age: Fraction | int,
    adjacent_checker: Path,
    linear_checker: Path,
    inverse_checker: Path,
) -> InverseMeanSensitivity:
    """Check a local interior branch, not a globally unique inverse or posterior.

    The source curve, exact rational encoding and checker identities are caller
    premises. No measurement error law is inverted by this deterministic slope.
    """
    bracket = checked_interpolate(curve, age, adjacent_checker, linear_checker)
    left, right = bracket.lower, bracket.upper
    if not left.age < bracket.age < right.age:
        raise ValueError("Inverse sensitivity requires an interior branch point")
    if left.mean == right.mean:
        raise ValueError("Inverse sensitivity requires a nonzero mean slope")
    sensitivity = (right.age - left.age) / (right.mean - left.mean)
    fields = {
        "lower": left.age,
        "upper": right.age,
        "point": bracket.age,
        "meanLower": left.mean,
        "meanUpper": right.mean,
        "meanOut": bracket.mean,
        "sigmaLower": left.uncertainty,
        "sigmaUpper": right.uncertainty,
        "sigmaOut": bracket.uncertainty,
    }
    scale = lcm(*(value.denominator for value in fields.values()))
    request = {key: int(value * scale) for key, value in fields.items()}
    request["numerator"] = sensitivity.numerator
    request["denominator"] = sensitivity.denominator
    try:
        process = subprocess.run(
            [str(inverse_checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Inverse branch checker could not run") from error
    if (process.returncode, process.stdout) != (0, b"inverse-branch-accepted\n"):
        raise ValueError("Inverse branch checker refused the sensitivity")
    return InverseMeanSensitivity(curve.sha256, bracket, sensitivity)
