"""Compare fitted equations at fixed inputs and bound a separate transport law."""

from __future__ import annotations

from itertools import product
import math
from typing import Any

from bijux_pollenomics_lra.dispersal.kernels import dispersal_factor, gpm_values
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

from ..parameter_reference.sources import CEREAL_PROXY

CUTOFFS_M = (50_000, 100_000)
WINDS_M_S = (2, 3, 4)
RADIUS_M = 69
DIFFUSION = 0.12
TURBULENCE = 0.25
METHOD = "gpm neutral"


def settling_tail(
    fall_speed_m_s: float, cutoff_m: int, wind_m_s: int
) -> tuple[float, float]:
    """Enclose the fraction beyond a centred circle under neutral isotropic GPM.

    For every receiving point within radius r, a radial displacement above C+r
    is outside the cutoff C, and one at most C-r is inside. The same inequalities
    apply after averaging the disk. They do not use the historical lake LOESS.
    """
    if (
        not 0.006 <= fall_speed_m_s <= 0.15
        or cutoff_m not in CUTOFFS_M
        or wind_m_s not in WINDS_M_S
    ):
        raise ValueError("Transport scenario is outside the declared domain")
    return (
        float(
            gpm_values(
                cutoff_m + RADIUS_M, fall_speed_m_s, DIFFUSION, TURBULENCE, wind_m_s
            )
        ),
        float(
            gpm_values(
                cutoff_m - RADIUS_M, fall_speed_m_s, DIFFUSION, TURBULENCE, wind_m_s
            )
        ),
    )


def _reference_cover(
    counts: list[int], ppe: list[float], factors: list[float]
) -> list[float]:
    scaled = [
        count / product_ / k
        for count, product_, k in zip(counts, ppe, factors, strict=True)
    ]
    return [100 * value / math.fsum(scaled) for value in scaled]


def compare(case: dict[str, Any]) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Use identical count, PPE and fall-speed vectors in both response arms."""
    if case["metadata_static_radius_m"] != RADIUS_M or case["core"] != "BUS":
        raise ValueError(
            "Receptor diagnostic requires the exact Bussjösjön radius scenario"
        )
    taxa = case["parameter_taxa"]
    ppe = list(map(float, case["parameter_ppe"]))
    speeds = list(map(float, case["parameter_fall_speed_m_s"]))
    functions: list[dict[str, Any]] = []
    comparisons: list[dict[str, Any]] = []
    for cutoff, wind in product(CUTOFFS_M, WINDS_M_S):
        lake, peat = [], []
        for taxon, speed in zip(taxa, speeds, strict=True):
            lower, upper = settling_tail(speed, cutoff, wind)
            # The public API takes diameter in both arms. The historical lake
            # integral uses radius internally, whereas the GPM peat arm uses
            # diameter as its inner distance.
            lake_k = float(
                dispersal_factor(speed, "lake", 2 * RADIUS_M, METHOD, cutoff, wind)
            )
            peat_k = float(
                dispersal_factor(speed, "peatland", 2 * RADIUS_M, METHOD, cutoff, wind)
            )
            if not all(
                math.isfinite(value) and value > 0 for value in (lake_k, peat_k)
            ):
                raise ValueError("Scoped response must produce positive finite factors")
            lake.append(lake_k)
            peat.append(peat_k)
            functions.append(
                {
                    "taxon": taxon,
                    "fall_speed_m_s": speed,
                    "wind_m_s": wind,
                    "cutoff_m": cutoff,
                    "bus_metadata_scenario_radius_m": RADIUS_M,
                    "lake_k": lake_k,
                    "peat_k": peat_k,
                    "isotropic_disk_tail_lower_fraction": lower,
                    "isotropic_disk_tail_upper_fraction": upper,
                }
            )
        for window in case["results"]:
            (counts,) = window["hypothesized_panel_counts"]
            if (
                any(type(count) is not int or count < 0 for count in counts)
                or sum(counts) != window["panel_NISP_sum"]
            ):
                raise ValueError(
                    "Retained Bussjösjön count vector differs from its declared total"
                )
            lake_cover = reveals_cover(counts, ppe, lake, round_digits=None).tolist()
            peat_cover = reveals_cover(counts, ppe, peat, round_digits=None).tolist()
            for observed, factors in ((lake_cover, lake), (peat_cover, peat)):
                if any(
                    not math.isclose(value, expected, rel_tol=0, abs_tol=1e-12)
                    for value, expected in zip(
                        observed, _reference_cover(counts, ppe, factors), strict=True
                    )
                ):
                    raise ValueError(
                        "Scalar fixed-count comparison differs from REVEALS"
                    )
            differences = [b - a for a, b in zip(lake_cover, peat_cover, strict=True)]
            for index, taxon in enumerate(taxa):
                comparisons.append(
                    {
                        "source_support_key": window["source_support_key"],
                        "younger_cal_bp": float(window["younger_cal_bp"]),
                        "older_cal_bp_exclusive": float(
                            window["older_cal_bp_exclusive"]
                        ),
                        "counted_source_samples": window["native_sample_count"],
                        "conditional_panel_NISP_sum": window["panel_NISP_sum"],
                        "cutoff_m": cutoff,
                        "wind_m_s": wind,
                        "taxon": taxon,
                        "cereal_proxy": taxon == CEREAL_PROXY,
                        "lake_percent": lake_cover[index],
                        "peat_percent": peat_cover[index],
                        "peat_minus_lake_pp": differences[index],
                    }
                )
    return functions, comparisons
