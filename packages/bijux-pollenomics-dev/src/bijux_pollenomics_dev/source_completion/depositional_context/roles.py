"""Preserve literal context and separate observed inventory from model routing."""

from __future__ import annotations

from dataclasses import asdict, dataclass

_CONTEXTS = {
    "lake": "lake",
    "lacustrine": "lake",
    "natural lake": "lake",
    "glacial origin lake": "lake",
    "glacial scour lake": "lake",
    "kettle lake": "lake",
    "drained lake": "drained_lake",
    "bog": "bog",
    "raised bog": "bog",
    "mire": "mire",
    "lake/bog": "mixed",
    "bog/lake": "mixed",
    "marsh": "marsh",
    "fen": "fen",
    "unknown": "unknown",
}
_ROUTES = {
    "lake": "review_lake_model",
    "bog": "review_bog_model",
    "mixed": "resolve_dated_regimes",
    "drained_lake": "resolve_dated_regimes",
    "mire": "review_wetland_context",
    "marsh": "review_wetland_context",
    "fen": "review_wetland_context",
    "unknown": "resolve_source_context",
}


@dataclass(frozen=True)
class ContextRole:
    """One source-owned label, never a confirmed physical basin or model input."""

    source_partition: str
    source_record_id: str
    source_site_id: str
    source_locator: str
    literal_context: str | None
    context_class: str
    review_route: str
    country_status: str
    source_context_owner_id: str
    source_period: str | None = None
    registered_sample_rows: int | None = None
    publication_sample_claim_raw: str | None = None
    sample_support_status: str = "not_count_admission"
    inventory_role: str = "retain_without_model_filter"
    dated_regime_status: str = "not_established"
    model_footprint_status: str = "not_qualified"
    model_radius_m: None = None
    model_admission: str = "not_evaluated"
    physical_identity_status: str = "not_established"

    def payload(self) -> dict[str, object]:
        """Return qualified fields without promoting metadata to observations."""
        return asdict(self)


def context_role(
    *,
    partition: str,
    record_id: str,
    site_id: str,
    locator: str,
    literal: str | None,
    country_status: str,
    source_period: str | None = None,
    vocabulary: str = "literal",
    owner_id: str | None = None,
    registered_sample_rows: int | None = None,
    publication_sample_claim_raw: str | None = None,
) -> ContextRole:
    """Route literal context for review while withholding time and geometry.

    A lake label does not establish a lake in every period. Missing dated
    transitions remain unresolved, including mixed, drained and wetland records.
    Compound or unrecognized labels retain their original text for review.
    """
    if any(
        not isinstance(value, str) or not value.strip()
        for value in (partition, record_id, site_id, locator, country_status)
    ):
        raise ValueError("Context source identity and country posture are required")
    if literal is not None and not isinstance(literal, str):
        raise ValueError("Literal depositional context must be text or null")
    if owner_id is not None and (not isinstance(owner_id, str) or not owner_id.strip()):
        raise ValueError("Context owner identity must be nonempty text")
    if registered_sample_rows is not None and (
        type(registered_sample_rows) is not int or registered_sample_rows < 0
    ):
        raise ValueError("Registered sample rows must be a nonnegative native integer")
    if publication_sample_claim_raw is not None and not isinstance(
        publication_sample_claim_raw, str
    ):
        raise ValueError("Publication sample claim must retain source text or null")
    if vocabulary not in {"literal", "landclim_i_window"}:
        raise ValueError("Unknown context source vocabulary")
    if source_period is not None and (
        not isinstance(source_period, str) or not source_period.strip()
    ):
        raise ValueError("Source period must be nonempty text or null")
    if vocabulary == "landclim_i_window":
        if source_period is None:
            raise ValueError("LandClim I context symbols require their source window")
        category = {"L": "lake", "B": "bog"}.get(literal or "", "unknown")
    else:
        category = (
            _CONTEXTS.get(literal.strip().casefold(), "unknown")
            if literal
            else "unknown"
        )
    return ContextRole(
        source_partition=partition,
        source_record_id=record_id,
        source_site_id=site_id,
        source_locator=locator,
        literal_context=literal,
        context_class=category,
        review_route=_ROUTES[category],
        country_status=country_status,
        source_context_owner_id=record_id if owner_id is None else owner_id,
        registered_sample_rows=registered_sample_rows,
        publication_sample_claim_raw=publication_sample_claim_raw,
        source_period=source_period,
        dated_regime_status="source_window_label_only"
        if source_period
        else "not_established",
    )


def checked_roles(roles: list[ContextRole]) -> tuple[ContextRole, ...]:
    """Require source identity uniqueness without joining cross-source names."""
    keys = [
        (row.source_partition, row.source_record_id, row.source_period) for row in roles
    ]
    if len(set(keys)) != len(keys):
        raise ValueError("Depositional context source identity repeats")
    return tuple(roles)
