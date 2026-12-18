"""Bind supplied training compositions to verified joint-product rows."""

from __future__ import annotations

from dataclasses import dataclass, field
from fractions import Fraction
from pathlib import Path
from typing import Any

from ....lra.engine.errors import LRARefusal
from ....lra.uncertainty.contracts import JointLRAPlan, digest, parse_json
from ....lra.uncertainty.reading import read_joint_lra_ensemble
from ...contracts import SiteRecord, TrainingAdmission, canonical_json, manifest_sha256
from ...splits import assert_training_inputs
from .contracts import JointSpatialDraw, require


@dataclass(frozen=True)
class TrainingProductSelection:
    """Select a pinned v3 joint product and an ordered local ring for a group."""

    group_id: str
    product_directory: Path = field(repr=False, compare=False)
    manifest_sha256: str
    source_bin_id: str
    local_ring_id: str


def verified_training_components(
    draws: tuple[JointSpatialDraw, ...],
    selections: tuple[TrainingProductSelection, ...],
    *,
    site_records: tuple[SiteRecord, ...],
    admission: TrainingAdmission,
    temporal_support_id: str,
) -> dict[str, Any]:
    """Verify represented rows; the caller still owns source and time authority.

    The pinned product reader verifies the original plan, child requests and
    child values. No physical identity or scientific source authentication is
    inferred beyond the supplied site catalogue and pinned product digest.
    """
    require(
        type(selections) is tuple
        and all(type(x) is TrainingProductSelection for x in selections),
        "Exact training product selections required",
    )
    expected_groups = (
        tuple(group for group, _ in draws[0].compositions) if draws else ()
    )
    require(
        tuple(s.group_id for s in selections) == expected_groups,
        "One ordered product per training group required",
    )
    ownership = dict(admission.record_groups)
    records = {record.record_id: record for record in site_records}
    result: dict[str, Any] = {}
    for selection in selections:
        require(
            selection.source_bin_id == temporal_support_id,
            "Source bin must equal the target support identity",
        )
        try:
            product = read_joint_lra_ensemble(
                selection.product_directory,
                expected_manifest_sha256=selection.manifest_sha256,
            )
            manifest = product.manifest()
            require(
                manifest["schema_version"] == "lra-joint-product.v3",
                "Ordered product schema v3 required",
            )
            plan_bytes = (selection.product_directory / "plan.json").read_bytes()
            require(
                digest(plan_bytes) == manifest["files"]["plan.json"],
                "Product plan changed after validation",
            )
            plan = JointLRAPlan(plan_bytes.decode("utf-8"))
            require(
                plan.sha256 == manifest["plan_sha256"], "Product plan identity differs"
            )
            realized = {
                item["draw_id"]: item for item in plan.payload()["realizations"]
            }
            facts = []
            for draw in draws:
                closure = set(
                    assert_training_inputs(
                        admission.fold,
                        draw.input_ids,
                        dict(draw.input_lineage),
                        admitted_external_ids=draw.admitted_external_ids,
                        training_admission=admission,
                    )
                )
                matches = [
                    row
                    for row in manifest["rows"]
                    if row["draw_id"] == draw.draw_id
                    and row["bin_id"] == selection.source_bin_id
                ]
                require(
                    len(matches) == 1 and matches[0]["status"] == "success",
                    "Exactly one successful source row required",
                )
                row = matches[0]
                require(
                    Fraction(row["mass"]["numerator"], row["mass"]["denominator"])
                    == draw.mass,
                    "Source and spatial draw masses differ",
                )
                request_path = row["child"] + "/request.json"
                request_bytes = (
                    selection.product_directory / request_path
                ).read_bytes()
                require(
                    digest(request_bytes) == manifest["files"][request_path],
                    "Product child request changed after validation",
                )
                request = parse_json(request_bytes)
                sample = request["local"]["samples"]
                require(len(sample) == 1, "One selected local sample required")
                sample = sample[0]
                require(
                    sample["sample_id"] in records
                    and ownership.get(sample["sample_id"]) == selection.group_id
                    and sample["site_id"] == records[sample["sample_id"]].site_id,
                    "Product sample and admitted group/site differ",
                )
                for role in ("local", "regional"):
                    role_samples = request[role]["samples"]
                    require(
                        len(role_samples) == 1, "One source sample per role required"
                    )
                    source = role_samples[0]
                    source_id = source["sample_id"]
                    require(
                        source_id in records
                        and source_id in closure
                        and ownership.get(source_id) in admission.admitted_group_ids
                        and source["site_id"] == records[source_id].site_id,
                        "Product source is outside admitted training ancestry",
                    )
                selected = [
                    (coordinate["taxon"], value)
                    for coordinate, value in zip(
                        row["coordinates"], row["values"], strict=True
                    )
                    if coordinate["role"] == "local"
                    and coordinate.get("ring_id") == selection.local_ring_id
                ]
                require(
                    tuple(taxon for taxon, _ in selected) == draw.forward.taxa,
                    "Product local ring/taxon axis differs",
                )
                require(
                    canonical_json(selected)
                    == canonical_json(dict(draw.compositions)[selection.group_id]),
                    "Product cover and spatial training composition differ",
                )
                realization = realized[draw.draw_id]
                require(
                    tuple(
                        realization["ppe_by_taxon"][taxon]
                        for taxon in draw.forward.taxa
                    )
                    == draw.forward.ppe,
                    "Product and effective forward PPE differ",
                )
                facts.append(
                    {
                        "draw_id": draw.draw_id,
                        "source_row_id": row["row_id"],
                        "child_scientific_content_sha256": row[
                            "child_scientific_content_sha256"
                        ],
                        "selected_sample_ids": {
                            role: request[role]["samples"][0]["sample_id"]
                            for role in ("local", "regional")
                        },
                        "counts_sha256": manifest_sha256(
                            {
                                role: request[role]["samples"][0]["counts"]
                                for role in ("local", "regional")
                            }
                        ),
                        "chronology_sha256": manifest_sha256(
                            realization["ages_by_sample_id"]
                        ),
                        "ppe_sha256": manifest_sha256(realization["ppe_by_taxon"]),
                    }
                )
            result[selection.group_id] = {
                "manifest_sha256": selection.manifest_sha256,
                "source_bin_id": selection.source_bin_id,
                "local_ring_id": selection.local_ring_id,
                "draws": facts,
            }
        except (
            LRARefusal,
            OSError,
            KeyError,
            TypeError,
            ValueError,
            UnicodeError,
        ) as exc:
            raise LRARefusal(
                "invalid_spatial_source_evidence",
                "Joint training product or its selected binding was refused",
            ) from exc
    return result
