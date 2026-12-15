"""Check both knot selection and represented interpolation arithmetic."""

from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess

from .checked_adjacent_bracket import checked_interpolate as checked_adjacent
from .intcal_bracketing import BracketedValue, _IntCalCurve


def checked_interpolate(
    curve: _IntCalCurve,
    age: Fraction | int,
    adjacent_checker: Path,
    linear_checker: Path,
) -> BracketedValue:
    """Check one observer result using caller-supplied proof executables.

    Source authenticity, rational encoding and checker identity remain the
    caller's responsibility. This does not certify the native sampler.
    """
    result = checked_adjacent(curve, age, adjacent_checker)
    if type(result.weight) not in (int, Fraction):
        raise ValueError("Calibration interpolation weight must be exact")
    names = (
        "lower",
        "upper",
        "point",
        "meanLower",
        "meanUpper",
        "meanOut",
        "sigmaLower",
        "sigmaUpper",
        "sigmaOut",
    )
    values = (
        result.lower.age,
        result.upper.age,
        result.age,
        result.lower.mean,
        result.upper.mean,
        result.mean,
        result.lower.uncertainty,
        result.upper.uncertainty,
        result.uncertainty,
    )
    if any(type(value) not in (int, Fraction) for value in values):
        raise ValueError("Calibration interpolation values must be exact")
    weight = (Fraction(result.age) - Fraction(result.lower.age)) / (
        Fraction(result.upper.age) - Fraction(result.lower.age)
    )
    if result.weight != weight:
        raise ValueError("Calibration interpolation weight differs from its bracket")
    scale = lcm(*(value.denominator for value in values))
    payload = {
        name: int(value * scale) for name, value in zip(names, values, strict=True)
    }
    try:
        process = subprocess.run(
            [str(linear_checker)],
            input=json.dumps(payload).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Linear bracket checker could not run") from error
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Linear bracket checker refused the interpolation")
    return result
