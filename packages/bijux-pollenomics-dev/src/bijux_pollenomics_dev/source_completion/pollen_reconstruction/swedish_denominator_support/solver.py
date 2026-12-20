"""Certify every common-label denominator enlargement or one counterexample."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import json
import subprocess


@dataclass(frozen=True)
class Addition:
    """One exact native label's reported mass in two oriented windows."""

    label: str
    first: int
    second: int


@dataclass(frozen=True)
class Decision:
    """A universal pass, or one attained common-label failure."""

    passed: bool
    labels: tuple[str, ...]
    witness: tuple[str, ...] | None
    endpoint: tuple[int, int] | None
    stage_peak_states: int
    payload_bytes: int


def _request(checker: str, payload: dict[str, object], expected: str) -> int:
    data = json.dumps(payload, separators=(",", ":"))
    process = subprocess.run(
        [checker], input=data, text=True, capture_output=True, check=False, timeout=60
    )
    if process.returncode != 0 or process.stdout.strip() != expected:
        raise ValueError("Denominator checker refused the represented certificate")
    return len(data.encode())


def certify(
    *,
    first: int,
    second: int,
    old_count: int,
    new_count: int,
    threshold: Fraction,
    additions: tuple[Addition, ...],
    checker: str,
) -> Decision:
    """Check all subsets or exhibit a concrete failing common-label subset.

    Both windows use the same label mask. The source-to-label mapping and
    orientation are caller-owned; no biological absence or chronology is inferred.
    """
    scalars = (first, second, old_count, new_count)
    if (
        any(type(x) is not int or x < 0 for x in scalars)
        or first == 0
        or second == 0
        or old_count > first
        or new_count > second
    ):
        raise ValueError(
            "Positive source denominators and valid integer counts are required"
        )
    if (
        type(threshold) is not Fraction
        or threshold <= 0
        or threshold.numerator.bit_length() > 128
        or threshold.denominator.bit_length() > 128
    ):
        raise ValueError("Positive bounded exact threshold is required")
    if (
        type(additions) is not tuple
        or len(additions) > 256
        or any(type(x) is not Addition for x in additions)
    ):
        raise ValueError("A bounded typed label roster is required")
    if any(
        type(x.label) is not str
        or not x.label
        or x.label != x.label.strip()
        or type(x.first) is not int
        or type(x.second) is not int
        or x.first < 0
        or x.second < 0
        for x in additions
    ):
        raise ValueError("Distinct native label and nonnegative masses are required")
    labels = tuple(x.label for x in additions)
    if (
        len(set(labels)) != len(labels)
        or first + sum(x.first for x in additions) >= 100000
        or second + sum(x.second for x in additions) >= 100000
    ):
        raise ValueError("Duplicate labels or represented denominator outside scope")

    def passes(a: int, b: int) -> bool:
        return (
            threshold.denominator * old_count * b + threshold.numerator * a * b
            <= threshold.denominator * new_count * a
        )

    def dense(state: dict[int, tuple[int, int]]) -> list[int | None]:
        result: list[int | None] = [None] * (max(state) + 1)
        for a, (b, _) in state.items():
            result[a] = b
        return result

    start = {"first": first, "second": second}
    points = [{"first": x.first, "second": x.second} for x in additions]
    common: dict[str, object] = {
        "start": start,
        "additions": points,
        "oldCount": old_count,
        "newCount": new_count,
        "thresholdNum": threshold.numerator,
        "thresholdDen": threshold.denominator,
    }
    states: dict[int, tuple[int, int]] = {first: (second, 0)}
    stages = [dense(states)]
    failure: tuple[int, int, int] | None = None
    peak = 1
    if not passes(first, second):
        failure = (first, second, 0)
    for index, addition in enumerate(additions):
        if failure is not None:
            break
        updated = dict(states)
        for a, (b, mask) in states.items():
            key, value = a + addition.first, b + addition.second
            if key not in updated or value > updated[key][0]:
                updated[key] = (value, mask | (1 << index))
        states = updated
        peak = max(peak, len(states))
        bad = next(
            ((a, b, mask) for a, (b, mask) in states.items() if not passes(a, b)), None
        )
        if bad is not None:
            failure = bad
        else:
            stages.append(dense(states))
    if failure is not None:
        a, b, mask = failure
        bits = [bool(mask & (1 << i)) for i in range(len(additions))]
        witness = {**common, "mask": bits, "result": {"first": a, "second": b}}
        size = _request(
            checker,
            {"kind": "counterexample", "proof": None, "witness": witness},
            "subset-witness-accepted",
        )
        return Decision(
            False,
            labels,
            tuple(
                label for label, selected in zip(labels, bits, strict=True) if selected
            ),
            (a, b),
            peak,
            size,
        )
    proof = {**common, "envelopes": stages}
    size = _request(
        checker,
        {"kind": "all-pass", "proof": proof, "witness": None},
        "all-subsets-accepted",
    )
    return Decision(True, labels, None, None, peak, size)
