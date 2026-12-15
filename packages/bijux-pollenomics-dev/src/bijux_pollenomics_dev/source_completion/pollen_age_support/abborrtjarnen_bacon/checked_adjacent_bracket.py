"""Check represented calibration-knot selection before returning interpolation."""

from fractions import Fraction
import json
from math import lcm
from pathlib import Path
import subprocess

from .intcal_bracketing import BracketedValue, _IntCalCurve


def checked_interpolate(
    curve: _IntCalCurve, age: Fraction | int, checker: Path
) -> BracketedValue:
    """Check neighboring knot identity and endpoint convention with a trusted checker.

    The curve and executable remain caller-supplied; this does not establish
    their provenance, interpolation arithmetic or an empirical chronology.
    """
    result = curve.interpolate(age)
    if result.age != Fraction(age):
        raise ValueError("Adjacent bracket result differs from the requested age")
    if (
        type(result.index) is not int
        or result.index < 0
        or result.index + 1 >= len(curve.rows)
        or result.lower != curve.rows[result.index]
        or result.upper != curve.rows[result.index + 1]
    ):
        raise ValueError("Adjacent bracket rows differ from the source curve")
    axis = tuple(row.age for row in curve.rows)
    scale = lcm(
        *(
            value.denominator
            for value in (*axis, result.age, result.lower.age, result.upper.age)
        )
    )
    request = [
        {
            "axis": [int(value * scale) for value in axis],
            "index": result.index,
            "lower": int(result.lower.age * scale),
            "upper": int(result.upper.age * scale),
            "point": int(result.age * scale),
        }
    ]
    try:
        process = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Adjacent bracket checker could not run") from error
    if (process.returncode, process.stdout) != (0, b"accepted\n"):
        raise ValueError("Adjacent bracket checker refused the source selection")
    return result
