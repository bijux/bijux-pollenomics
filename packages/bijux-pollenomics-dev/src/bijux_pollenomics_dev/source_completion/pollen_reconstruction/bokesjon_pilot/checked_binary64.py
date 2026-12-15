"""Compare captured binary64 fields with supplied exact rational values."""

from collections.abc import Sequence
from fractions import Fraction
import json
import math
from pathlib import Path
import struct
import subprocess


def check_float_encodings(values: Sequence[float], checker: Path) -> None:
    """Check finite Python float witnesses with a caller-trusted executable.

    Bit extraction, Python float semantics and checker identity remain premises;
    accepted witnesses do not prove general language or NumPy refinement.
    """
    requests = []
    for value in values:
        if type(value) is not float or not math.isfinite(value):
            raise ValueError("Binary64 witness must be a finite Python float")
        rational = Fraction.from_float(value)
        bits = struct.unpack(">Q", struct.pack(">d", value))[0]
        requests.append(
            {
                "bits": bits,
                "numerator": rational.numerator,
                "denominator": rational.denominator,
            }
        )
    if not requests:
        raise ValueError("Binary64 witness list must not be empty")
    try:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(requests).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Binary64 checker could not run") from error
    if (result.returncode, result.stdout) != (0, b"accepted\n"):
        raise ValueError("Binary64 checker refused an encoded rational")
