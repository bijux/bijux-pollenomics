"""Source-qualified denominator constraints and explicit percentage controls."""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
from typing import Any

REVIEWED_NOTES = {
    "neotoma:dataset:44727": (
        "ad2979c43c3630cf15262985fb10e03bce6868c4f33a148f7e4db4db561816af",
        "assumed_200",
    ),
    "neotoma:dataset:44763": (
        "ad2979c43c3630cf15262985fb10e03bce6868c4f33a148f7e4db4db561816af",
        "assumed_200",
    ),
    "neotoma:dataset:44897": (
        "497ec580c4d1b4f45f565daf8701e90fce42b8f5152663bb36537dc91d26599d",
        "diagram_sum",
    ),
    "neotoma:dataset:44898": (
        "7af3b8dbebf23342b76659ad0b149d0487eaf1483a2040d28b2c3ee7d1f6d440",
        "diagram_sum",
    ),
}


def declared_sum_account(
    counts: dict[str, int], roles: dict[str, str], *, protocol_evidence_id: str
) -> dict[str, Any]:
    """Compare exact percentages under supplied component and protocol assumptions.

    Callers own source identity, units, permission and protocol verification.
    This bounded arithmetic does not authenticate an original investigator's sum.
    """
    allowed = {"terrestrial", "aquatic", "spore", "exotic_marker", "unidentified"}
    if (
        not counts
        or counts.keys() != roles.keys()
        or not isinstance(protocol_evidence_id, str)
        or not protocol_evidence_id.strip()
        or protocol_evidence_id != protocol_evidence_id.strip()
        or any(not isinstance(key, str) or not key for key in counts)
        or any(type(value) is not int or value < 0 for value in counts.values())
        or any(
            not isinstance(role, str) or role not in allowed for role in roles.values()
        )
    ):
        raise ValueError(
            "An exhaustive identified component roster and declared protocol are required"
        )
    totals = {
        role: sum(value for key, value in counts.items() if roles[key] == role)
        for role in sorted(allowed)
    }
    terrestrial = totals["terrestrial"]
    if terrestrial == 0:
        raise ValueError("The declared terrestrial denominator has no count support")
    return {
        "protocol_evidence_id": protocol_evidence_id,
        "count_sums_by_declared_role": totals,
        "reported_total": sum(counts.values()),
        "terrestrial_sum": terrestrial,
        "terrestrial_percentages": {
            key: str(Fraction(100 * value, terrestrial))
            for key, value in counts.items()
            if roles[key] == "terrestrial"
        },
        "scope": "conditional_declared_definition_not_an_authenticated_original_sum",
    }


def percentage_candidates(
    numerator: int,
    reported_percentage: str,
    decimal_places: int,
    denominators: tuple[int, ...],
    *,
    rounding: str,
) -> tuple[int, ...]:
    """Test supplied candidates only under an explicitly declared rounding rule."""
    if (
        type(numerator) is not int
        or numerator < 0
        or type(decimal_places) is not int
        or not 0 <= decimal_places <= 6
        or type(denominators) is not tuple
        or len(denominators) > 10000
        or len(set(denominators)) != len(denominators)
        or any(type(n) is not int or n <= 0 or n < numerator for n in denominators)
        or rounding != "half_even"
    ):
        raise ValueError(
            "A bounded source count and explicit rounding rule are required"
        )
    percentage = Decimal(reported_percentage)
    if not percentage.is_finite() or not 0 <= percentage <= 100:
        raise ValueError("A finite percentage in [0,100] is required")
    quantum = Decimal(1).scaleb(-decimal_places)
    if percentage != percentage.quantize(quantum):
        raise ValueError("Reported percentage differs from its declared precision")
    # Exact rational comparison avoids selecting a denominator by decimal context.
    half_width = Fraction(quantum) / 2
    center = Fraction(percentage)
    parity = int(percentage.scaleb(decimal_places)) % 2
    return tuple(
        n
        for n in denominators
        if (
            abs(Fraction(100 * numerator, n) - center) < half_width
            or (
                abs(Fraction(100 * numerator, n) - center) == half_width and parity == 0
            )
        )
    )


def combine_scan_totals(
    primary: int,
    supplementary: int,
    *,
    source_protocol: str | None,
    shared_denominator: bool | None,
) -> int | None:
    """Pool separately reported scans only after a source protocol permits it."""
    if any(type(v) is not int or v < 0 for v in (primary, supplementary)):
        raise ValueError("Scan totals must be nonnegative integers")
    if source_protocol is not None and (
        not isinstance(source_protocol, str) or not source_protocol.strip()
    ):
        raise ValueError("Source protocol must be a nonempty evidence identifier")
    if type(shared_denominator) not in {bool, type(None)}:
        raise ValueError("Denominator relationship is invalid")
    return primary + supplementary if source_protocol and shared_denominator else None


def dataset_constraints(
    dataset: dict[str, Any], *, has_digitized: bool
) -> dict[str, Any]:
    """Keep explicit source statements separate from missing protocol evidence."""
    payload = dataset["source_payload"]
    notes = payload.get("datasetnotes")
    note = notes if isinstance(notes, str) else ""
    note_hash = sha256(note.encode()).hexdigest()
    reviewed = REVIEWED_NOTES.get(dataset["dataset_id"])
    evidence = (
        reviewed[1] if reviewed and reviewed[0] == note_hash and has_digitized else None
    )
    assumed_200 = evidence == "assumed_200"
    diagram_sum = evidence == "diagram_sum"
    return {
        "dataset_id": dataset["dataset_id"],
        "collection_unit_id": dataset["collection_unit_id"],
        "site_id": dataset["site_id"],
        "country_code": dataset["country_code"],
        "source_notes": notes,
        "source_notes_sha256": note_hash,
        "note_review_status": "identified_source_statement"
        if evidence
        else "unresolved",
        "source_doi": payload.get("doi"),
        "digitized_status": "source_unit_digitized"
        if has_digitized
        else "not_observed",
        "source_backcalculation_sum": 200 if assumed_200 else None,
        "source_backcalculation_scope": "assumed_not_measured"
        if assumed_200
        else "diagram_reported_sum_not_retained_as_measurement"
        if diagram_sum
        else "unresolved",
        "source_tree_sum_excludes_corylus": True if evidence else None,
        "original_percentage_check": "unavailable_original_columns_and_precision",
        "original_terrestrial_sum": None,
        "terrestrial_sum_status": "unreported_in_cited_original"
        if assumed_200
        else "source_diagram_required"
        if diagram_sum
        else "source_sum_definition_required",
        "fractional_origin": "unresolved_split_grains_replicate_averages_or_digitization_are_hypotheses",
        "primary_supplementary_relationship": "unresolved_source_protocol_required",
        "denominator_admission": "not_admitted",
    }
