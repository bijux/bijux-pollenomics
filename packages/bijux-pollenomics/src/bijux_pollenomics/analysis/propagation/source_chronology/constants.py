"""Governed identities for source-native chronology nodes."""

from __future__ import annotations

import hashlib
import json

COUNTRY_CODES = ("SE", "DK", "NO", "FI")
NODE_PRODUCER_VERSION = "neotoma-source-chronology-nodes.v4"
SPECIMEN_NODE_PRODUCER_VERSION = "neotoma-source-chronology-nodes.v5"
IDENTITY_NODE_PRODUCER_VERSION = "neotoma-source-chronology-nodes.v6"
NODE_LEVELS = (
    "source_sample_presence",
    "source_ecological_code",
    "source_taxon",
)


def source_node_config_payload(
    *, producer_version: str = NODE_PRODUCER_VERSION
) -> dict[str, object]:
    """Return a fresh canonical payload for the fixed derivation policy."""
    if producer_version not in {
        NODE_PRODUCER_VERSION,
        SPECIMEN_NODE_PRODUCER_VERSION,
        IDENTITY_NODE_PRODUCER_VERSION,
    }:
        raise ValueError("unsupported source chronology node producer")
    specimen = producer_version != NODE_PRODUCER_VERSION
    identity = producer_version == IDENTITY_NODE_PRODUCER_VERSION
    return {
        "schema_version": "neotoma-source-chronology-config.v6"
        if identity
        else "neotoma-source-chronology-config.v5"
        if specimen
        else "neotoma-source-chronology-config.v4",
        "source_family": "neotoma",
        "source_element_type": "pollen",
        "source_ownership": "sample-subject-dataset-and-collection-unit-must-match",
        "countries": list(COUNTRY_CODES),
        "chronology_admission": {
            "preferred": "exactly-one-source-default-comparable-canonical-bp",
            "fallback": "exactly-one-nondefault-comparable-canonical-bp",
            "ambiguous_fallback": "refused",
        },
        "observation_admission": "reported-finite-positive-value-only",
        "native_payload_review": "present-exact-value-unit-status-specimen-and-identity;missing-unverified"
        if identity
        else "present-exact-value-unit-status-and-specimen;missing-unverified"
        if specimen
        else "present-exact-value-unit-status;missing-unverified",
        "native_payload_authority": "internal-consistency-only-not-source-authentication",
        "node_levels": list(NODE_LEVELS),
        "node_order": "older-bp-desc-younger-bp-desc-node-id",
        "propagation_eligible": False,
        "candidate_refusal_by_level": {
            "source_sample_presence": "reviewed_pollen_sum_not_available",
            "source_ecological_code": "source_ecological_equivalence_not_reviewed",
            "source_taxon": "source_taxon_equivalence_not_reviewed",
        },
    }


SOURCE_NODE_CONFIG_DIGEST = (
    "sha256:"
    + hashlib.sha256(
        json.dumps(
            source_node_config_payload(), sort_keys=True, separators=(",", ":")
        ).encode("utf-8")
    ).hexdigest()
)

SPECIMEN_SOURCE_NODE_CONFIG_DIGEST = (
    "sha256:"
    + hashlib.sha256(
        json.dumps(
            source_node_config_payload(producer_version=SPECIMEN_NODE_PRODUCER_VERSION),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
)

IDENTITY_SOURCE_NODE_CONFIG_DIGEST = (
    "sha256:"
    + hashlib.sha256(
        json.dumps(
            source_node_config_payload(producer_version=IDENTITY_NODE_PRODUCER_VERSION),
            sort_keys=True,
            separators=(",", ":"),
        ).encode("utf-8")
    ).hexdigest()
)

__all__ = [
    "COUNTRY_CODES",
    "NODE_LEVELS",
    "NODE_PRODUCER_VERSION",
    "SOURCE_NODE_CONFIG_DIGEST",
    "SPECIMEN_NODE_PRODUCER_VERSION",
    "SPECIMEN_SOURCE_NODE_CONFIG_DIGEST",
    "IDENTITY_NODE_PRODUCER_VERSION",
    "IDENTITY_SOURCE_NODE_CONFIG_DIGEST",
    "source_node_config_payload",
]
