"""Conditional Figure 6 bounds on paired, closed percentage-point axes."""

from __future__ import annotations

from contextlib import suppress
import csv
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import inspect
from io import StringIO
import json
import math
from math import lcm
import os
from pathlib import Path
import signal
import subprocess
import sys
from typing import Literal

from .published_figure_comparison import check

_OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/published_figure_comparison.py"
)
_SOURCE = Path("reports/science/vegetation-reference/southern-sweden-figure")
_PINS = {
    "printed-labels.csv": "e7e6f04e4711690421ca4c84af9e1237cbdb3b95554d63a6d81e2a61ff2a3f54",
    "report.json": "7205071dc7bd4b7bdf99c77788583bfbb1ab8699546c9f5acd3e6566da4e7e57",
}


@dataclass(frozen=True)
class Identity:
    """One executable or source owner observed at both endpoints."""

    role: str
    path: str
    sha256: str


@dataclass(frozen=True)
class WeightAssessment:
    """A sufficient bound and its bounded owner/runtime identity receipt."""

    decision: Literal["certified", "undecided"]
    floor: Fraction | None
    identities: tuple[Identity, ...]


def _identities(repository: Path, checker: Path) -> tuple[Identity, ...]:
    source = Path(inspect.getfile(check)).resolve(strict=True)
    if source != (repository / _OWNER).resolve(strict=True):
        raise ValueError(
            "Loaded figure-account owner differs from the requested repository"
        )
    paths = (
        ("owner", source),
        ("python", Path(sys.executable).resolve(strict=True)),
        ("checker", checker.resolve(strict=True)),
    )
    return tuple(
        Identity(role, str(path), sha256(path.read_bytes()).hexdigest())
        for role, path in paths
    )


@dataclass(frozen=True)
class Composition:
    """One exact percentage-point vector on an explicitly named taxon axis."""

    taxa: tuple[str, ...]
    values: tuple[Fraction, ...]
    unit: Literal["percentage_points"] = "percentage_points"

    def validate(self) -> None:
        """Reject ambiguous names, non-exact values, and non-closed vectors."""
        if self.unit != "percentage_points" or not self.taxa:
            raise ValueError("A nonempty percentage-point axis is required")
        if len(self.taxa) != len(self.values) or len(set(self.taxa)) != len(self.taxa):
            raise ValueError("Axis identities must be unique and match values")
        if any(not isinstance(x, str) or not x for x in self.taxa):
            raise ValueError("Taxon identities must be nonempty strings")
        if any(type(x) is not Fraction or x < 0 for x in self.values):
            raise ValueError("Values must be nonnegative exact fractions")
        if sum(self.values, Fraction()) != 100:
            raise ValueError("Each percentage-point vector must sum to 100")


def _retained(repository: Path) -> list[dict[str, str]]:
    bodies = {name: (repository / _SOURCE / name).read_bytes() for name in _PINS}
    if any(
        sha256(bodies[name]).hexdigest() != digest for name, digest in _PINS.items()
    ):
        raise ValueError("Retained printed figure account differs from pinned bytes")
    rows = list(csv.DictReader(StringIO(bodies["printed-labels.csv"].decode("utf-8"))))
    check(rows, json.loads(bodies["report.json"]))
    return rows


def _encoded_rows(rows: list[dict[str, str]]) -> list[dict[str, str | int]]:
    encoded: list[dict[str, str | int]] = []
    for row in rows:
        pollen = int(row["pollen_percent"])
        reveals = int(row["reveals_percent"])
        observed = int(row["observed_vegetation_percent"])
        encoded.append(
            {
                "region": row["region"],
                "taxon": row["taxon"],
                "pollen": pollen,
                "reveals": reveals,
                "observed": observed,
                "margin": abs(pollen - observed) - abs(reveals - observed) - 2,
            }
        )
    return encoded


def check_weights(
    repository: Path,
    checker: Path,
    weights: tuple[Fraction, ...],
    *,
    timeout_seconds: float = 120,
) -> WeightAssessment:
    """Check nine shared weights; the returned floor is for their weighted mean.

    The checker verifies the printed constants and sufficient 31:1 weight
    premise. The endpoint identity checks do not authenticate dynamic libraries
    or make the read-and-execute sequence atomic.
    """
    if len(weights) != 9 or any(type(x) is not Fraction or x <= 0 for x in weights):
        raise ValueError("Nine positive exact shared weights are required")
    if (
        isinstance(timeout_seconds, bool)
        or not isinstance(timeout_seconds, (int, float))
        or not math.isfinite(timeout_seconds)
        or timeout_seconds <= 0
    ):
        raise ValueError("Checker timeout must be finite and positive")
    before = _identities(repository, checker)
    rows = _retained(repository)
    denominator = lcm(*(x.denominator for x in weights))
    integers = [int(x * denominator) for x in weights]
    minimum = min(integers)
    executable = checker.resolve(strict=True)
    payload = {"rows": _encoded_rows(rows), "minimum": minimum, "weights": integers}
    process = subprocess.Popen(  # nosec B603
        [str(executable)],
        text=True,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=os.name == "posix",
    )

    def stop() -> None:
        if os.name == "posix":
            with suppress(ProcessLookupError):
                os.killpg(process.pid, signal.SIGKILL)
        else:
            process.kill()

    try:
        stdout, stderr = process.communicate(
            json.dumps(payload), timeout=timeout_seconds
        )
    except subprocess.TimeoutExpired as error:
        stop()
        stdout, stderr = process.communicate()
        raise subprocess.TimeoutExpired(
            error.cmd, timeout_seconds, output=stdout, stderr=stderr
        ) from error
    except BaseException:
        stop()
        process.communicate()
        raise
    if process.returncode:
        raise subprocess.CalledProcessError(
            process.returncode, [str(executable)], output=stdout, stderr=stderr
        )
    if _identities(repository, checker) != before or _retained(repository) != rows:
        raise ValueError(
            "Owner, runtime, checker or retained source changed during verification"
        )
    answer = json.loads(stdout)
    if not isinstance(answer, list) or len(answer) != 2 or answer[0] is not True:
        raise ValueError("Checker refused the retained printed labels")
    if answer[1] is not True:
        return WeightAssessment("undecided", None, before)
    return WeightAssessment(
        "certified", 2 * min(weights) / sum(weights, Fraction()), before
    )


def conditional_axis_gain(
    repository: Path,
    region: Literal["Skåne", "Småland"],
    pollen: Composition,
    reveals: Composition,
    observed: Composition,
    *,
    checker: Path,
    rounding: Literal["closed_half_point"],
    denominator: int,
) -> Fraction:
    """Check a caller-supplied completion under the stated mathematical premises.

    The caller supplies identities and complete vectors. This conditional check
    does not establish that those identities are the paper's historical axis.
    """
    if rounding != "closed_half_point" or region not in ("Skåne", "Småland"):
        raise ValueError("The declared region and closed half-point model are required")
    for vector in (pollen, reveals, observed):
        vector.validate()
    if pollen.taxa != reveals.taxa or pollen.taxa != observed.taxa:
        raise ValueError("The three paired taxon mappings must agree")
    if type(denominator) is not int or denominator != len(pollen.taxa):
        raise ValueError("The denominator must equal the common complete axis")
    if check_weights(repository, checker, (Fraction(1),) * 9).decision != "certified":
        raise ValueError("Checker refused the equal-weight source certificate")
    rows = [row for row in _retained(repository) if row["region"] == region]
    positions = {name: index for index, name in enumerate(pollen.taxa)}
    for row in rows:
        if row["taxon"] not in positions:
            raise ValueError("A named printed taxon is absent from the axis")
        index = positions[row["taxon"]]
        for vector, field in (
            (pollen, "pollen_percent"),
            (reveals, "reveals_percent"),
            (observed, "observed_vegetation_percent"),
        ):
            if abs(vector.values[index] - int(row[field])) > Fraction(1, 2):
                raise ValueError(
                    "A completion differs from its printed half-point interval"
                )
    gain = sum(
        (
            abs(p - o) - abs(r - o)
            for p, r, o in zip(
                pollen.values, reveals.values, observed.values, strict=True
            )
        ),
        Fraction(),
    )
    if gain < (17 if region == "Skåne" else 18):
        raise ValueError("Completion violates the proved conditional bound")
    return gain / denominator


def retained_full_axis_status() -> str:
    """Refuse an empirical 26-taxon MAE until a paired source axis is verified."""
    return "unavailable: the retained printed figure does not establish a paired 26-taxon axis"


def synthetic_completion(
    repository: Path, region: Literal["Skåne", "Småland"]
) -> tuple[Composition, Composition, Composition]:
    """Construct one conditional 26-entry completion with invented omitted identities.

    The synthetic axis demonstrates compatibility of the stated closure and
    printed-label premises; it is not a source-derived taxon roster.
    """
    if region not in ("Skåne", "Småland"):
        raise ValueError("Unknown region")
    rows = [row for row in _retained(repository) if row["region"] == region]
    count = 26 - len(rows)
    taxa = tuple(row["taxon"] for row in rows) + tuple(
        f"synthetic-omitted-{index}" for index in range(count)
    )
    result = []
    for field in ("pollen_percent", "reveals_percent", "observed_vegetation_percent"):
        named = tuple(Fraction(int(row[field])) for row in rows)
        values = named + (100 - sum(named, Fraction()),) + (Fraction(),) * (count - 1)
        vector = Composition(taxa, values)
        vector.validate()
        result.append(vector)
    return result[0], result[1], result[2]
