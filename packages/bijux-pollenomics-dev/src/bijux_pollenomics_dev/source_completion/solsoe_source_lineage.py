"""Trace the Danish Solsø pollen cohort into two published source generations."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
from collections.abc import Callable
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import tempfile
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.api import (
    inspect_neotoma_lra_pollen_screen,
)
from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics.collection.intake.workbooks import read_xlsx_sheet_rows
from bijux_pollenomics.collection.sources.landclim.study_inventory import (
    read_landclim_study_inventory,
    require_landclim_site_radius_metres,
)

from .nordic_direct_pollen import (
    _neotoma_candidates,
    _read_rows,
    _sha,
    _site_coordinate,
)
from .solsoe_local_ledger import build_rows

LANDCLIM_I = Path("data/landclim/raw/landclim_i_land_cover_types.xlsx")
LANDCLIM_II = Path("data/landclim/raw/landclim_ii_site_metadata.xlsx")
RELATIONAL = Path("data/neotoma/relational")
RAW = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads")
COHORT = Path("docs/report/regions/nordic/direct-pollen/cohort.csv")
DIRECT_MANIFEST = Path("docs/report/regions/nordic/direct-pollen/manifest.json")
SITE_ID = "neotoma:site:3432"
FROZEN_SCREEN_SHA256 = (
    "8f455c330e0b5be663eef1c6595ac32b168e9508517d8225f294460ad21c8480"
)
CURRENT_SCREEN_SHA256 = (
    "67645e9c79c7ae03abfdc3139225cba71950eb7e2f3f966f9bb646116b8b1378"
)
FROZEN_SCREEN = Path("docs/report/source-relations/neotoma/pollen-screen/report.json")


def require_frozen_screen_correspondence(
    current: dict[str, Any], historical_path: Path, expected_sha256: str
) -> None:
    """Verify this exact diagnostic extension preserves the frozen cohort."""

    def canonical(value: object) -> bytes:
        return json.dumps(
            value, sort_keys=True, separators=(",", ":"), allow_nan=False
        ).encode()

    if (
        expected_sha256 != FROZEN_SCREEN_SHA256
        or hashlib.sha256(canonical(current)).hexdigest() != CURRENT_SCREEN_SHA256
    ):
        raise ValueError("Solsø current pollen screen identity differs")
    if (
        historical_path.is_symlink()
        or not historical_path.is_file()
        or historical_path.stat().st_size > 16 * 1024**2
    ):
        raise ValueError("Solsø frozen pollen screen unavailable")
    historical = json.loads(historical_path.read_bytes())
    if hashlib.sha256(canonical(historical)).hexdigest() != FROZEN_SCREEN_SHA256:
        raise ValueError("Solsø frozen pollen screen identity differs")
    decisions = current.get("sample_decisions")
    if (
        not isinstance(current.get("source_chronology_quality"), dict)
        or not isinstance(decisions, list)
        or any(
            not isinstance(row, dict) or not isinstance(row.get("source_quality"), dict)
            for row in decisions
        )
    ):
        raise ValueError("Solsø diagnostic screen shape differs")
    projected = {
        key: value
        for key, value in current.items()
        if key != "source_chronology_quality"
    }
    projected["sample_decisions"] = [
        {key: value for key, value in row.items() if key != "source_quality"}
        for row in decisions
    ]
    if canonical(projected) != canonical(historical):
        raise ValueError("Solsø diagnostic screen projection differs")


def _required(row: dict[str, str | None], field: str) -> str:
    value = row.get(field)
    if not value:
        raise ValueError(f"LandClim II Solsø {field} is missing")
    return value


def _surface_rows(
    root: Path, manifest: dict[str, Any], hashes: dict[str, str], surface: str
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for part in manifest["surfaces"][surface]["parts"]:
        path = root / part["path"]
        digest = hashes.get(part["path"])
        if digest is None:
            digest = _sha(path)
        if digest != part["sha256"]:
            raise ValueError(f"Neotoma surface identity changed: {part['path']}")
        rows = _read_rows(path)
        if len(rows) != part["row_count"]:
            raise ValueError(f"Neotoma surface row count changed: {part['path']}")
        result.extend(rows)
    return result


def _write_local_ledger(
    repository: Path,
    destination: Path,
    samples: list[dict[str, Any]],
    claims: dict[str, list[dict[str, Any]]],
    selected: set[str],
    datasets: dict[str, dict[str, Any]],
    collections: dict[str, dict[str, Any]],
    chosen_claims: dict[str, str],
    profile: dict[str, Any],
    relational_root: Path,
    manifest: dict[str, Any],
    hashes: dict[str, str],
) -> None:
    """Write restricted local derivation, never an LRA admission or source release."""
    artifact_root = (repository / "artifacts").resolve(strict=True)
    parent = destination.parent.resolve(strict=True)
    if not parent.is_relative_to(artifact_root) or destination.name in {"", ".", ".."}:
        raise ValueError("Solsø local ledger must be inside repository artifacts")
    lineage = repository / "docs/report/countries/denmark/solsoe-source-lineage"
    age_path = lineage / "pangaea-epd-age-join/report.json"
    pollen_path = lineage / "pangaea-pollen-profile/report.json"
    primary_samples = lineage / "pangaea-pollen-profile/samples.csv"
    expected = {
        age_path: "5039c9ff04263799f5b1e95c2027cdba710203c561220d9bfbea884bf6d52f49",
        pollen_path: "e71e6ef7fb52afd2abf5540d1a003d4008e9520e58a39980296cba88d1003c2b",
        primary_samples: "a4f41777c1b4cbe104aaa7fb78355b9d7ad249bb81b4ace401eb07e9cceef010",
    }
    if any(_sha(path) != digest for path, digest in expected.items()):
        raise ValueError("Solsø retained source lineage identity differs")
    age_join = json.loads(age_path.read_bytes())
    if (
        age_join["neotoma_source"]["relational_manifest_sha256"]
        != hashes["manifest.json"]
        or age_join["core_depth_matches"] != {"SOLSOE81": 66, "SOLSOE83": 26}
        or age_join["published_negative_younger_bound_sample_ids"]
        != ["neotoma:sample:352996"]
    ):
        raise ValueError("Solsø retained age lineage differs")
    rows = build_rows(
        samples,
        [claim for values in claims.values() for claim in values],
        _surface_rows(relational_root, manifest, hashes, "observations"),
        selected,
        {
            key: collections[row["collection_unit_id"]]["source_payload"]["handle"]
            for key, row in datasets.items()
        },
        chosen_claims,
    )
    if Counter(row["core"] for row in rows) != {
        "SOLSOE81": 66,
        "SOLSOE83": 26,
    } or Counter(row["core"] for row in rows if row["selected"]) != {
        "SOLSOE81": 65,
        "SOLSOE83": 26,
    }:
        raise ValueError("Solsø local core denominators differ")
    refused = [row for row in rows if not row["selected"]]
    if len(refused) != 1 or (
        refused[0]["sample_id"],
        refused[0]["younger_bp"],
        refused[0]["age_reason"],
        refused[0]["bin_id"],
    ) != ("neotoma:sample:352996", -41, "negative_bp", None):
        raise ValueError("Solsø local age refusal differs")
    selected_rows = [row for row in rows if row["selected"]]
    if (
        len({row["bin_id"] for row in selected_rows}) != 24
        or sum(row["reported_pollen_grains"] for row in selected_rows) != 129768
        or sum(row["panel_grains"] for row in selected_rows) != 38295
    ):
        raise ValueError("Solsø local pollen denominators differ")
    for bin_id, cell in profile["bins"].items():
        members = [row for row in selected_rows if str(row["bin_id"]) == bin_id]
        if (
            sum(row["reported_pollen_grains"] for row in members)
            != cell["all_pollen_nisp"]
            or sum(row["panel_grains"] for row in members) != cell["closed_nisp"]
        ):
            raise ValueError("Solsø local bin differs from held-out reader")
    with primary_samples.open(newline="", encoding="utf-8") as stream:
        primary = {row["neotoma_sample_id"]: row for row in csv.DictReader(stream)}
    core81 = [row for row in rows if row["core"] == "SOLSOE81"]
    if len(primary) != 66 or any(
        row["sample_id"] not in primary
        or str(row["depth_source_units"]) != primary[row["sample_id"]]["depth_cm"]
        or row["reported_pollen_grains"]
        > int(primary[row["sample_id"]]["source_count_sum"])
        for row in core81
    ):
        raise ValueError("Solsø local rows differ from retained primary count lineage")
    payload = {
        "scope": "local observed-pollen source analysis; no redistribution or LRA admission",
        "historical_79_selection": "unresolved",
        "lra_admitted_samples": 0,
        "lineage_sha256": {
            str(path.relative_to(repository)): value for path, value in expected.items()
        },
        "rows": rows,
    }
    target = parent / destination.name
    fd, staged_name = tempfile.mkstemp(prefix=".solsoe-ledger-", dir=parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(payload, stream, ensure_ascii=False, indent=2, allow_nan=False)
            stream.write("\n")
        os.link(staged_name, target)
    finally:
        os.unlink(staged_name)


def _finish_publication(
    output: Path, report: dict[str, Any], write_ledger: Callable[[], None] | None
) -> None:
    """Publish the private ledger only after the owner report is complete."""
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    if write_ledger is not None:
        write_ledger()


def publish(
    repository: Path, output: Path, *, local_ledger: Path | None = None
) -> dict[str, Any]:
    """Retain source-owned area, core and age differences without LRA admission."""
    repository = repository.resolve()
    if (
        local_ledger is not None
        and local_ledger.resolve() == (output / "report.json").resolve()
    ):
        raise ValueError("Solsø local ledger and owner report must be distinct")
    i_path = repository / LANDCLIM_I
    raw_landclim = repository / LANDCLIM_I.parent
    predecessor = repository / "data/landclim/provenance/landclim-raw-predecessor.json"
    if predecessor.is_file() and _sha(raw_landclim / "landclim_sources.json") != _sha(
        predecessor
    ):
        inventory = read_landclim_study_inventory(
            raw_landclim, predecessor_receipt=predecessor
        )
    else:
        inventory = read_landclim_study_inventory(raw_landclim)
    require_landclim_site_radius_metres(repository / LANDCLIM_I.parent)
    ii_records = [
        record
        for record in inventory.records
        if any(
            value.column == "csvfilename" and value.raw == "Solsoe"
            for value in record.values
        )
    ]
    if len(ii_records) != 1:
        raise ValueError("LandClim II Solsø sequence identity changed")
    ii_record = ii_records[0]
    ii = {value.column: value.raw for value in ii_record.values}
    if (
        ii["SiteName"] != "Solsø"
        or ii["Country"] != "Denmark"
        or ii["siteType"] != "lake"
    ):
        raise ValueError("LandClim II Solsø metadata changed")
    i_rows = read_xlsx_sheet_rows(i_path, "SiteData")
    i_records = [
        (number, row)
        for number, row in enumerate(i_rows, start=1)
        if number > 2 and len(row) > 6 and row[1] == "Solsø"
    ]
    if len(i_records) != 1 or i_records[0][1][0] != "DK":
        raise ValueError("LandClim I Solsø site identity changed")
    i_number, i_row = i_records[0]
    if i_rows[0][6] != "Area of site (ha) (*Actual size)":
        raise ValueError("LandClim I area unit changed")

    direct_manifest_path, cohort_path = (
        repository / DIRECT_MANIFEST,
        repository / COHORT,
    )
    direct_manifest = json.loads(direct_manifest_path.read_text(encoding="utf-8"))
    if _sha(cohort_path) != direct_manifest["cohort_sha256"]:
        raise ValueError("Nordic held-out cohort identity changed")
    with cohort_path.open(newline="", encoding="utf-8") as stream:
        danish_cohort = [
            row for row in csv.DictReader(stream) if row["country"] == "DK"
        ]
    if len(danish_cohort) != 1 or danish_cohort[0]["site_id"] != SITE_ID:
        raise ValueError("Danish held-out site identity changed")
    profiles, metadata, hashes, screen_hash, screen_denominators = _neotoma_candidates(
        repository / RELATIONAL, repository / RAW
    )
    identity = direct_manifest["input_identity"]
    if (
        hashes != identity["relational_file_sha256"]
        or screen_denominators != identity["source_screen_country_denominators"]
    ):
        raise ValueError("Nordic held-out source closure changed")
    if screen_hash != identity["pollen_screen_sha256"]:
        if screen_hash != CURRENT_SCREEN_SHA256:
            raise ValueError("Solsø current pollen screen identity differs")
        current = inspect_neotoma_lra_pollen_screen(
            raw_root=repository / RAW, normalized_root=repository / RELATIONAL
        ).as_dict()
        require_frozen_screen_correspondence(
            current, repository / FROZEN_SCREEN, identity["pollen_screen_sha256"]
        )
    selected_site = next(
        (site for site in metadata["DK"]["sites"] if site["site_id"] == SITE_ID),
        None,
    )
    if selected_site is None:
        raise ValueError("Solsø is absent from selected Danish source sites")
    selected_ids = set(selected_site["candidate_sample_ids"])
    if len(selected_ids) != int(danish_cohort[0]["candidate_samples"]):
        raise ValueError("Solsø selected sample count changed")

    relational_root = repository / RELATIONAL
    relational_manifest = json.loads(
        (relational_root / "manifest.json").read_text(encoding="utf-8")
    )
    site = next(
        row
        for row in _surface_rows(relational_root, relational_manifest, hashes, "sites")
        if row["site_id"] == SITE_ID
    )
    collections = {
        row["collection_unit_id"]: row
        for row in _surface_rows(
            relational_root, relational_manifest, hashes, "collection_units"
        )
        if row["site_id"] == SITE_ID
    }
    datasets = {
        row["dataset_id"]: row
        for row in _surface_rows(
            relational_root, relational_manifest, hashes, "datasets"
        )
        if row["site_id"] == SITE_ID
    }
    samples = [
        row
        for row in _surface_rows(
            relational_root, relational_manifest, hashes, "samples"
        )
        if row["site_id"] == SITE_ID
    ]
    if len(collections) != 2 or len(datasets) != 2 or len(samples) != 92:
        raise ValueError("Neotoma Solsø core or source-sample denominator changed")
    source_ids = {row["sample_id"] for row in samples}
    if not selected_ids <= source_ids or len(source_ids) != len(samples):
        raise ValueError("Selected Solsø samples do not belong to source cores")
    claims_by_sample: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for claim in _surface_rows(
        relational_root, relational_manifest, hashes, "age_claims"
    ):
        if claim["subject_type"] == "sample" and claim["subject_id"] in source_ids:
            claims_by_sample[claim["subject_id"]].append(claim)
    excluded_ids = sorted(source_ids - selected_ids)
    if len(excluded_ids) != 1:
        raise ValueError("Solsø age-screen refusal denominator changed")
    excluded_claims = claims_by_sample[excluded_ids[0]]
    if (
        len(excluded_claims) != 2
        or Counter(c["comparability_status"] for c in excluded_claims)
        != {"refused": 1, "context_only": 1}
        or next(c for c in excluded_claims if c["comparability_status"] == "refused")[
            "admission_reason"
        ]
        != "negative_bp"
    ):
        raise ValueError("Solsø excluded sample age reason changed")
    published_age_bounds = (
        int(_required(ii, "TopBP")),
        int(_required(ii, "BotBP")),
    )
    if published_age_bounds[0] > published_age_bounds[1]:
        raise ValueError("LandClim II Solsø age range is reversed")
    calibrated_claims = [
        claim
        for sample_id in source_ids
        for claim in claims_by_sample[sample_id]
        if claim["calibration_status"] == "calibrated"
    ]
    if (
        len(calibrated_claims) != len(samples)
        or {claim["subject_id"] for claim in calibrated_claims} != source_ids
        or any(claim["source_age_value"] is None for claim in calibrated_claims)
    ):
        raise ValueError("Solsø calibrated sample-age denominator changed")
    within_age_span = [
        claim
        for claim in calibrated_claims
        if published_age_bounds[0]
        <= claim["source_age_value"]
        <= published_age_bounds[1]
    ]
    outside_age_span = sorted(
        (
            {
                "sample_id": claim["subject_id"],
                "collection_unit_id": claim["collection_unit_id"],
                "calibrated_age_bp": claim["source_age_value"],
            }
            for claim in calibrated_claims
            if not (
                published_age_bounds[0]
                <= claim["source_age_value"]
                <= published_age_bounds[1]
            )
        ),
        key=lambda row: row["sample_id"],
    )
    cores: list[dict[str, Any]] = []
    for dataset_id, dataset in sorted(datasets.items()):
        collection_id = dataset["collection_unit_id"]
        collection = collections[collection_id]
        members = [row for row in samples if row["dataset_id"] == dataset_id]
        chosen = [row for row in members if row["sample_id"] in selected_ids]
        if not chosen or len(chosen) != len(members) - sum(
            row["sample_id"] in excluded_ids for row in members
        ):
            raise ValueError("Solsø per-core sample count does not close")
        age_types = Counter(
            claim["source_age_type"]
            for row in chosen
            for claim in claims_by_sample[row["sample_id"]]
            if claim["comparability_status"] == "comparable"
        )
        if (
            sum(age_types.values()) != len(chosen)
            or dict(age_types)
            != selected_site["dataset_details"][dataset_id]["sample_age_bases"]
        ):
            raise ValueError(
                "Solsø selected core age basis differs from held-out cohort"
            )
        cores.append(
            {
                "dataset_id": dataset_id,
                "collection_unit_id": collection_id,
                "handle": collection["source_payload"]["handle"],
                "collection_date": collection["source_payload"]["colldate"],
                "depositional_environment": collection["source_payload"][
                    "depositionalenvironment"
                ],
                "source_sample_count": len(members),
                "selected_sample_count": len(chosen),
                "selected_depth_range_source_unit_unstated": [
                    min(row["source_depth"] for row in chosen),
                    max(row["source_depth"] for row in chosen),
                ],
                "selected_comparable_age_types": dict(sorted(age_types.items())),
                "source_dois": dataset["source_payload"]["doi"],
                "source_hiatus_note": collection["source_payload"]["notes"],
            }
        )
    if sum(row["selected_sample_count"] for row in cores) != len(selected_ids):
        raise ValueError("Solsø selected core count does not close")
    center = _site_coordinate(site["source_payload"]["geography"])
    published_center = SiteCoordinate(
        latitude=float(_required(ii, "latdd")),
        longitude=float(_required(ii, "londd")),
    )
    radius_number = float(_required(ii, "siteradius"))
    report: dict[str, Any] = {
        "schema_version": "solsoe-source-lineage.v1",
        "site_id": SITE_ID,
        "landclim_i": {
            "source_locator": f"landclim_i_land_cover_types.xlsx#SiteData!{i_number}",
            "reported_site_area_ha": float(i_row[6]),
            "source_archive": i_row[2],
            "source_basin_type": i_row[7],
        },
        "landclim_ii": {
            "source_locator": ii_record.source_locator,
            "reported_site_radius_m": radius_number,
            "circle_area_from_site_radius_ha": round(
                math.pi * radius_number**2 / 10000, 6
            ),
            "reported_pollen_samples": int(_required(ii, "nPollenSamples")),
            "reported_time_windows": int(_required(ii, "nTWs")),
            "reported_age_range_bp": [
                *published_age_bounds,
            ],
            "reported_chronology_source": ii["chronologySource"],
            "reported_access_marker": ii["DataRestricted/NotRestriced"],
            "grid_id": int(_required(ii, "LCGRID_ID")),
        },
        "neotoma": {
            "site_geometry_type": json.loads(site["source_payload"]["geography"])[
                "type"
            ],
            "source_site_area_unit_unstated": site["source_payload"]["area"],
            "site_centroid_to_landclim_ii_km": round(
                distance_km(center, published_center), 6
            ),
            "source_sample_count": len(samples),
            "held_out_selected_sample_count": len(selected_ids),
            "calibrated_age_span_comparison": {
                "source_age_type": "Calibrated radiocarbon years BP",
                "source_calibrated_sample_count": len(calibrated_claims),
                "within_published_bounds_inclusive": len(within_age_span),
                "within_published_bounds_by_core": dict(
                    sorted(
                        Counter(
                            claim["collection_unit_id"] for claim in within_age_span
                        ).items()
                    )
                ),
                "outside_published_bounds": outside_age_span,
                "within_bounds_excess_over_published_sample_count": len(within_age_span)
                - int(_required(ii, "nPollenSamples")),
            },
            "cores": cores,
            "excluded_sample": {
                "sample_id": excluded_ids[0],
                "source_depth_unit_unstated": next(
                    row["source_depth"]
                    for row in samples
                    if row["sample_id"] == excluded_ids[0]
                ),
                "age_claims": [
                    {
                        "age_type": claim["source_age_type"],
                        "age": claim["source_age_value"],
                        "younger": claim["source_age_younger"],
                        "comparability_status": claim["comparability_status"],
                        "admission_reason": claim["admission_reason"],
                    }
                    for claim in sorted(
                        excluded_claims, key=lambda claim: claim["source_age_type"]
                    )
                ],
            },
        },
        "lra_admitted_samples": 0,
        "interpretation": "Published Solsø site metadata and Neotoma cores share a close site lineage. Applying the published 10–11659 BP age bounds to all 92 Neotoma calibrated sample ages retains 90, still 11 more than the published 79; this conditional screen cannot explain the denominator and does not identify the author chronology or input subset. The reported LandClim I area and circle-equivalent LandClim II site-radius area are not sample-age basin boundaries.",
        "inputs": [
            {"path": str(LANDCLIM_I), "sha256": _sha(i_path)},
            {"path": str(LANDCLIM_II), "sha256": inventory.workbook_sha256},
            {"path": str(COHORT), "sha256": _sha(cohort_path)},
            {"path": str(DIRECT_MANIFEST), "sha256": _sha(direct_manifest_path)},
            {
                "path": str(RELATIONAL / "manifest.json"),
                "sha256": hashes["manifest.json"],
            },
        ],
    }

    def write_ledger() -> None:
        assert local_ledger is not None
        _write_local_ledger(
            repository,
            local_ledger,
            samples,
            claims_by_sample,
            selected_ids,
            datasets,
            collections,
            metadata["DK"]["selected_age_claim_ids"],
            profiles["DK:neotoma:site:3432"],
            relational_root,
            relational_manifest,
            hashes,
        )

    _finish_publication(
        output, report, write_ledger if local_ledger is not None else None
    )
    return report


def main() -> None:
    """Run the CLI to trace the Danish Solsø pollen cohort into two published source generations."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--local-ledger", type=Path)
    args = parser.parse_args()
    report = publish(args.repository, args.output, local_ledger=args.local_ledger)
    print(json.dumps({"cores": len(report["neotoma"]["cores"])}))


if __name__ == "__main__":
    main()
