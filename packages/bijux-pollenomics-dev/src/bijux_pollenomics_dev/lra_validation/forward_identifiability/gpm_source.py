"""Bind a conditional GPM confounding example to retained source geometry."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path

import numpy as np

from bijux_pollenomics_lra.dispersal.kernels import gpm_values

REQUEST = Path(
    "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json"
)
REQUEST_SHA256 = "c5aea451438bda9f6dede0269fc1b03549702540cabeb6bc693908f2c791da8c"
GEOMETRY = Path(
    "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/assumptions/protocol.json"
)
GEOMETRY_SHA256 = "d9a12af1e1f7a39e690c35de19b87fc487311756a75b39318de9acba7ffe3399"


@dataclass(frozen=True)
class GpmGeometryWitness:
    """One source-identity-bound hypothetical parameter-confounding comparison."""

    request_sha256: str
    geometry_sha256: str
    site_id: str
    collection_unit_id: int
    taxon: str
    distance_unit: str
    speed_unit: str
    fall_speed_m_s: float
    diffusion_coefficient: float
    turbulence_parameter: float
    wind_speed_m_s: float
    profile_id: str
    distances_m: tuple[float, ...]
    original: tuple[float, ...]
    rescaled: tuple[float, ...]
    diffusion_wind_rescaled: tuple[float, ...]
    fall_over_wind_diffusion: float
    scale: float


def source_geometry_witness(repository: Path) -> GpmGeometryWitness:
    """Use pinned source geometry with an explicitly conditional parameter pair."""
    request_raw = (repository / REQUEST).read_bytes()
    geometry_raw = (repository / GEOMETRY).read_bytes()
    if (
        sha256(request_raw).hexdigest() != REQUEST_SHA256
        or sha256(geometry_raw).hexdigest() != GEOMETRY_SHA256
    ):
        raise ValueError("Pinned request or geometry identity differs")
    request = json.loads(request_raw)
    protocol = json.loads(geometry_raw)
    basin = request["regional"]["basin"]
    sample = request["regional"]["samples"][0]
    binding = [
        entry
        for entry in request["evidence"]
        if entry["evidence_id"] == basin["geometry_evidence_id"]
    ]
    if (
        len(binding) != 1
        or binding[0]["path"] != GEOMETRY.as_posix()
        or binding[0]["sha256"] != GEOMETRY_SHA256
        or sample["native_source"]["collection_unit_id"] != 39241
    ):
        raise ValueError("Pinned geometry or native owner binding differs")
    profiles = [
        row for row in protocol["profiles"] if row["id"] == "metadata_radius_wind_3"
    ]
    if (
        len(profiles) != 1
        or profiles[0]["radius_multiplier"] != 1
        or profiles[0]["wind_speed_m_s"] != 3
    ):
        raise ValueError("Declared wind geometry profile differs")
    taxon = next(row for row in request["parameters"] if row["taxon"] == "Betula")
    fall = float(taxon["fallspeed_m_s"])
    diffusion, turbulence, wind = (
        float(protocol["diffusion_coefficient"]),
        float(protocol["turbulence_parameter"]),
        float(profiles[0]["wind_speed_m_s"]),
    )
    diameter, cutoff = float(basin["diameter_m"]), float(protocol["regional_extent_m"])
    distances = (0.0, diameter / 2, cutoff)
    values = tuple(
        float(x)
        for x in np.asarray(gpm_values(distances, fall, diffusion, turbulence, wind))
    )
    alternative = tuple(
        float(x)
        for x in np.asarray(
            gpm_values(distances, fall * 2, diffusion, turbulence, wind * 2)
        )
    )
    diffusion_alternative = tuple(
        float(x)
        for x in np.asarray(
            gpm_values(distances, fall, diffusion / 2, turbulence, wind * 2)
        )
    )
    if not np.allclose(values, diffusion_alternative, rtol=2e-15, atol=0):
        raise ValueError("Represented diffusion and wind scaling differs")
    if not np.allclose(values, alternative, rtol=2e-15, atol=0):
        raise ValueError("Represented GPM scaling comparison differs")
    return GpmGeometryWitness(
        REQUEST_SHA256,
        GEOMETRY_SHA256,
        sample["site_id"],
        sample["native_source"]["collection_unit_id"],
        taxon["taxon"],
        "m",
        "m/s",
        fall,
        diffusion,
        turbulence,
        wind,
        "metadata_radius_wind_3",
        distances,
        values,
        alternative,
        diffusion_alternative,
        fall / (wind * diffusion),
        2.0,
    )
