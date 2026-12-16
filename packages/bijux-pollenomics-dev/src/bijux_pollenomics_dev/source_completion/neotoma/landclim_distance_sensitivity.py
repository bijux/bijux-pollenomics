"""Check conditional distance-rank sensitivity for the retained Swedish roster."""

from __future__ import annotations

import json
import math
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics_dev.source_completion import swedish_site_identity
from bijux_pollenomics_dev.source_completion.neotoma import landclim_point_coincidence

TICKS_PER_KM = 1_000_000_000
SCENARIOS = {"represented": 0, "one_metre": 1_000_000, "one_kilometre": 1_000_000_000}


def enclose_km(value: float, radius: int) -> tuple[int, int]:
    """Enclose a represented binary64 distance in integer micrometres."""
    if not math.isfinite(value) or value < 0 or radius < 0:
        raise ValueError("distance or scenario radius is invalid")
    numerator, denominator = value.as_integer_ratio()
    scaled = numerator * TICKS_PER_KM
    lower = scaled // denominator
    upper = -(-scaled // denominator)
    return max(0, lower - radius), upper + radius


def _point(encoded: dict[str, int]) -> tuple[float, float]:
    scale = landclim_point_coincidence.SCALE
    return encoded["longitude"] / scale, encoded["latitude"] / scale


def prepare(repository: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build scenarios from pinned source points and the existing distance owner."""
    point_claims, outcomes = landclim_point_coincidence.prepare(repository)
    selected = (row for row in outcomes if row["status"] == "evaluated")
    claims: list[dict[str, Any]] = []
    subjects: list[dict[str, Any]] = []
    for point_claim, subject in zip(point_claims, selected, strict=True):
        target = _point(point_claim["target"])
        distances = [
            (
                record["identity"],
                swedish_site_identity.distance_km(target, _point(record["point"])),
            )
            for record in point_claim["records"]
        ]
        scenarios: dict[str, Any] = {}
        for name, radius in SCENARIOS.items():
            intervals = []
            for identity, distance in distances:
                lower, upper = enclose_km(distance, radius)
                intervals.append({"identity": identity, "lower": lower, "upper": upper})
            possible = sorted(
                candidate["identity"]
                for candidate in intervals
                if all(
                    candidate["lower"] <= rival["upper"]
                    for rival in intervals
                    if rival["identity"] != candidate["identity"]
                )
            )
            necessary = sorted(
                candidate["identity"]
                for candidate in intervals
                if all(
                    candidate["upper"] < rival["lower"]
                    for rival in intervals
                    if rival["identity"] != candidate["identity"]
                )
            )
            claims.append(
                {"intervals": intervals, "possible": possible, "necessary": necessary}
            )
            scenarios[name] = {"possible": possible, "necessary": necessary}
        subjects.append({"site_id": subject["site_id"], "scenarios": scenarios})
    missing = [row["site_id"] for row in outcomes if row["status"] != "evaluated"]
    subjects.extend({"site_id": identity, "scenarios": None} for identity in missing)
    return claims, subjects


def checked_result(repository: Path, checker: Path) -> dict[str, Any]:
    """Publish scenarios only after the governed checker accepts all claims."""
    claims, subjects = prepare(repository)
    result = subprocess.run(
        [str(checker)],
        input=json.dumps(claims).encode(),
        capture_output=True,
        timeout=120,
        check=False,
    )
    if result.returncode != 0 or result.stdout != b"distance-intervals-accepted\n":
        raise ValueError("distance interval checker refused")
    return {
        "source_sha256": landclim_point_coincidence.SOURCES,
        "ticks_per_km": TICKS_PER_KM,
        "independent_scenario_radius_ticks": SCENARIOS,
        "subjects": subjects,
        "scope": (
            "Illustrative independent perturbations of represented computed distances; "
            "not estimates of coordinate error. Outward rounding can add candidates. "
            "The proof assumes the source mapping, "
            "host distance calculation and outward encoding; it does not verify haversine "
            "arithmetic, physical locations, geographic uncertainty or shared cores."
        ),
    }


def main() -> None:
    """Print the checked sensitivity result for the supplied proof build."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--checker", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(checked_result(args.repository, args.checker), indent=2))


if __name__ == "__main__":
    main()
