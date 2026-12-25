"""Distinguish shared native assay identities from missing chronology evidence."""

from __future__ import annotations

from dataclasses import dataclass
import json
import math
from typing import Any


@dataclass(frozen=True)
class Control:
    """A chronology-owned control with native dating-assay fields."""

    control_id: int
    geochron_id: int | None
    laboratory: str | None
    depth: float | int | None
    thickness: float | int | None
    age: float | int | None
    dating_type: str | None
    material: str | None
    native_payload: str


def read_controls(rows: list[dict[str, Any]]) -> tuple[Control, ...]:
    """Read native controls without filling absent laboratory identities."""
    result = []
    controls: set[int] = set()
    assays: set[int] = set()
    for row in rows:
        cid = row.get("chroncontrolid")
        if type(cid) is not int or cid <= 0 or cid in controls:
            raise ValueError("Distinct positive chronology-control identities required")
        controls.add(cid)
        raw = row.get("geochron")
        if raw is None:
            raw = {}
        if not isinstance(raw, dict):
            raise ValueError("Invalid native dating record")
        gid = raw.get("geochronid")
        if gid is not None:
            if type(gid) is not int or gid <= 0 or gid in assays:
                raise ValueError("Distinct positive native assay identities required")
            assays.add(gid)
        laboratory = raw.get("labnumber")
        if laboratory is not None and (
            not isinstance(laboratory, str) or not laboratory.strip()
        ):
            raise ValueError("Invalid laboratory identifier")
        for value in (row.get("depth"), row.get("thickness"), raw.get("geochronage")):
            if value is not None and (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError("Native depth, thickness or age is not finite numeric")
        for field in ("geochrontype", "geochronmaterialdated"):
            if raw.get(field) is not None and not isinstance(raw[field], str):
                raise ValueError("Native dating type or material is not text")
        result.append(
            Control(
                cid,
                gid,
                laboratory,
                row.get("depth"),
                row.get("thickness"),
                raw.get("geochronage"),
                raw.get("geochrontype"),
                raw.get("geochronmaterialdated"),
                json.dumps(
                    raw,
                    sort_keys=True,
                    separators=(",", ":"),
                    ensure_ascii=False,
                    allow_nan=False,
                ),
            )
        )
    return tuple(result)


def pair_controls(
    first: tuple[Control, ...], second: tuple[Control, ...]
) -> dict[str, Any]:
    """Identify exact shared assay IDs and retain unresolved source fields."""
    a = {item.geochron_id: item for item in first if item.geochron_id is not None}
    b = {item.geochron_id: item for item in second if item.geochron_id is not None}
    if len(a) != sum(item.geochron_id is not None for item in first) or len(b) != sum(
        item.geochron_id is not None for item in second
    ):
        raise ValueError("Duplicate native assay in a chronology")
    shared = []
    for identifier in sorted(a.keys() & b.keys()):
        x, y = a[identifier], b[identifier]
        if x.native_payload != y.native_payload or x.depth != y.depth:
            raise ValueError("Conflicting native assay identity or source depth")
        native = json.loads(x.native_payload)
        shared.append(
            {
                "geochron_id": identifier,
                "laboratory": x.laboratory,
                "dated_material": x.material,
                "dating_type": x.dating_type,
                "reservoir_field": native.get("reservoir"),
                "delta13c_field": native.get("delta13c"),
                "other_corrections_and_splits": "unresolved",
                "native_assay_payload": "same",
                "assay_qualification": "documented"
                if x.laboratory and x.age is not None and x.dating_type
                else "unresolved_missing_assay_fields",
                "control_depth": "same" if x.depth is not None else "both_missing",
                "thickness": (
                    "both_missing"
                    if x.thickness is None and y.thickness is None
                    else "same"
                    if x.thickness == y.thickness
                    else "different_or_missing"
                ),
            }
        )
    candidate_labs = [
        {
            "laboratory": x.laboratory,
            "first_geochron_id": x.geochron_id,
            "second_geochron_id": y.geochron_id,
            "status": "same_lab_label_identity_unresolved",
        }
        for x in first
        for y in second
        if x.laboratory
        and x.laboratory == y.laboratory
        and (
            x.geochron_id is None
            or y.geochron_id is None
            or x.geochron_id != y.geochron_id
        )
    ]
    return {
        "first_control_count": len(first),
        "second_control_count": len(second),
        "first_unidentified_assay_count": sum(
            item.geochron_id is None for item in first
        ),
        "second_unidentified_assay_count": sum(
            item.geochron_id is None for item in second
        ),
        "shared_assays": shared,
        "candidate_lab_links": candidate_labs,
        "relationship": (
            "shared_source_assay"
            if any(item["assay_qualification"] == "documented" for item in shared)
            else "possible_shared_lab_label"
            if candidate_labs
            else "unresolved_no_shared_assay_witness"
        ),
        "complete_overlap": "unresolved",
    }


def distinct_documented_assays(
    controls: tuple[Control, ...],
) -> tuple[Control, Control]:
    """Select two different documented assays without asserting sample independence."""
    for index, first in enumerate(controls):
        for second in controls[index + 1 :]:
            if (
                first.geochron_id is not None
                and second.geochron_id is not None
                and first.geochron_id != second.geochron_id
                and first.laboratory
                and second.laboratory
                and first.laboratory != second.laboratory
                and first.dating_type == second.dating_type == "Carbon-14"
                and first.age is not None
                and second.age is not None
                and first.age != second.age
                and first.depth is not None
                and second.depth is not None
                and first.depth != second.depth
                and first.material
                and second.material
            ):
                return first, second
    raise ValueError("No two separately documented assay records")
