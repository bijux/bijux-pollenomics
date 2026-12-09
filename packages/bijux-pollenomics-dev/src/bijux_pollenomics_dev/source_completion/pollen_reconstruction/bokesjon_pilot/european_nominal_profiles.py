"""Evaluate separately sourced European nominal profiles on an explicit panel."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
from math import isfinite
from pathlib import Path
from typing import Any

from bijux_pollenomics_lra.dispersal.kernels import DispersalFactorK
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

from .sample_contributions import (
    PROTOCOL,
    PROTOCOL_SHA256,
    SOURCES,
    WINDOW,
    _pinned_bytes,
)
from .taxa.native import audit_native_window

EUROPE = Path(
    "data/validation/pollen-productivity/wieczorek-herzschuh-2020/continental-europe.csv"
)
EUROPE_SHA256 = "7b52416cf8caf7bc55eacfa55935836b9a9068cbc1567593e99a8458091c7db5"
REQUEST = Path(
    "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json"
)
REQUEST_SHA256 = "c5aea451438bda9f6dede0269fc1b03549702540cabeb6bc693908f2c791da8c"
OWNERS = [552419, 552422, 552421]


def select_profile(
    payload: bytes, version: str, taxa: list[str]
) -> list[dict[str, Any]]:
    """Select source-native nominal values from exactly one captured edition."""
    if len(payload) != 21504 or hashlib.sha256(payload).hexdigest() != EUROPE_SHA256:
        raise ValueError("European source identity differs")
    if version not in ("v1", "v2"):
        raise ValueError("European profile version must be v1 or v2")
    if not taxa or len(set(taxa)) != len(taxa):
        raise ValueError("Selected taxon names must be unique and nonempty")
    rows = list(csv.DictReader(io.StringIO(payload.decode("utf-8"), newline="")))
    result = []
    for name in taxa:
        matches = [
            r
            for r in rows
            if r["dataset_version"] == version
            and r["region"] == "Europe"
            and r["taxon"] == name
        ]
        if len(matches) != 1:
            raise ValueError("European profile taxon is missing or ambiguous")
        row = matches[0]
        if not row["rpp"] or not row["fall_speed_m_s"] or int(row["n_estimates"]) <= 0:
            raise ValueError("European profile taxon has missing nominal parameters")
        rpp, speed = float(row["rpp"]), float(row["fall_speed_m_s"])
        se = float(row["rpp_se"]) if row["rpp_se"] else None
        if (
            not isfinite(rpp)
            or not isfinite(speed)
            or rpp <= 0
            or speed <= 0
            or (se is not None and (not isfinite(se) or se < 0))
        ):
            raise ValueError("European profile values are outside their source domain")
        result.append(
            {
                "taxon": name,
                "version": version,
                "rpp": rpp,
                "fall_speed_m_s": speed,
                "reported_standard_error": se,
                "uncertainty_kind": "compiled_mean_standard_error",
                "source_row": row["source_row"],
                "source_sheet": row["sheet_name"],
            }
        )
    return result


def compare(repository: Path) -> dict[str, Any]:
    """Use retained BOKE counts and one declared geometry for nominal profiles."""
    root = repository.resolve()
    parameter_bytes = _pinned_bytes(root / EUROPE, 21504, EUROPE_SHA256)
    protocol_bytes = (root / PROTOCOL).read_bytes()
    if hashlib.sha256(protocol_bytes).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("Source selection protocol identity differs")
    protocol = json.loads(protocol_bytes)
    filename, size, digest, dataset, unit, chronology = SOURCES["BOKE"]
    if protocol["window_cal_bp"] != list(WINDOW) or protocol["identities"]["BOKE"] != {
        "dataset_id": dataset,
        "site_id": 28872,
        "collection_unit_id": unit,
        "chronology_id": chronology,
    }:
        raise ValueError("Source selection identity differs")
    source = _pinned_bytes(
        root / "data/neotoma/raw/neotoma_pollen_dataset_downloads" / filename,
        size,
        digest,
    )
    native = audit_native_window(
        json.loads(source),
        dataset_id=dataset,
        collection_unit_id=unit,
        chronology_id=chronology,
        window=WINDOW,
    )
    if native["selected_sample_ids"] != OWNERS or native["unassignable_age_sample_ids"]:
        raise ValueError("Selected Bokesjon sample support differs")
    counts = []
    for name in ("Betula", "Quercus"):
        matches = [row for row in native["taxon_axis"] if row["native_label"] == name]
        if (
            len(matches) != 1
            or [cell["sample_id"] for cell in matches[0]["cells"]] != OWNERS
        ):
            raise ValueError("Native taxon or sample owner is missing or ambiguous")
        values = [cell["count"] for cell in matches[0]["cells"]]
        if any(type(value) is not int or value < 0 for value in values):
            raise ValueError("Native panel counts must be explicitly reported")
        counts.append(sum(values))
    request_bytes = (root / REQUEST).read_bytes()
    if hashlib.sha256(request_bytes).hexdigest() != REQUEST_SHA256:
        raise ValueError("Geometry request identity differs")
    request = json.loads(request_bytes)
    basin = request["regional"]["basin"]
    config = request["configuration"]["reveals"]
    if (
        basin["site_type"] != "lake"
        or basin["diameter_m"] != 160
        or config["distance_weighting"] != "gpm neutral"
        or config["region_cutoff_m"] != 100000
    ):
        raise ValueError("Declared REVEALS geometry differs")
    profiles = {}
    for version in ("v1", "v2"):
        rows = select_profile(parameter_bytes, version, ["Betula", "Quercus"])
        factors = [
            float(
                DispersalFactorK(
                    row["fall_speed_m_s"], "lake", 160, "gpm neutral", 100000
                )
            )
            for row in rows
        ]
        cover = reveals_cover(
            counts, [row["rpp"] for row in rows], factors, round_digits=None
        )
        profiles[version] = {
            "parameters": rows,
            "deposition_factors": factors,
            "betula_percent": float(cover[0]),
            "quercus_percent": float(cover[1]),
        }
    return {
        "source_sample_ids": OWNERS,
        "panel_counts": counts,
        "source_sha256": digest,
        "profile_sha256": EUROPE_SHA256,
        "geometry_request_sha256": REQUEST_SHA256,
        "profiles": profiles,
        "attribution": "Wieczorek and Herzschuh (2020), doi:10.5194/essd-12-3515-2020; PANGAEA 922661; CC BY 4.0. Neotoma Paleoecology Database, European Pollen Database and Marie-José Gaillard-Lemdahl; LANDCLIM chronology: Anna-Kari Trondman.",
        "scope": "Conditional Bokesjon regional two-taxon nominal REVEALS; retained point-age selection and declared geometry. Compiled mean SE is metadata, not a sampling SD or uncertainty law. No historical membership, terrestrial denominator, local calibration, full vegetation or scientific acceptance is established.",
    }


def main() -> None:
    """Print the source-bound nominal comparison."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(compare(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
