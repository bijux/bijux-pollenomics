"""Sharp shared-bin lake-gap variation under the retained joint counting set."""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Any

from .arithmetic import family_confidence
from .source import DATASETS, SOURCE, SOURCE_SHA256, TAXA, read_population

_REPORT = "docs/report/countries/sweden/observed-pollen-trajectory/pair-counting.json"
_SHA256 = "98d3061987fdf098c6f8b8091faef5f90aae7490e4527726ca3a46326c3707cd"
Interval = tuple[Fraction, Fraction]


@dataclass(frozen=True, slots=True)
class SharedBin:
    """One matched bin with lake-specific supported first-taxon fractions."""

    identifier: int
    first: Interval
    second: Interval


@dataclass(frozen=True, slots=True)
class AttainedGap:
    """A concrete pair of fractions and their difference on the same bin."""

    identifier: int
    first: Fraction
    second: Fraction

    @property
    def difference(self) -> Fraction:
        """Return the first lake minus the second lake."""
        return self.first - self.second


@dataclass(frozen=True, slots=True)
class GapEnvelope:
    """Sharp minimum and maximum cross-bin ranges and attaining selections."""

    minimum: Fraction
    maximum: Fraction
    minimum_witness: tuple[AttainedGap, ...]
    maximum_witness: tuple[AttainedGap, ...]


def gap_envelope(bins: tuple[SharedBin, ...]) -> GapEnvelope:
    """Find the exact range extrema over the Cartesian product of joint boxes.

    Each bin gap lies in [first.low-second.high, first.high-second.low].
    A choice in every interval must have range at least max(low)-min(high),
    clipped at zero. Clamping the largest lower endpoint into each interval
    attains that range. For the largest range, choose opposite endpoints
    of two distinct bins. Each gap is lifted to a feasible pair in its box.
    """
    if len(bins) < 2 or len({row.identifier for row in bins}) != len(bins):
        raise ValueError("Expected at least two distinct shared bins")
    if any(
        type(lo) is not Fraction or type(hi) is not Fraction or not 0 <= lo <= hi <= 1
        for row in bins
        for lo, hi in (row.first, row.second)
    ):
        raise ValueError("Expected supported exact closed counting intervals")
    gaps = tuple(
        (row.first[0] - row.second[1], row.first[1] - row.second[0]) for row in bins
    )
    high_low = max(lo for lo, _ in gaps)
    low_high = min(hi for _, hi in gaps)
    min_values = tuple(min(hi, max(lo, high_low)) for lo, hi in gaps)
    upper, low_index, high_index = max(
        (upper - lower, i, j)
        for i, (lower, _) in enumerate(gaps)
        for j, (_, upper) in enumerate(gaps)
        if i != j
    )
    max_values = list(min_values)
    max_values[low_index] = gaps[low_index][0]
    max_values[high_index] = gaps[high_index][1]

    def lift(selected: tuple[Fraction, ...]) -> tuple[AttainedGap, ...]:
        values = []
        for row, target in zip(bins, selected, strict=True):
            second = max(row.second[0], row.first[0] - target)
            first = second + target
            if first > row.first[1] or second > row.second[1]:
                raise ValueError("Could not attain a declared feasible lake gap")
            values.append(AttainedGap(row.identifier, first, second))
        return tuple(values)

    return GapEnvelope(
        max(Fraction(0), high_low - low_high),
        upper,
        lift(min_values),
        lift(tuple(max_values)),
    )


def verify_minimum(
    bins: tuple[SharedBin, ...], envelope: GapEnvelope, checker: Path
) -> None:
    """Pass the keyed represented bounds and the attaining minimum to Lean."""
    selected = envelope.minimum_witness
    if tuple(row.identifier for row in bins) != tuple(
        row.identifier for row in selected
    ):
        raise ValueError("Lake-gap witness changed its bin axis")
    low = max(row.first[0] - row.second[1] for row in bins)
    high = min(row.first[1] - row.second[0] for row in bins)
    if envelope.minimum != max(Fraction(0), low - high):
        raise ValueError("Lake-gap witness changed its minimum")
    scale = lcm(
        *(
            x.denominator
            for row, point in zip(bins, selected, strict=True)
            for x in (*row.first, *row.second, point.first, point.second)
        )
    )
    rows = []
    for row, point in zip(bins, selected, strict=True):
        values = (*row.first, *row.second, point.first, point.second)
        rows.append(
            {
                "bin": row.identifier,
                **{
                    name: int(value * scale)
                    for name, value in zip(
                        (
                            "firstLo",
                            "firstHi",
                            "secondLo",
                            "secondHi",
                            "first",
                            "second",
                        ),
                        values,
                        strict=True,
                    )
                },
            }
        )
    request = {
        "rows": rows,
        "greatestLower": int(low * scale),
        "leastUpper": int(high * scale),
    }
    try:
        result = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            timeout=30,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Shared lake-gap checker could not run") from error
    if (result.returncode, result.stdout) != (0, b"accepted\n"):
        raise ValueError("Shared lake-gap checker refused the interval witness")


def _bin_interval(row: dict[str, Any]) -> Interval:
    lo, other_lo = map(Fraction.from_float, row["lower"])
    hi, other_hi = map(Fraction.from_float, row["upper"])
    return max(lo, 1 - other_hi), min(hi, 1 - other_lo)


def replay(repository: Path, *, checker: Path | None = None) -> GapEnvelope:
    """Verify the joint-family budget and counts before using retained intervals."""
    raw = (repository / _REPORT).read_bytes()
    if hashlib.sha256(raw).hexdigest() != _SHA256:
        raise ValueError("Retained literal-pair counting report differs")
    report = json.loads(raw)
    native = read_population(repository)
    confidence = report["binary64_confidence"]
    if (
        report["source"]
        != {"datasets": DATASETS, "path": SOURCE, "sha256": SOURCE_SHA256}
        or tuple(report["taxa"]) != TAXA
        or report["family_native_sample_population"] != len(native)
        or confidence != family_confidence(len(native))
        or Fraction(report["actual_union_bound_fraction"])
        != len(native) * (1 - Fraction(confidence))
        or Fraction(report["family_exact_max_error"]) != Fraction(1, 20)
    ):
        raise ValueError("Counting source, axis or simultaneous budget differs")
    joined = {(row["dataset_id"], row["bin_id"]): row for row in report["bins"]}
    if len(joined) != len(report["bins"]) or set(joined) != {
        (owner, identifier) for owner in DATASETS for identifier in range(-1, 12)
    }:
        raise ValueError("Original lake and bin roster differs")
    for (owner, identifier), row in joined.items():
        samples = [
            s for s in native if s["dataset_id"] == owner and s["bin_id"] == identifier
        ]
        admitted = [s for s in samples if s["admitted"]]
        if (
            row["native_sample_count"] != len(samples)
            or row["available"] != bool(admitted)
            or row["refused_sample_count"] != len(samples) - len(admitted)
            or row["sample_count"] != len(admitted)
        ):
            raise ValueError("Retained bin membership differs from native samples")
        if admitted and (
            row["pair_total"] != sum(s["pair_total"] for s in admitted)
            or row["counts"]
            != [sum(s["counts"][i] for s in admitted) for i in range(len(TAXA))]
        ):
            raise ValueError("Retained bin count membership differs")
    first, second = tuple(DATASETS)
    shared = tuple(
        SharedBin(
            identifier,
            _bin_interval(joined[first, identifier]),
            _bin_interval(joined[second, identifier]),
        )
        for identifier in range(-1, 12)
        if joined[first, identifier]["available"]
        and joined[second, identifier]["available"]
    )
    result = gap_envelope(shared)
    if checker is not None:
        verify_minimum(shared, result, checker)
    return result
