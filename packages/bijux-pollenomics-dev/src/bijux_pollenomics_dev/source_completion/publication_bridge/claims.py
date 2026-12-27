"""Preserve reciprocal metadata candidates, missing claims and source exposure."""

from __future__ import annotations

from collections import Counter
import json
from typing import Any

from bijux_pollenomics.collection.sources.rootsi import RootsiSiteMetadataClaim

from .precision import region_candidates


def claim_graph(
    publication: list[dict[str, Any]],
    crosswalk: list[dict[str, str]],
    native_rootsi: tuple[RootsiSiteMetadataClaim, ...],
    bridge: list[dict[str, Any]],
    availability: dict[str, str],
    exposure: dict[int, dict[str, Any]],
    rootsi_formats: dict[int, dict[str, str]] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Retain every candidate edge and both unmatched populations.

    Reciprocal metadata candidates do not establish a common physical core,
    count definition or endpoint population. Preserve both claims without
    computing a difference until that separate evidence is authenticated.
    """
    if any(
        type(row["publication_worksheet_row"]) is not int
        or row["publication_worksheet_row"] <= 0
        for row in publication
    ):
        raise ValueError("Publication row identity must be an exact positive integer")
    if any(
        not row["rootsi_source_row"].isascii()
        or not row["rootsi_source_row"].isdigit()
        or str(int(row["rootsi_source_row"])) != row["rootsi_source_row"]
        or int(row["rootsi_source_row"]) <= 0
        for row in crosswalk
    ):
        raise ValueError("Rootsi row identity must be a canonical positive integer")
    publications = {int(row["publication_worksheet_row"]): row for row in publication}
    crosses = {int(row["rootsi_source_row"]): row for row in crosswalk}
    roots = {row.source_row_number: row for row in native_rootsi}
    native = {r["worksheet_row"]: r for r in bridge if r["edition"] == "937075"}
    if (
        len(publications) != len(publication)
        or len(crosses) != len(crosswalk)
        or len(roots) != len(native_rootsi)
        or set(roots) != set(crosses)
        or set(publications) != set(native)
        or len(native) != sum(r["edition"] == "937075" for r in bridge)
    ):
        raise ValueError("Candidate graph source identity is missing or repeated")
    edges: set[tuple[int, int]] = set()
    reasons: dict[tuple[int, int], list[str]] = {}
    for number, row in publications.items():
        source = native[number]
        if (
            source["source_name"] != row["publication_site_name_raw"]
            or source["source_sequence"] != row["publication_sequence_raw"]
            or source["reported_sample_count_raw"]
            != row["publication_sample_count_raw"]
            or source["reported_country_raw"] != row["publication_country_raw"]
        ):
            raise ValueError("Candidate publication row differs from its native owner")
        for candidate in row["metadata_candidates"]:
            if (
                type(candidate["rootsi_source_row"]) is not int
                or candidate["rootsi_source_row"] <= 0
            ):
                raise ValueError(
                    "Candidate row identity must be an exact positive integer"
                )
            root_number = int(candidate["rootsi_source_row"])
            if root_number not in roots or (number, root_number) in edges:
                raise ValueError("Candidate graph target is missing or repeated")
            edges.add((number, root_number))
            reasons[(number, root_number)] = candidate.get("match_reasons", [])
    root: RootsiSiteMetadataClaim | None
    for number, checked_cross in crosses.items():
        root = roots[number]
        if (
            checked_cross["rootsi_sequence_label_raw"] != root.site_label
            or checked_cross["rootsi_site_name_raw"] != root.site_name
            or checked_cross["rootsi_sample_count_claim"]
            != ("" if root.sample_count_claim is None else str(root.sample_count_claim))
        ):
            raise ValueError("Candidate Rootsi row differs from its native owner")
        targets = json.loads(checked_cross["publication_candidate_rows_json"])
        if (
            not isinstance(targets, list)
            or any(type(t) is not int for t in targets)
            or len(set(targets)) != len(targets)
        ):
            raise ValueError("Reciprocal candidate identities are invalid")
        if set(targets) != {p for p, r in edges if r == number}:
            raise ValueError("Candidate graph directions disagree")
    swedish = [
        r
        for r in bridge
        if r["edition"] == "937075" and r["reported_country"] == "Sweden"
    ]
    swedish_ids = {r["worksheet_row"] for r in swedish}
    swedish_edges = {(p, r) for p, r in edges if p in swedish_ids}
    external_edges = edges - swedish_edges
    swedish_targets = {r for _, r in swedish_edges}
    coordinate_reviews = {
        number: region_candidates(
            claim.latitude_dms_claim, claim.longitude_dms_claim, swedish
        )
        for number, claim in roots.items()
    }
    coordinate_reverse: dict[str, list[int]] = {}
    for number, review in coordinate_reviews.items():
        for source_id in review["coordinate_candidate_source_ids"]:
            coordinate_reverse.setdefault(source_id, []).append(number)
    output = []
    for p in sorted(swedish_ids):
        links = sorted(r for source, r in edges if source == p)
        nullable_links: list[int | None] = list(links) if links else [None]
        for r in nullable_links:
            root = roots[r] if r is not None else None
            cross = crosses[r] if r is not None else None
            reverse = sorted(source for source, target in swedish_edges if target == r)
            external = sorted(
                source for source, target in external_edges if target == r
            )
            unique = len(links) == 1 and len(reverse) == 1 and not external
            source_claim = native[p]["reported_sample_claim"]
            root_claim = root.sample_count_claim if root else None
            coordinate = coordinate_reviews[r] if r is not None else {}
            output.append(
                {
                    "publication_source_id": native[p]["source_id"],
                    "publication_row": p,
                    "publication_sequence": native[p]["source_sequence"],
                    "publication_name": native[p]["source_name"],
                    "publication_sample_claim": source_claim,
                    "publication_count_status": native[p][
                        "reported_sample_claim_status"
                    ],
                    "rootsi_row": r,
                    "rootsi_sequence": root.site_label if root else None,
                    "rootsi_source_name": root.site_name if root else None,
                    "rootsi_source_values": dict(root.source_values) if root else None,
                    "rootsi_metadata_sha256": root.source_member_sha256
                    if root
                    else None,
                    "rootsi_source_locator": f"{root.source_member}!{root.source_row_number}"
                    if root
                    else None,
                    "rootsi_vintage": "unverified_archive_association_not_authenticated_historical_input",
                    "rootsi_coordinate_display_formats": (rootsi_formats or {}).get(
                        r, {}
                    )
                    if r is not None
                    else {},
                    "rootsi_coordinate_status": root.coordinate_status
                    if root
                    else None,
                    "rootsi_sample_claim": root_claim,
                    "rootsi_count_status": "reported"
                    if root_claim is not None
                    else "missing"
                    if root
                    else "no_metadata_candidate",
                    "candidate_rootsi_rows": links,
                    "candidate_publication_rows": reverse,
                    "external_publication_candidate_rows": external,
                    "coordinate_candidate_rootsi_rows": sorted(
                        coordinate_reverse.get(native[p]["source_id"], [])
                    ),
                    "candidate_match_reasons": reasons.get((p, r), [])
                    if r is not None
                    else [],
                    "candidate_relation": "unique_reciprocal_metadata_candidate"
                    if unique
                    else "ambiguous_metadata_candidates"
                    if links
                    else "publication_only",
                    "claim_difference": None,
                    "difference_scope": "refused_same_core_count_and_endpoint_definitions_unverified",
                    "workbook_member": cross["typed_workbook_member"]
                    if cross
                    else None,
                    "workbook_sha256": cross.get("typed_workbook_sha256")
                    if cross
                    else None,
                    "workbook_bytes": cross.get("typed_workbook_bytes")
                    if cross
                    else None,
                    "workbook_state": availability.get(
                        cross["typed_workbook_member"], "no_workbook_claim"
                    )
                    if cross
                    else "no_metadata_candidate",
                    "historical_workbook_authentication": "not_authenticated",
                    "native_count_and_endpoint_equivalence": "not_established",
                    "prior_exposure": exposure.get(r, {}) if r is not None else {},
                    "coordinate_identity_review": coordinate,
                    "physical_core_equivalence_admitted": False,
                }
            )
    for r in sorted(set(roots) - swedish_targets):
        root = roots[r]
        output.append(
            {
                "publication_source_id": None,
                "publication_row": None,
                "publication_sequence": None,
                "publication_name": None,
                "publication_sample_claim": None,
                "publication_count_status": "no_publication_candidate",
                "rootsi_row": r,
                "rootsi_sequence": root.site_label,
                "rootsi_source_name": root.site_name,
                "rootsi_source_values": dict(root.source_values),
                "rootsi_metadata_sha256": root.source_member_sha256,
                "rootsi_source_locator": f"{root.source_member}!{root.source_row_number}",
                "rootsi_vintage": "unverified_archive_association_not_authenticated_historical_input",
                "rootsi_coordinate_display_formats": (rootsi_formats or {}).get(r, {}),
                "rootsi_coordinate_status": root.coordinate_status,
                "rootsi_sample_claim": root.sample_count_claim,
                "rootsi_count_status": "missing"
                if root.sample_count_claim is None
                else "reported",
                "candidate_rootsi_rows": [],
                "candidate_publication_rows": [],
                "external_publication_candidate_rows": sorted(
                    source for source, target in external_edges if target == r
                ),
                "coordinate_candidate_rootsi_rows": [],
                "candidate_match_reasons": [],
                "candidate_relation": "rootsi_only",
                "claim_difference": None,
                "difference_scope": "not_comparable_without_candidate",
                "workbook_member": crosses[r]["typed_workbook_member"],
                "workbook_sha256": crosses[r].get("typed_workbook_sha256"),
                "workbook_bytes": crosses[r].get("typed_workbook_bytes"),
                "workbook_state": availability.get(
                    crosses[r]["typed_workbook_member"], "no_workbook_claim"
                ),
                "historical_workbook_authentication": "not_authenticated",
                "native_count_and_endpoint_equivalence": "not_established",
                "prior_exposure": exposure.get(r, {}),
                "coordinate_identity_review": coordinate_reviews[r],
                "physical_core_equivalence_admitted": False,
            }
        )
    if {
        row["publication_row"] for row in output if row["publication_row"] is not None
    } != swedish_ids or {
        row["rootsi_row"] for row in output if row["rootsi_row"] is not None
    } != set(roots):
        raise ValueError("Candidate graph lost a source row")
    known = [
        r.sample_count_claim for r in native_rootsi if r.sample_count_claim is not None
    ]
    matched_rows = {p for p, _ in swedish_edges}
    summary = {
        "publication_rows": len(swedish_ids),
        "publication_sample_claim_total": sum(
            r["reported_sample_claim"]
            for r in swedish
            if r["reported_sample_claim"] is not None
        ),
        "publication_missing_count_rows": sum(
            r["reported_sample_claim"] is None for r in swedish
        ),
        "rootsi_rows": len(roots),
        "rootsi_known_count_rows": len(known),
        "rootsi_known_claim_subtotal": sum(known),
        "rootsi_missing_count_rows": len(roots) - len(known),
        "rootsi_full_claim_total": sum(known) if len(known) == len(roots) else None,
        "publication_candidate_rows": len(matched_rows),
        "publication_only_rows": len(swedish_ids - matched_rows),
        "rootsi_only_rows": len(set(roots) - swedish_targets),
        "candidate_edges": len(swedish_edges),
        "external_candidate_edges": len(external_edges),
        "conditional_coordinate_candidate_edges": sum(
            len(v) for v in coordinate_reverse.values()
        ),
        "native_observation_total_added_to_publication_claims": False,
        "workbook_states": dict(Counter(availability.values())),
    }
    return output, summary
