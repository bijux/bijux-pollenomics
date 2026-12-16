"""Conditional bounded-population screen for pinned LandClim source tokens."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import io
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Literal
import zipfile

from .. import pft_crosswalk as source
from .archive import _number


@dataclass(frozen=True)
class ConditionalPopulationScreen:
    """Native owner and tokens under one explicitly hypothetical population law."""

    archive_sha256: str
    window: int
    grid_id: str
    column: str
    mean_token: str
    uncertainty_token: str
    conclusion: Literal["inequality_violation", "inconclusive"]


def screen_pinned_source(
    repository: Path,
    *,
    window: int,
    grid_id: str,
    column: str,
    interpret_as_population_sd: bool,
    checker: Path,
) -> ConditionalPopulationScreen:
    """Screen exact recorded tokens under a caller-declared SD interpretation.

    The source calls the uncertainty a standard error. The population-SD and
    0–100 scale interpretations are hypothetical, not source admissions.
    A passing marginal inequality does not establish a joint composition law.
    The single byte snapshot is digest-bound but does not authenticate origin.
    """
    if interpret_as_population_sd is not True:
        raise ValueError("Population-SD interpretation must be explicitly selected")
    if type(window) is not int or not 1 <= window <= 25:
        raise ValueError("A native LandClim time window is required")
    if type(grid_id) is not str or not grid_id or type(column) is not str or not column:
        raise ValueError("Native grid and variable identities are required")
    path = repository / source.ARCHIVE
    if path.is_symlink() or not path.is_file():
        raise ValueError("Pinned LandClim archive is missing or linked")
    body = path.read_bytes()
    digest = hashlib.sha256(body).hexdigest()
    if digest != source.PINNED[source.ARCHIVE]:
        raise ValueError("Pinned LandClim archive differs")
    with zipfile.ZipFile(io.BytesIO(body)) as archive:
        members = source._members(archive)
        header, means = source._records(archive, members["mean"][window], None)
        _, errors = source._records(archive, members["se"][window], header)
    if column not in header[3:]:
        raise ValueError("Native LandClim variable is absent")
    if {row["LCGRID_ID"] for row in means} != {row["LCGRID_ID"] for row in errors}:
        raise ValueError("Native mean and SE owner rosters differ")
    selected_means = [row for row in means if row["LCGRID_ID"] == grid_id]
    selected_errors = [row for row in errors if row["LCGRID_ID"] == grid_id]
    if len(selected_means) != 1 or len(selected_errors) != 1:
        raise ValueError("Native LandClim grid owner is missing or ambiguous")
    mean_row, error_row = selected_means[0], selected_errors[0]
    if any(mean_row[name] != error_row[name] for name in ("lonDD", "latDD")):
        raise ValueError("Native mean and SE coordinates differ")
    mean_token, uncertainty_token = mean_row[column], error_row[column]
    conclusion = _screen_tokens(mean_token, uncertainty_token, checker)
    return ConditionalPopulationScreen(
        digest, window, grid_id, column, mean_token, uncertainty_token, conclusion
    )


def _screen_tokens(
    mean_token: str, uncertainty_token: str, checker: Path
) -> Literal["inequality_violation", "inconclusive"]:
    """Check native finite decimal tokens under the declared population premise."""
    mean, sd = _number(mean_token), _number(uncertainty_token)
    if not 0 <= mean <= 100 or sd < 0:
        raise ValueError("Native tokens are outside the declared bounded model")
    scale = lcm(mean.denominator, sd.denominator)
    request = {
        "mean": int(mean * scale),
        "sd": int(sd * scale),
        "scale": scale,
    }
    try:
        process = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Bounded-population checker could not run") from error
    if (process.returncode, process.stdout) == (0, b"bounded-population-violation\n"):
        return "inequality_violation"
    if (process.returncode, process.stdout) == (0, b"bounded-population-compatible\n"):
        return "inconclusive"
    raise ValueError("Bounded-population checker refused source tokens")
