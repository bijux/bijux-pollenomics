"""Exact stationary sampling clocks on a supplied finite joint-state law."""

from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json
from math import lcm
from pathlib import Path
import re
import subprocess

Vector = tuple[Fraction, ...]
Matrix = tuple[Vector, ...]


@dataclass(frozen=True, slots=True)
class StationaryClocks:
    """The fixed-proposal and accepted-event masses on the same joint states."""

    exit_rates: Vector
    fixed_proposal: Vector
    accepted_event: Vector
    accepted_transition: Matrix


def stationary_clocks(mass: Vector, accepted: Matrix) -> StationaryClocks:
    """Check stationarity before converting the clock.

    The accepted transition matrix stores event probabilities, including any
    accepted self-event. Rejected proposals supply the residual diagonal of
    the full kernel. Stationarity of the full kernel gives incoming accepted
    flux at j equal to pi[j] times its acceptance rate. Conditioning each
    row on acceptance gives the accepted-event invariant mass proportional
    to that flux. Zero-rate states have no mass on this clock.
    """
    size = len(mass)
    if (
        not size
        or len(accepted) != size
        or any(len(row) != size for row in accepted)
        or any(
            type(x) is not Fraction or x < 0 for row in (*accepted, mass) for x in row
        )
        or sum(mass) != 1
    ):
        raise ValueError("Expected an exact probability mass and matching event matrix")
    rates = tuple(sum(row, Fraction()) for row in accepted)
    if any(rate > 1 for rate in rates):
        raise ValueError("A row accepts more events than its unit probability")
    flux = tuple(pi * rate for pi, rate in zip(mass, rates, strict=True))
    incoming = tuple(
        sum((pi * a for pi, a in zip(mass, column, strict=True)), Fraction())
        for column in zip(*accepted, strict=True)
    )
    if flux != incoming:
        raise ValueError(
            "The supplied mass is not stationary on the fixed-proposal clock"
        )
    total = sum(flux, Fraction())
    if not total:
        raise ValueError("The stationary population has no accepted events")
    event_mass = tuple(value / total for value in flux)
    event_transition = tuple(
        tuple(value / rate for value in row)
        if rate
        else tuple(Fraction(int(i == j)) for j in range(size))
        for i, (row, rate) in enumerate(zip(accepted, rates, strict=True))
    )
    return StationaryClocks(rates, mass, event_mass, event_transition)


def project_written_state(
    mass: Vector, written_state: tuple[str, ...]
) -> dict[str, Fraction]:
    """Project the full chain without filtering repeated written states."""
    if len(mass) != len(written_state) or any(
        not isinstance(x, str) or not x for x in written_state
    ):
        raise ValueError("Every joint state requires a written-state owner")
    result: dict[str, Fraction] = {}
    for probability, owner in zip(mass, written_state, strict=True):
        result[owner] = result.get(owner, Fraction()) + probability
    return result


def retained_clock_protocols(repository: Path) -> dict[str, str]:
    """Identify documented retained protocols, separately from any native trace."""
    root = repository / "reports/science/chronology/abborrtjarnen-bacon"
    legacy_bytes = (root / "protocol.json").read_bytes()
    current_bytes = (root / "physical-rate-protocol.json").read_bytes()
    legacy, current = json.loads(legacy_bytes), json.loads(current_bytes)
    text = (root / "README.md").read_bytes()
    narrative = text.decode()
    if (
        legacy["runtime"]["rbacon"] != "2.5.3"
        or current["runtime"]["rbacon"] != "4.0.2"
        or current["profile"] != "declared-abbo-fixed-transition-physical-rate"
        or current["model"]["native_geometry"]["sections"] != 51
        or "proposal tick (r-1)*25*dimension"
        not in current["execution"]["native_row_clock"]
        or "Rejected transitions are retained"
        not in current["execution"]["native_row_clock"]
        or "negative save interval" not in narrative
        or "positive, fixed-transition save interval" not in narrative
        or "no rejected-state dwell counts" not in narrative
    ):
        raise ValueError("Documented native clock and archive evidence differ")
    return {
        "legacy": "accepted_joint_transition",
        "current": "fixed_proposal_transition",
        "legacy_dwell_correction": "unavailable",
        "account_sha256": hashlib.sha256(text).hexdigest(),
        "legacy_protocol_sha256": hashlib.sha256(legacy_bytes).hexdigest(),
        "current_protocol_sha256": hashlib.sha256(current_bytes).hexdigest(),
    }


def verify_stationary_clock(
    result: StationaryClocks, accepted: Matrix, checker: Path
) -> None:
    """Check exact normalized accepted-event weights against the source matrix."""
    if tuple(sum(row, Fraction()) for row in accepted) != result.exit_rates:
        raise ValueError("Accepted-event rates differ from the represented matrix")
    mass = result.fixed_proposal
    event = result.accepted_event
    jump = result.accepted_transition
    mass_scale = lcm(*(value.denominator for value in mass))
    accepted_scale = lcm(*(value.denominator for row in accepted for value in row))
    jump_scale = lcm(*(value.denominator for row in jump for value in row))
    event_scale = lcm(*(value.denominator for value in event))
    request = {
        "massScale": mass_scale,
        "acceptedScale": accepted_scale,
        "jumpScale": jump_scale,
        "eventScale": event_scale,
        "rows": [
            {
                "mass": int(pi * mass_scale),
                "accepted": [int(value * accepted_scale) for value in accepted_row],
                "jump": [int(value * jump_scale) for value in jump_row],
                "eventMass": int(weight * event_scale),
            }
            for pi, accepted_row, jump_row, weight in zip(
                mass, accepted, jump, event, strict=True
            )
        ],
    }
    try:
        completed = subprocess.run(
            [str(checker)],
            input=json.dumps(request).encode(),
            capture_output=True,
            check=False,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError("Accepted-event checker could not run") from exc
    if (completed.returncode, completed.stdout) != (0, b"accepted\n"):
        raise ValueError("Accepted-event checker refused the represented clock")


@dataclass(frozen=True, slots=True)
class RetainedClockReplay:
    """Keep the verified finite control distinct from the native clock account."""

    protocols: dict[str, str]
    control: StationaryClocks


def replay_retained_clock(repository: Path, checker: Path) -> RetainedClockReplay:
    """Verify the finite control printed in the retained native clock account."""
    protocols = retained_clock_protocols(repository)
    raw = (
        repository / "reports/science/chronology/abborrtjarnen-bacon/README.md"
    ).read_bytes()
    if hashlib.sha256(raw).hexdigest() != protocols["account_sha256"]:
        raise ValueError("The retained clock account changed during verification")
    control = re.search(
        r"`pi = \(([0-9/, ]+)\)`, with a symmetric proposal to either other state\.\s+"
        r"Metropolis acceptance probabilities are `q = \(([0-9/, ]+)\)`\.\s+"
        r"The accepted-step invariant distribution is proportional to `pi\*q`, giving\s+"
        r"`\(([0-9/, ]+)\)`",
        raw.decode(),
    )
    if control is None:
        raise ValueError("The retained account has no declared three-state control")
    mass, rates, event = (
        tuple(Fraction(value) for value in group.split(","))
        for group in control.groups()
    )
    if len(mass) != 3 or any(value <= 0 for value in mass):
        raise ValueError(
            "The declared symmetric proposal requires three positive states"
        )
    accepted = tuple(
        tuple(
            Fraction() if i == j else min(Fraction(1), other / pi) / 2
            for j, other in enumerate(mass)
        )
        for i, pi in enumerate(mass)
    )
    result = stationary_clocks(mass, accepted)
    if result.exit_rates != rates or result.accepted_event != event:
        raise ValueError(
            "The account's probability claims differ from the finite replay"
        )
    verify_stationary_clock(result, accepted, checker)
    return RetainedClockReplay(protocols, result)
