"""Authorize the separately captured Swedish query as an occurrence input."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from hashlib import sha256
import re
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.client import positive_native_id
from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    DecisionVerifier,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    SourceUseRefusal,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.published_license import (
    PublishedLicenseGrant,
)

from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from ...swedish_source_use.neotoma_public import _POLICY_SHA256, _POLICY_URL
from .policy_time import require_reviewed_policy_time

QUERY_PURPOSE = "swedish-source-occurrence-query-membership"
QUERY_URL = "https://api.neotomadb.org/v2.0/data/datasets?gpid=5392&datasettype=pollen&limit=500"
QUERY_FILE = "neotoma-sweden-datasets-current.json"


def assess_query_membership(
    *,
    policy: bytes,
    source_manifest: bytes,
    trusted_manifest_sha256: str,
    trusted_query_sha256: str,
    load_query: Callable[[], bytes],
    reviewer_records: Sequence[DecisionRecord] = (),
    verify_reviewer: DecisionVerifier | None = None,
) -> InternalResult:
    """Authorize only query-entry ordinals and native site IDs, not geography.

    The separately pinned HTTPS source manifest is acquisition evidence, not a
    network signature. Query membership is not a country or physical-owner fact.
    """
    if not isinstance(policy, bytes) or sha256(policy).hexdigest() != _POLICY_SHA256:
        raise ValueError("Neotoma policy differs from its reviewed edition")
    if (
        not isinstance(source_manifest, bytes)
        or not isinstance(trusted_manifest_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", trusted_manifest_sha256) is None
        or sha256(source_manifest).hexdigest() != trusted_manifest_sha256
        or not isinstance(trusted_query_sha256, str)
        or re.fullmatch(r"[0-9a-f]{64}", trusted_query_sha256) is None
    ):
        raise ValueError("Query source manifest identity differs")
    manifest = decode_neotoma_source(source_manifest)
    rows = manifest.get("sources")
    if (
        manifest.get("schema_version") != "swedish-cohort-metadata-source.v1"
        or not isinstance(rows, list)
        or any(not isinstance(row, dict) for row in rows)
    ):
        raise ValueError("Query source manifest is malformed")
    matches = [row for row in rows if row.get("file") == QUERY_FILE]
    if (
        len(matches) != 1
        or matches[0].get("url") != QUERY_URL
        or type(matches[0].get("http_status")) is not int
        or matches[0]["http_status"] != 200
        or matches[0].get("sha256") != trusted_query_sha256
        or type(matches[0].get("bytes")) is not int
        or matches[0]["bytes"] <= 0
    ):
        raise ValueError("Query source capture or edition differs")
    require_reviewed_policy_time(manifest.get("captured_at_utc"))
    source = SourceIdentity(
        "neotoma:query:sweden-pollen:gpid:5392",
        trusted_manifest_sha256,
        trusted_query_sha256,
    )
    context = {
        "attribution": "required",
        "field_scope": "query-occurrence-ordinal-and-native-site-identity",
        "license": "CC-BY-4.0",
        "output": "private",
        "raw_coordinate_export": "forbidden",
    }
    conditions = tuple(sorted(context.items()))
    requirements = (
        ("metadata", "analysis"),
        ("metadata", "internal"),
        ("metadata", "derivative"),
        ("exports", "internal"),
    )
    requested_series = {
        UseRequest(source, kind, use, QUERY_PURPOSE).series
        for kind, use in requirements
    }
    if any(
        record.state == "allow"
        and record.request.series in requested_series
        and any(
            dict(record.conditions).get(key) != value for key, value in context.items()
        )
        for record in reviewer_records
    ):
        raise SourceUseRefusal("Authority does not bind the exact query field scope")
    grants = tuple(
        PublishedLicenseGrant(
            f"neotoma-query:{kind}:{use}:{QUERY_PURPOSE}",
            "Neotoma Paleoecology Database",
            _POLICY_URL,
            _POLICY_SHA256,
            trusted_manifest_sha256,
            UseRequest(source, kind, use, QUERY_PURPOSE),
            conditions,
        )
        for kind, use in requirements
    )

    def project(captured: Mapping[str, bytes]) -> dict[str, Any]:
        query_raw = captured[source.native_key]
        if len(query_raw) != matches[0]["bytes"]:
            raise ValueError("Query byte count differs from captured evidence")
        query = decode_neotoma_source(query_raw)
        entries = query.get("data")
        if query.get("status") != "success" or not isinstance(entries, list):
            raise ValueError("Query source response is unavailable")
        result = []
        for index, entry in enumerate(entries):
            if not isinstance(entry, dict) or not isinstance(entry.get("site"), dict):
                raise ValueError("Query occurrence lacks its source site")
            site = entry["site"]
            for owner in (query, entry, site):
                if any(
                    key.casefold()
                    in {
                        "embargo",
                        "embargoed",
                        "embargo_until",
                        "restricted",
                        "access_restriction",
                    }
                    and value is not None
                    and value is not False
                    for key, value in owner.items()
                ):
                    raise ValueError("Query occurrence carries an access restriction")
            projection = {
                "source_index": index,
                "source_site_id": positive_native_id(site.get("siteid")),
            }
            result.append(
                {
                    **projection,
                    "occurrence_sha256": sha256(
                        native_json_text(projection).encode()
                    ).hexdigest(),
                }
            )
        return {"query_sha256": trusted_query_sha256, "occurrences": result}

    return materialize_internal(
        MaterializationPlan((source,), ("metadata",), QUERY_PURPOSE),
        tuple(reviewer_records),
        context=context,
        verify=verify_reviewer,
        license_grants=grants,
        verify_license=lambda grant: grant in grants,
        additional_requirements=requirements[2:],
        load_source=lambda _: load_query(),
        compute=project,
    )
