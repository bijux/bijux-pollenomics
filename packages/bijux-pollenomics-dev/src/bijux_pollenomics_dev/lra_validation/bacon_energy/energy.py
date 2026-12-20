"""Distinguish a pinned native energy kernel from a normalized measurement law."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import math
from pathlib import Path

from scipy.special import stdtr

PROTOCOL = Path(
    "reports/science/chronology/abborrtjarnen-bacon/physical-rate-protocol.json"
)
PROTOCOL_SHA256 = "9853d0f6387428589f2a9ce6f81e9bd8096c161b70e9732d8dd21165cd525a1d"
RBACON_SHA256 = "be84e057411fde7bfad86af9f1148285ca10adf64af18331a08703ed8f95aa42"


@dataclass(frozen=True)
class EnergyLaw:
    """Native energy plus a separately normalized fixed-variance law."""

    energy: float
    log_measurement_normalizer: float
    normalized_log_measurement_density: float
    degrees_of_freedom: float
    scale_years: float
    variance_years_squared: float | None


@dataclass(frozen=True)
class SurfaceAnchor:
    """One protocol-bound artificial calendar anchor and computational support."""

    protocol_sha256: str
    source_sha256: str
    source_version: str
    depth_cm: float
    age_cal_bp: float
    error_argument_years: float
    shape_a: float
    rate_b: float
    lower_cal_bp: float
    upper_cal_bp: float
    status: str
    radiocarbon_control_count: int
    bottom_pseudo_role: str


def determination_energy(
    *, observed: float, mean: float, variance: float, a: float, b: float
) -> EnergyLaw:
    """Evaluate the native kernel and its conditional measurement normalizer.

    Normalization is in the observation variable at fixed mean and variance. It
    does not turn a varying-calibration age kernel into an age posterior.
    """
    values = (observed, mean, variance, a, b)
    try:
        invalid = any(
            type(x) not in (int, float) or not math.isfinite(x) for x in values
        )
    except OverflowError as error:
        raise ValueError("Energy input is numerically unresolved") from error
    if invalid or variance <= 0 or a <= 0 or b <= 0:
        raise ValueError("Require finite observation and positive variance, a and b")
    try:
        residual = observed - mean
        argument = b + residual * residual / (2 * variance)
        energy = (a + 0.5) * math.log(argument)
        log_normalizer = (
            math.lgamma(a + 0.5)
            - math.lgamma(a)
            + a * math.log(b)
            - 0.5 * math.log(2 * math.pi * variance)
        )
        scale = math.sqrt(b * variance / a)
        student_variance = b * variance / (a - 1) if a > 1 else None
    except (OverflowError, ValueError, ZeroDivisionError) as error:
        raise ValueError("Energy or normalization is numerically unresolved") from error
    log_density = log_normalizer - energy
    result = (energy, log_normalizer, log_density, scale, 2 * a)
    if (
        any(not math.isfinite(x) for x in result)
        or scale <= 0
        or (student_variance is not None and not math.isfinite(student_variance))
    ):
        raise ValueError("Energy or normalization is numerically unresolved")
    return EnergyLaw(
        energy, log_normalizer, log_normalizer - energy, 2 * a, scale, student_variance
    )


def load_surface_anchor(repository: Path) -> SurfaceAnchor:
    """Capture and verify the retained protocol's artificial calendar anchor."""
    raw = (repository / PROTOCOL).read_bytes()
    if sha256(raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("Chronology protocol identity differs")
    protocol = json.loads(raw)
    runtime, model = protocol["runtime"], protocol["model"]
    surface = protocol["chronology_inputs"]["surface"]
    if (
        runtime["rbacon"],
        runtime["rbacon_archive_sha256"],
        model["normal"],
        model["t_a"],
        model["t_b"],
        surface["cc"],
    ) != ("4.0.2", RBACON_SHA256, False, 3, 4, 0):
        raise ValueError("Pinned native energy profile differs")
    return SurfaceAnchor(
        PROTOCOL_SHA256,
        RBACON_SHA256,
        "4.0.2",
        float(surface["depth_cm"]),
        float(surface["age_cal_bp"]),
        float(surface["error_argument_years"]),
        float(model["t_a"]),
        float(model["t_b"]),
        float(model["youngest_age_cal_bp"]),
        float(model["oldest_age_cal_bp"]),
        surface["status"],
        protocol["chronology_inputs"]["control_count"],
        model["source_generated_bottom_likelihood"]["role"],
    )


def anchor_uniform_conditional_density(anchor: SurfaceAnchor, age: float) -> float:
    """Normalize the isolated anchor under a hypothetical uniform age prior.

    This is not the native full chronology posterior or an empirical date law.
    """
    if (
        type(anchor) is not SurfaceAnchor
        or type(age) not in (int, float)
        or not anchor.lower_cal_bp <= age <= anchor.upper_cal_bp
        or not math.isfinite(age)
    ):
        raise ValueError("Age must lie in the declared finite anchor support")
    law = determination_energy(
        observed=anchor.age_cal_bp,
        mean=age,
        variance=anchor.error_argument_years**2,
        a=anchor.shape_a,
        b=anchor.rate_b,
    )
    lower = (anchor.lower_cal_bp - anchor.age_cal_bp) / law.scale_years
    upper = (anchor.upper_cal_bp - anchor.age_cal_bp) / law.scale_years
    mass = float(
        stdtr(law.degrees_of_freedom, upper) - stdtr(law.degrees_of_freedom, lower)
    )
    if not math.isfinite(mass) or not 0 < mass <= 1:
        raise ValueError("Anchor support mass is numerically unresolved")
    try:
        density = math.exp(law.normalized_log_measurement_density) / mass
    except OverflowError as error:
        raise ValueError("Anchor density is numerically unresolved") from error
    if not math.isfinite(density) or density <= 0:
        raise ValueError("Anchor density is numerically unresolved")
    return density
