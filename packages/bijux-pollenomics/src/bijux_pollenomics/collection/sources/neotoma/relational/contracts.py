"""Stable table and reconciliation vocabulary for Neotoma projection."""

from bijux_pollenomics.evidence.sources.neotoma.contract import (
    COUNTRY_CODES as COUNTRY_CODES,
)
from bijux_pollenomics.evidence.sources.neotoma.contract import (
    RELATIONAL_TABLE_SURFACES,
    SURFACE_ID_FIELDS,
)

from ..country.claims import COUNTRY_NAMES_TO_CODES as COUNTRY_NAMES_TO_CODES

TABLE_NAMES = RELATIONAL_TABLE_SURFACES
TABLE_ID_FIELDS = {
    table_name: SURFACE_ID_FIELDS[table_name] for table_name in TABLE_NAMES
}

NATIVE_CONFLICT_SURFACES = {
    "site_payload_conflict": "sites",
    "collection_unit_payload_conflict": "collection_units",
    "dataset_payload_conflict": "datasets",
    "chronology_payload_conflict": "chronologies",
    "chronology_control_payload_conflict": "chronology_controls",
    "sample_payload_conflict": "samples",
    "age_claim_identity_conflict": "age_claims",
    "observation_identity_conflict": "observations",
}

COUNTRY_COUNT_FIELDS = (
    "site_rows",
    "sites",
    "collection_unit_rows",
    "collection_units",
    "dataset_rows",
    "datasets",
    "chronologies",
    "chronology_controls",
    "sample_rows",
    "samples",
    "age_claim_rows",
    "age_comparable",
    "age_context_only",
    "age_refused",
    "age_unresolved",
    "observation_rows",
    "variables",
    "assigned_sites",
    "review_sites",
    "unassigned_sites",
    "refused_sites",
    "propagation_eligible_sites",
)
