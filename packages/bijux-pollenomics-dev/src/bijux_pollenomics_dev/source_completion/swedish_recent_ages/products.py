"""Format private recent-age evidence after the caller's source-use checks."""

from __future__ import annotations

import csv
from fractions import Fraction
from io import StringIO
import math
from typing import Any, cast
from xml.etree import ElementTree as ET

from bijux_pollenomics.collection.sources.neotoma.relational.chronology import (
    finite_number,
)

_FIELDS = (
    "site_id",
    "collection_unit_id",
    "dataset_id",
    "sample_id",
    "screen_status",
    "site_loss",
    "screen_reason_codes",
    "transfer_role",
    "claim_id",
    "chronology_id",
    "route",
    "point_bp",
    "younger_bp",
    "younger_bound_status",
    "older_bp",
    "older_bound_status",
    "point_window",
    "interval_support",
    "crossed_boundaries_bp",
    "collection_year_relation",
    "source_use_status",
    "scientific_admission",
)


def _text(value: object) -> str:
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError("A nonempty source text field is required")
    if value[0] in "=+-@" or any(ord(character) < 32 for character in value):
        raise ValueError("Unsafe spreadsheet text is refused")
    return value


def _number(value: object) -> int | float | str:
    if value is None:
        return ""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("A finite native number or explicit null is required")
    try:
        if not math.isfinite(value):
            raise ValueError("A finite native number or explicit null is required")
    except OverflowError as error:
        raise ValueError(
            "A finite native number or explicit null is required"
        ) from error
    return value


def recent_extension_csv(
    review: dict[str, Any], *, transfer: dict[str, Any] | None = None
) -> bytes:
    """Render authorized source-claim rows, preserving explicit missing bounds.

    This formatter is not an authority check; only a source-gated transaction
    may pass actual data to it. Its output is private and is not LRA admission.
    """
    if (
        review.get("chronology_selected") is not False
        or type(review.get("lra_admitted_samples")) is not int
        or review.get("lra_admitted_samples") != 0
        or type(review.get("negative_claim_rows")) is not int
        or review["negative_claim_rows"] < 0
    ):
        raise ValueError("Recent review must remain unselected and unadmitted")
    samples = review.get("samples")
    if not isinstance(samples, list):
        raise ValueError("Recent review sample population is unavailable")
    transfer_claims: set[str] = set()
    if transfer is not None:
        sites = transfer.get("sites")
        if not isinstance(sites, list):
            raise ValueError("Transfer source leads are unavailable")
        for site in sites:
            if not isinstance(site, dict) or not isinstance(
                site.get("signed_claims"), list
            ):
                raise ValueError("Transfer source lead population is invalid")
            for lead in site["signed_claims"]:
                if (
                    not isinstance(lead, dict)
                    or not isinstance(lead.get("claim_id"), str)
                    or lead["claim_id"] in transfer_claims
                ):
                    raise ValueError("Transfer source lead identity is invalid")
                transfer_claims.add(lead["claim_id"])
    output = StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(_FIELDS)
    claim_ids: set[str] = set()
    for sample in samples:
        if not isinstance(sample, dict) or not isinstance(sample.get("claims"), list):
            raise ValueError("Recent review sample record is invalid")
        for claim in sample["claims"]:
            if (
                not isinstance(claim, dict)
                or not isinstance(claim.get("point_window"), dict)
                or not isinstance(claim.get("collection_year_relation"), dict)
            ):
                raise ValueError("Recent review claim record is invalid")
            identity = _text(claim.get("claim_id"))
            if identity in claim_ids:
                raise ValueError("Recent review claim identity is duplicated")
            claim_ids.add(identity)
            window = claim["point_window"]
            boundaries = window.get("crossed_boundaries_bp")
            reasons = sample.get("screen_reason_codes")
            if (
                not isinstance(boundaries, list)
                or any(type(x) is not int or x not in (0, 100) for x in boundaries)
                or len(set(boundaries)) != len(boundaries)
            ):
                raise ValueError("Recent window boundary inventory is invalid")
            if not isinstance(reasons, list):
                raise ValueError("Screen reason codes are unavailable")
            if claim.get("point_bp") is None:
                younger = finite_number(claim.get("younger_bp"))
                older = finite_number(claim.get("older_bp"))
                relation = claim["collection_year_relation"]
                if (
                    "point_bp" not in claim
                    or "chronology_id" not in claim
                    or claim.get("classification") != "unresolved_source_interval"
                    or younger is None
                    or older is None
                    or younger > older
                    or younger >= 0
                    or window.get("point_window") != "unresolved"
                    or window.get("interval_support") != "unresolved"
                    or window.get("chronology_selected") is not False
                    or boundaries
                    or relation.get("relation") != "source_point_unavailable"
                    or "source_calendar_year_approximate" not in relation
                    or relation["source_calendar_year_approximate"] is not None
                    or relation.get("chronology_selected") is not False
                    or relation.get("scientific_admission") is not False
                ):
                    raise ValueError(
                        "A source point is required for this negative-BP claim"
                    )
            elif claim.get("classification") == "unresolved_source_interval":
                raise ValueError("An unresolved source interval cannot supply a point")
            values = [
                _text(sample.get("site_id")),
                _text(sample.get("collection_unit_id")),
                _text(sample.get("dataset_id")),
                _text(sample.get("sample_id")),
                _text(sample.get("screen_status")),
                _text(sample.get("site_loss")),
                ";".join(_text(reason) for reason in reasons),
                "signed_transfer_lead"
                if identity in transfer_claims
                else "other_source_claim",
                identity,
                ""
                if claim.get("chronology_id") is None
                and claim.get("classification") == "unresolved_source_interval"
                else _text(claim.get("chronology_id")),
                _text(sample.get("route")),
                _number(claim.get("point_bp")),
                _number(claim.get("younger_bp")),
                "unreported" if claim.get("younger_bp") is None else "reported",
                _number(claim.get("older_bp")),
                "unreported" if claim.get("older_bp") is None else "reported",
                _text(window.get("point_window")),
                _text(window.get("interval_support")),
                ";".join(map(str, boundaries)),
                _text(claim["collection_year_relation"].get("relation")),
                "caller_must_verify_scoped_use",
                "not_admitted",
            ]
            writer.writerow(values)
    if len(claim_ids) != review.get("negative_claim_rows"):
        raise ValueError("Recent review claim count differs")
    if not transfer_claims.issubset(claim_ids):
        raise ValueError("Transfer source leads differ from the recent review")
    return output.getvalue().encode("utf-8")


def endpoint_shifts_svg(
    scenario: dict[str, Any],
    highlighted: tuple[str, ...],
    *,
    cereal_observations: list[dict[str, Any]] | None = None,
) -> bytes:
    """Render selected point movements from one coherent source-model scenario.

    The caller supplies an independently checked, source-authorized scenario.
    The illustration does not qualify the chronology or its arithmetic offset.
    """
    if (
        scenario.get("chronology_selected") is not False
        or scenario.get("scientific_admission") is not False
        or scenario.get("plausibility") != "not_assessed"
        or scenario.get("shift_scope")
        != "one_uniform_mathematical_offset_for_all_source_points"
        or not highlighted
        or len(set(highlighted)) != len(highlighted)
    ):
        raise ValueError("An unselected coherent source scenario is required")
    samples = scenario.get("samples")
    if not isinstance(samples, list):
        raise ValueError("Scenario sample population is unavailable")
    rows = {row.get("sample_id"): row for row in samples if isinstance(row, dict)}
    if len(rows) != len(samples) or not set(highlighted).issubset(rows):
        raise ValueError("Scenario sample identity differs")
    cereal_labels: dict[str, str] = {}
    if cereal_observations is not None:
        for observation in cereal_observations:
            sid = observation.get("sample_id")
            status, count = observation.get("status"), observation.get("count")
            if (
                not isinstance(sid, str)
                or sid in cereal_labels
                or sid not in rows
                or (status == "reported" and (type(count) is not int or count < 0))
                or (
                    status in {"not_reported", "source_label_unqualified"}
                    and count is not None
                )
                or status
                not in {"reported", "not_reported", "source_label_unqualified"}
            ):
                raise ValueError("Literal cereal observation is invalid")
            cereal_labels[sid] = (
                str(count)
                if status == "reported"
                else "unqualified"
                if status == "source_label_unqualified"
                else "not reported"
            )
        if not set(highlighted).issubset(cereal_labels):
            raise ValueError("Highlighted cereal observations are unavailable")
    offset = Fraction(scenario["shift_bp"])
    for row in samples:
        if (
            Fraction(row["shifted_point_bp"]) - Fraction(row["original_point_bp"])
            != offset
        ):
            raise ValueError("Scenario does not use one coherent shift")
    selected = []
    for sid in highlighted:
        _text(sid)
        row = rows[sid]
        before, after = (
            Fraction(row["original_point_bp"]),
            Fraction(row["shifted_point_bp"]),
        )
        if (
            after - before != offset
            or not -100 <= before <= 400
            or not -100 <= after <= 400
        ):
            raise ValueError("Illustrated source points or coherent shift differ")
        selected.append((sid, before, after))
    svg = "http://www.w3.org/2000/svg"
    ET.register_namespace("", svg)
    root = ET.Element(
        f"{{{svg}}}svg",
        {
            "viewBox": f"0 0 1120 {160 + 46 * len(selected)}",
            "role": "img",
            "aria-labelledby": "title description",
        },
    )
    ET.SubElement(
        root, f"{{{svg}}}title", {"id": "title"}
    ).text = "Illustrative uniform source-age shift"
    ET.SubElement(
        root, f"{{{svg}}}desc", {"id": "description"}
    ).text = "A single mathematical shift is applied to one source chronology. It is not a selected or validated model."

    def text(x: int, y: int, value: str) -> None:
        ET.SubElement(
            root,
            f"{{{svg}}}text",
            {"x": str(x), "y": str(y), "font-size": "14", "font-family": "sans-serif"},
        ).text = value

    text(30, 30, "One uniform mathematical offset; not a fitted or selected chronology")
    text(
        30,
        55,
        f"Offset: {offset} BP years. Source intervals remain unchanged except for the same offset.",
    )

    def xpos(value: Fraction) -> str:
        return f"{220 + float(value + 100) * 1.1:.2f}"

    for boundary in (0, 100):
        x = xpos(Fraction(boundary))
        ET.SubElement(
            root,
            f"{{{svg}}}line",
            {
                "x1": x,
                "x2": x,
                "y1": "75",
                "y2": str(110 + 46 * len(selected)),
                "stroke": "#888",
                "stroke-dasharray": "4 4",
            },
        )
        text(int(float(x)) - 15, 72, f"{boundary} BP")
    for index, (sid, before, after) in enumerate(selected):
        y = 100 + 46 * index
        text(30, y + 5, sid)
        ET.SubElement(
            root,
            f"{{{svg}}}line",
            {
                "x1": xpos(before),
                "x2": xpos(after),
                "y1": str(y),
                "y2": str(y),
                "stroke": "#245c74",
                "stroke-width": "3",
            },
        )
        ET.SubElement(
            root,
            f"{{{svg}}}circle",
            {"cx": xpos(before), "cy": str(y), "r": "5", "fill": "#245c74"},
        )
        ET.SubElement(
            root,
            f"{{{svg}}}circle",
            {"cx": xpos(after), "cy": str(y), "r": "5", "fill": "#d17b24"},
        )
        text(790, y + 5, f"{before} → {after}")
        if cereal_observations is not None:
            text(900, y + 5, f"NISP: {cereal_labels[sid]}")
    text(
        30,
        130 + 46 * len(selected),
        "Blue: source point. Orange: shifted point. Cereal labels: Poaceae (Cerealia-type) pollen NISP. No chronology or LRA admission follows."
        if cereal_observations is not None
        else "Blue: source point. Orange: shifted point. No chronology or LRA admission follows.",
    )
    return cast(bytes, ET.tostring(root, encoding="utf-8", xml_declaration=True))
