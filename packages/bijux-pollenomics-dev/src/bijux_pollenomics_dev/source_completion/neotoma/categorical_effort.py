"""Check a caller-declared categorical sampling model, separate from observations."""

from __future__ import annotations

from fractions import Fraction
import json
from pathlib import Path
import subprocess
from typing import Any


def checked_model(
    *, total: int, first: int, second: int, draws: int, samples: int, checker: Path
) -> dict[str, Any]:
    """Evaluate iid categorical draws under an explicit finite rational law.

    Weights are caller inputs, not estimates from pollen observations. The
    checker verifies integer formulas and covariance sign, not the iid premise
    or probability-law derivation.
    """
    values = (total, first, second, draws, samples)
    if any(type(value) is not int or value < 0 for value in values) or total == 0:
        raise ValueError(
            "Model parameters require nonnegative integers and positive total"
        )
    if first + second > total:
        raise ValueError("Category weights exceed the total")
    if total > 1000 or draws > 600 or samples > 128 or draws * samples > 1200:
        raise ValueError("Model parameters exceed the checker resource profile")
    space = total**draws
    no_first = (total - first) ** draws
    no_second = (total - second) ** draws
    neither = (total - first - second) ** draws
    joint = space - no_first - no_second + neither
    covariance = space * neither - no_first * no_second
    denominator = space**samples
    any_joint = denominator - (space - joint) ** samples
    pooled_only = (
        (space - joint) ** samples
        - no_first**samples
        - no_second**samples
        + neither**samples
    )
    claim = {
        "total": total,
        "first": first,
        "second": second,
        "draws": draws,
        "samples": samples,
        "jointNumerator": joint,
        "covariance": covariance,
        "anyJointNumerator": any_joint,
        "pooledOnlyNumerator": pooled_only,
        "denominator": denominator,
    }
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(claim).encode(),
        capture_output=True,
        check=False,
        timeout=30,
    )
    if (result.returncode, result.stdout) != (0, b"categorical-accepted\n"):
        raise ValueError("Categorical model checker refused")

    def ratio(numerator: int, divisor: int) -> dict[str, int]:
        value = Fraction(numerator, divisor)
        return {"numerator": value.numerator, "denominator": value.denominator}

    return {
        "model": "independent categorical draws with replacement and independent equal-effort samples",
        "parameters": {
            "total": total,
            "first": first,
            "second": second,
            "draws_per_sample": draws,
            "samples": samples,
        },
        "same_sample_joint": ratio(joint, space),
        "same_sample_covariance": ratio(covariance, space * space),
        "any_same_sample_joint": ratio(any_joint, denominator),
        "pooled_only": ratio(pooled_only, denominator),
        "scope": "Hypothetical law and caller-declared weights; no inference from native observations, missing cells, ecology or source truth. The iid probability derivation and host encoding are not proved by the checker.",
    }
