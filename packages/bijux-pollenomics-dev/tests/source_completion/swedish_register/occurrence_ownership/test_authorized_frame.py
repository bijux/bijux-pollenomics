"""Preserve declared but unavailable owners through the producer projection."""

from dataclasses import replace
from hashlib import sha256
import json
from typing import Any

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    materialize_internal,
)
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    select_source_occurrences,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.authorized_frame import (
    _project_authorized_frame,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.check import (
    expected_occurrences,
    verify_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.public_scopes import (
    COUNTRY_PURPOSE,
    METADATA_PURPOSE,
    PublicScopes,
)
from bijux_pollenomics_dev.source_completion.swedish_register.occurrence_ownership.query_scope import (
    QUERY_PURPOSE,
)


def authorized(
    source: SourceIdentity,
    data_class: str,
    purpose: str,
    value: Any,
    conditions: tuple[tuple[str, str], ...] = (),
) -> InternalResult:
    requests = ((data_class, "analysis"), (data_class, "internal"))
    records = tuple(
        DecisionRecord(
            f"allow-{use}",
            UseRequest(source, kind, use, purpose),
            "allow",
            "preparer",
            "reviewer",
            "independent_reviewer",
            "synthetic",
            conditions,
        )
        for kind, use in requests
    )
    return materialize_internal(
        MaterializationPlan((source,), (data_class,), purpose),
        records,
        context=dict(conditions),
        verify=lambda _: True,
        load_source=lambda _: b"source",
        compute=lambda _: value,
    )


def fixture() -> tuple[bytes, tuple[PublicScopes, ...], InternalResult]:
    manifest = json.dumps(
        {
            "source": "Neotoma",
            "datasettype": "pollen",
            "requested_dataset_count": 2,
            "requested_dataset_ids": [11, 12],
            "downloaded_dataset_count": 2,
            "downloaded_dataset_ids": [11, 12],
            "row_count": 2,
            "part_count": 1,
            "parts": [
                {
                    "filename": "part-001.json",
                    "part_number": 1,
                    "row_count": 2,
                    "downloaded_dataset_count": 2,
                    "downloaded_dataset_ids": [11, 12],
                }
            ],
        }
    ).encode()
    source = SourceIdentity(
        "neotoma:dataset:11", "a" * 64, sha256(b"source").hexdigest()
    )
    metadata = authorized(
        source,
        "metadata",
        METADATA_PURPOSE,
        {
            "dataset_id": 11,
            "site_id": 1,
            "collection_unit_id": 2,
            "sample_ids": [3],
            "source_geopolitical": ["Sweden"],
            "source_frame_sha256": sha256(manifest).hexdigest(),
        },
    )
    authority_id = "sha256:" + "b" * 64
    country = authorized(
        source,
        "coordinates",
        COUNTRY_PURPOSE,
        {
            "dataset_id": 11,
            "source_frame_sha256": sha256(manifest).hexdigest(),
            "boundary_country": {
                "final_country_code": "SE",
                "decision_status": "assigned",
                "decision_method": "strict_boundary_containment",
                "source_vs_derived_comparison": "agrees",
                "boundary_authority_id": authority_id,
            },
        },
        (("boundary_authority_id", authority_id),),
    )
    scopes = (
        PublicScopes(
            11,
            "permitted",
            metadata,
            "permitted_for_private_derivation",
            country,
            "a" * 64,
        ),
        PublicScopes(12, "unavailable", None, "unavailable", None, "a" * 64),
    )
    query_source = SourceIdentity(
        "neotoma:query:sweden-pollen:gpid:5392", "c" * 64, sha256(b"source").hexdigest()
    )
    query = authorized(
        query_source,
        "metadata",
        QUERY_PURPOSE,
        {
            "occurrences": [
                {"source_index": 0, "source_site_id": 1},
                {"source_index": 1, "source_site_id": 2},
            ]
        },
    )
    return manifest, scopes, query


def test_withheld_dataset_and_unresolved_query_are_not_converted_to_zero() -> None:
    manifest, scopes, query = fixture()
    frame = _project_authorized_frame(
        manifest, sha256(manifest).hexdigest(), scopes, query
    )
    assert frame.query_site_ids == frozenset({1})
    assert frame.unresolved_query_site_ids == frozenset({2})
    assert frame.withheld == (
        {
            "dataset_id": 12,
            "metadata_status": "unavailable",
            "country_status": "unavailable",
            "owner": None,
            "country": None,
            "sample_support": "unknown",
        },
    )
    assert len(frame.query_occurrences) == 2
    assert frame.surfaces["site"][0]["boundary_authority_id"] == "sha256:" + "b" * 64
    assert "coordinates" not in repr(frame.surfaces)
    rows = select_source_occurrences(
        frame.surfaces["site"],
        frame.surfaces["collection_unit"],
        frame.surfaces["dataset"],
        frame.surfaces["sample"],
        set(frame.query_site_ids),
    )
    expected = expected_occurrences(frame.surfaces, set(frame.query_site_ids))
    assert verify_register(expected, rows)["register_occurrences"] == 4
    assert all(row["scientific_screen_status"] == "not_assessed" for row in rows)


def test_missing_duplicate_or_unknown_scope_refuses() -> None:
    manifest, scopes, query = fixture()
    for bad in (
        (scopes[0],),
        (scopes[0], scopes[0]),
        (scopes[0], replace(scopes[1], metadata_status="pending")),
    ):
        with pytest.raises(ValueError):
            _project_authorized_frame(
                manifest, sha256(manifest).hexdigest(), bad, query
            )


def test_metadata_refusal_does_not_read_country_value() -> None:
    manifest, scopes, query = fixture()
    refused = replace(scopes[0], metadata_status="refused", metadata=None)
    frame = _project_authorized_frame(
        manifest, sha256(manifest).hexdigest(), (refused, scopes[1]), query
    )
    assert frame.surfaces["site"] == []
    assert frame.withheld[0]["sample_support"] == "unknown"
    assert frame.unresolved_query_site_ids == frozenset({1, 2})
