"""Exercise a synthetic internal-only source and scan scoped public surfaces."""

from __future__ import annotations

import base64
import hashlib
from typing import Any

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    MaterializationPlan,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.publication import public_surfaces


def run_controlled_export() -> tuple[dict[str, Any], dict[str, bytes], int]:
    """Return a synthetic test receipt; never assert actual source permission."""
    payloads = {
        "synthetic-private-source": b"synthetic-sensitive-count:864209753",
        "synthetic-second-source": b"synthetic-support:11",
    }
    sources = tuple(
        SourceIdentity(
            key,
            hashlib.sha256(("revision:" + key).encode()).hexdigest(),
            hashlib.sha256(value).hexdigest(),
        )
        for key, value in payloads.items()
    )
    plan = MaterializationPlan(sources, ("counts",), "synthetic-policy-control")
    records = [
        DecisionRecord(
            f"{source.native_key}:{data_class}:{use}",
            UseRequest(source, data_class, use, plan.purpose),
            "allow",
            "synthetic-preparer",
            "synthetic-reviewer",
            "independent_reviewer",
            "synthetic-evidence-only",
        )
        for source in sources
        for data_class, use in (
            ("counts", "analysis"),
            ("counts", "internal"),
            ("counts", "derivative"),
        )
    ]

    def verifier(record: DecisionRecord) -> bool:
        return record.evidence_reference == "synthetic-evidence-only"

    result = materialize_internal(
        plan,
        records,
        context={},
        verify=verifier,
        load_source=lambda source: payloads[source.native_key],
        compute=lambda captured: (
            int(captured[sources[0].native_key].split(b":")[1])
            + int(captured[sources[1].native_key].split(b":")[1])
        ),
    )
    surfaces = public_surfaces(
        result,
        records,
        context={},
        output_data_class="derived_cover",
        verify=verifier,
        coordinates=(19.987654, 67.876543),
    )
    protected = [
        *payloads.keys(),
        *(value.decode() for value in payloads.values()),
        str(result.value),
        "19.987654",
        "67.876543",
    ]
    needles = {
        variant
        for item in protected
        for variant in (item.encode(), base64.b64encode(item.encode()))
    }
    leaks = {
        name: sum(needle in data for needle in needles)
        for name, data in surfaces.items()
    }
    if any(leaks.values()):
        raise ValueError("Synthetic restricted content appeared in public surfaces")
    receipt = {
        "synthetic_only": True,
        "actual_source_permissions_assessed": False,
        "scope": "Scoped status-card surfaces only; other exporters are not covered.",
        "internal_result_materialized": True,
        "public_status": "withheld",
        "surface_sha256": {
            name: hashlib.sha256(data).hexdigest()
            for name, data in sorted(surfaces.items())
        },
        "leak_counts": leaks,
    }
    return receipt, surfaces, int(result.value)
