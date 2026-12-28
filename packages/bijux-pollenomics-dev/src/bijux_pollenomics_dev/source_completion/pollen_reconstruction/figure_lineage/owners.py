"""Project selected marks from maintained source, comparison and release owners."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.inputs.point_age_source import validate_point_source
from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
)

from ...land_use import comparison as land_use
from ..bokesjon_pilot.taxa.native import audit_native_window
from ..local_operator_comparison import comparison as local_operator
from ..regional_comparison import retained as regional
from ..regional_comparison.workflow import REQUEST, REQUEST_SHA256
from .records import Record

LAND_USE = Path("reports/science/swedish-landscape-history/land-use-comparison")
REGIONAL = Path("reports/science/pollen-reconstruction/swedish-regional-comparison")
REGIONAL_SHA256 = "cc6662bb00d0cd5b01978c80d0455034af5d41ed9c3296c42d0d1936939d90b1"
_PUBLIC_ATTRIBUTION = (
    "Neotoma Paleoecology Database / European Pollen Database, Gaillard–Lemdahl / "
    "Trondman, Bökesjön dataset 54001. CC BY 4.0."
)


@dataclass(frozen=True)
class LocalSources:
    """Inputs for the existing private local-operator comparison purpose."""

    raw_root: Path
    normalized_root: Path
    policy: Path
    capture_receipt: Path
    trusted_capture_sha256: str
    public_responses: Path
    reviewer_records: Sequence[DecisionRecord] = ()
    reviewer_context: Mapping[str, str] | None = None
    verify_reviewer: DecisionVerifier | None = None


def _land_use_records(repository: Path, peers: Path) -> list[Record]:
    result = land_use.build(repository)
    pair = result["pollen_only_pair"]
    files = {
        "comparison.json": json.dumps(result, indent=2, sort_keys=True) + "\n",
        "pollen-pairs.csv": land_use.render_csv(pair["pairs"]),
        "pollen-pairs.svg": land_use.render_svg(pair["pairs"]),
    }
    digests = {}
    for name, rendered in files.items():
        expected = rendered.encode()
        if read_regular_file(peers / name, max_bytes=8 * 1024 * 1024) != expected:
            raise ValueError(f"LandClim peer differs from source replay: {name}")
        digests[name] = sha256(expected).hexdigest()
    windows = (tuple(pair["younger_window_bp"]), tuple(pair["older_window_bp"]))
    rows = {
        (row["grid_id"], row["younger_bp"], row["older_bp"]): row
        for row in result["rows"]
    }
    records: list[Record] = []
    for index, row in enumerate(pair["pairs"], start=1):
        grid = row["grid_id"]
        inputs = [rows[(grid, *window)] for window in windows]
        records.append(
            Record(
                f"landclim-ol-{grid}",
                "published-grid",
                f"Grid {grid} open-land change",
                "represented",
                str(row["change_pp"]),
                "percentage_points",
                "Published modeled open land, younger minus older. Original contributing pollen samples are unresolved at the publisher cell boundary.",
                {
                    "provider": "LandClim II, PANGAEA 937075",
                    "product": LAND_USE.as_posix(),
                    "peers_sha256": digests,
                    "csv_data_row": index,
                    "svg_mark_ordinal": index,
                    "source_cells": [
                        {
                            "window_bp1950": list(window),
                            "locator": cell["pollen_mean_source_locator"],
                            "open_land_percent": cell["modeled_OL_percent"],
                            "quality": cell["pollen_quality"],
                        }
                        for cell, window in zip(inputs, windows, strict=True)
                    ],
                },
            )
        )
    for row in result["rows"]:
        if row["pollen_status"] != "invalid":
            continue
        grid, younger, older = row["grid_id"], row["younger_bp"], row["older_bp"]
        records.append(
            Record(
                f"landclim-ol-{grid}-{younger}-{older}",
                "published-grid",
                f"Grid {grid} open land, {younger}–{older} BP",
                "refused",
                None,
                "percent_cover",
                row["pollen_reason"],
                {
                    "window_bp1950": [younger, older],
                    "source_cell": row["pollen_mean_source_locator"],
                    "product": LAND_USE.as_posix(),
                    "peers_sha256": digests,
                },
            )
        )
    records.append(
        Record(
            "landclim-kk10-hyde-match",
            "published-grid",
            "Matched KK10/HYDE contrast",
            "unavailable",
            None,
            "percentage_points",
            result["source_ancestry"],
            {
                "peers_sha256": digests,
                "candidate_grids": len(pair["grid_ids"]),
                "matched_grids": pair["matched_source_grid_ids"],
                "withheld": result["validation_design"]["status"],
            },
        )
    )
    return records


def _boke_records(repository: Path) -> list[Record]:
    report = regional.verify_retained(
        repository, repository / REGIONAL, expected_report_sha256=REGIONAL_SHA256
    )
    request_bytes = read_regular_file(repository / REQUEST, max_bytes=1024 * 1024)
    if sha256(request_bytes).hexdigest() != REQUEST_SHA256:
        raise ValueError("Bökesjön source request changed during lineage read")
    request: dict[str, Any] = json.loads(request_bytes)
    validate_point_source(request, repository)
    sample = request["regional"]["samples"][0]
    source = sample["native_source"]
    ref = next(
        row
        for row in request["evidence"]
        if row["evidence_id"] == sample["raw_evidence_id"]
    )
    raw = read_regular_file(repository / ref["path"], max_bytes=32 * 1024 * 1024)
    if sha256(raw).hexdigest() != ref["sha256"]:
        raise ValueError("Bökesjön native source changed during lineage read")
    window = next(
        row
        for row in request["temporal_matching"]["bins"]
        if row["bin_id"] == sample["bin_id"]
    )
    endpoints = (int(window["younger_bp"]), int(window["older_bp"]))
    decoded: dict[str, Any] = json.loads(raw)
    native = audit_native_window(
        decoded,
        dataset_id=source["dataset_id"],
        collection_unit_id=source["collection_unit_id"],
        chronology_id=source["chronology_id"],
        window=endpoints,
    )
    if (
        set(native["selected_sample_ids"]) != set(source["sample_ids"])
        or native["window_native_pollen_N"] != source["full_pollen_nisp"]
    ):
        raise ValueError(
            "Native lineage owner cohort or pollen sum differs from request"
        )
    identity = {
        "attribution": _PUBLIC_ATTRIBUTION,
        "source": ref["path"],
        "source_sha256": ref["sha256"],
        "dataset": source["dataset_id"],
        "site": sample["site_id"],
        "collection_unit": source["collection_unit_id"],
        "chronology": source["chronology_id"],
        "window_bp1950": list(endpoints),
        "age_basis": sample["age_type"],
        "age_points_bp1950": sample["age_points_bp"],
        "age_bounds": sample["age_bounds_status"],
        "physical_sample_ids": source["sample_ids"],
        "literal_full_pollen_nisp": source["full_pollen_nisp"],
        "request": REQUEST.as_posix(),
        "request_sha256": REQUEST_SHA256,
    }
    axes = {(row["taxon_id"], row["native_label"]): row for row in native["taxon_axis"]}
    records: list[Record] = []
    for index, (taxon, taxon_id) in enumerate(
        zip(request["taxa"], source["taxon_ids"], strict=True)
    ):
        axis = axes[(taxon_id, taxon)]
        expected = sample["counts"][index]
        if axis["aggregate_all_owner_count"] != expected:
            raise ValueError(
                "Native lineage taxon cells do not reproduce the request count"
            )
        sample_cells = [
            {key: cell[key] for key in ("sample_id", "state", "count")}
            for cell in axis["cells"]
        ]
        taxon_lineage = {**identity, "taxon_id": taxon_id, "sample_cells": sample_cells}
        records.extend(
            (
                Record(
                    f"boke-54001-0-100-pollen-{taxon_id}",
                    "native-pollen",
                    f"Bökesjön {taxon} reported pollen",
                    "represented",
                    str(expected),
                    "literal_nisp",
                    "Literal reported pollen from both point-window owners. Neither measured vegetation nor an absence rule.",
                    taxon_lineage,
                ),
                Record(
                    f"boke-54001-0-100-reveals-{taxon_id}",
                    "regional-reveals",
                    f"Bökesjön conditional REVEALS {taxon}",
                    "conditional",
                    str(report["case"]["current_percent"][index]),
                    "percent_cover",
                    "Conditional point ages and three-taxon support with the retained assumed disk and PPE. No regional field validation or approved historical estimate.",
                    {
                        **taxon_lineage,
                        "retained_comparison_sha256": REGIONAL_SHA256,
                        "product_manifest_sha256": report[
                            "current_product_manifest_sha256"
                        ],
                        "parameter": request["parameters"][index],
                        "basin": report["basin"],
                        "configuration": report["method_configuration"],
                    },
                ),
            )
        )
    records.append(
        Record(
            "boke-54001-0-100-reveals-age-support",
            "regional-reveals",
            "Bökesjön interval-qualified cover",
            "unavailable",
            None,
            "percent_cover",
            "Calibrated points are reported but owner age bounds and a joint chronology law are unavailable.",
            identity,
        )
    )
    records.extend(_avena_lead(decoded, native, identity))
    return records


def _avena_lead(
    raw: dict[str, Any], recent: dict[str, Any], source: dict[str, Any]
) -> list[Record]:
    older = audit_native_window(
        raw,
        dataset_id=source["dataset"],
        collection_unit_id=source["collection_unit"],
        chronology_id=source["chronology"],
        window=(700, 1000),
    )
    identity = {
        key: source[key]
        for key in (
            "attribution",
            "source",
            "source_sha256",
            "dataset",
            "site",
            "collection_unit",
            "chronology",
            "age_basis",
        )
    }
    records: list[Record] = []
    for native in (recent, older):
        axis = next(
            row
            for row in native["taxon_axis"]
            if (row["taxon_id"], row["native_label"]) == (414, "Avena-type")
        )
        selected = {
            entry["sample_id"]: entry["selected_age_matches"][0]["age"]
            for entry in native["age_accounting"]
            if entry["disposition"] == "in_window"
        }
        for cell in axis["cells"]:
            sample_id, value = cell["sample_id"], cell["count"]
            records.append(
                Record(
                    f"boke-54001-pollen-414-sample-{sample_id}",
                    "native-pollen",
                    f"Bökesjön Avena-type screening lead, sample {sample_id}",
                    "represented" if value is not None else "unavailable",
                    str(value) if value is not None else None,
                    "literal_nisp",
                    "Dataset-level occurrence supports screening the named source concept. Blank owner cells remain unreported; these point ages do not establish cereal cover or cultivation.",
                    {
                        **identity,
                        "taxon_id": 414,
                        "native_label": axis["native_label"],
                        "dataset_reported_cells": axis["dataset_reported_cell_count"],
                        "window_bp1950": native["window"],
                        "sample_id": sample_id,
                        "native_cell_status": cell["state"],
                        "selected_point_age_bp1950": selected[sample_id],
                    },
                )
            )
    return records


def _local_records(repository: Path, sources: LocalSources) -> list[Record]:
    study = local_operator.build(
        repository,
        raw_root=sources.raw_root,
        normalized_root=sources.normalized_root,
        policy=sources.policy,
        capture_receipt=sources.capture_receipt,
        trusted_capture_sha256=sources.trusted_capture_sha256,
        public_responses=sources.public_responses,
        reviewer_records=sources.reviewer_records,
        reviewer_context=sources.reviewer_context,
        verify_reviewer=sources.verify_reviewer,
    )
    lineage = {
        "scope": "Private audit of the existing local-operator comparison purpose; attribution required.",
        "source_authority": study["source_authority"],
        "source_rosters": study["source_rosters"],
        "source_revision": study["repository_head"],
        "owner_sha256": study["owner_sha256"],
        "protocol_sha256": study["protocol_sha256"],
        "source_reports": study["source"],
    }
    records: list[Record] = []
    for name, row in study["cases"].items():
        outcome = row["maintained"]
        for index, taxon in enumerate(study["target"]["taxa"]):
            value = outcome["signed"][index]
            records.append(
                Record(
                    f"boke-love-{name.replace('_', '-')}-{taxon.lower()}",
                    "conditional-love",
                    f"Bökesjön {taxon}, background ratio {row['ratio']}",
                    "conditional" if outcome["feasible"] else "refused",
                    str(value) if outcome["feasible"] else None,
                    "cover_fraction",
                    "Private conditional inversion. The signed solution lies outside the composition simplex and does not provide an ecological mark."
                    if not outcome["feasible"]
                    else "Private conditional inversion under the retained historical point-only selections and background assumption.",
                    {
                        **lineage,
                        "factor_ratio": row["ratio"],
                        "signed_solution": str(value),
                        "case": name,
                        "taxon": taxon,
                    },
                )
            )
    return records


def collect(
    repository: Path, land_use_peers: Path, local_sources: LocalSources | None
) -> list[Record]:
    """Resolve each mark independently from the retained scientific owner."""
    records = _land_use_records(repository, land_use_peers) + _boke_records(repository)
    if local_sources is not None:
        records.extend(_local_records(repository, local_sources))
    else:
        records.append(
            Record(
                "boke-love-private-authority",
                "conditional-love",
                "Bökesjön local operator",
                "unavailable",
                None,
                "cover_fraction",
                "The private comparison authority was not supplied; no local values or owners were materialized.",
                {},
            )
        )
    return records
