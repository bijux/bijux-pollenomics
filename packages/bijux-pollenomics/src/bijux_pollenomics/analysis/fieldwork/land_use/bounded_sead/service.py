"""Read pinned fieldwork evidence and derive an unaccepted bounded sensitivity."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.materialization.models import producer_identity
from bijux_pollenomics.collection.sources.sead.acquisition.admission import (
    read_materialized_sead_full_evidence_admission,
)
from bijux_pollenomics.collection.sources.sead.acquisition.governed import (
    governed_sead_expected_identity,
)
from bijux_pollenomics.collection.sources.sead.evidence.bounded_chronology import (
    build_bounded_chronology_product,
    read_bounded_chronology_product,
    validate_bounded_chronology_product,
)
from bijux_pollenomics.evidence.sources.sead import SEAD_GOVERNED_EVIDENCE_RUN_ID

from .comparison import classify_groups, summarize_rows

PINS = {
    "data/sead/normalized/nordic_temporal_evidence.geojson": "4baba82c1a2ede8fda974d05641ee21ff7d7e4e6ddcfddec4c85d54b8f0e2f58",
    "data/sead/normalized/chronology_claims.json": "8699d529912a90affd546b6a357fca1015fe2dda81621667286e6e95c537a470",
    "docs/report/countries/sweden/sweden_land_use_synthesis_v66.csv": "a534469cf5f411bd8b017b307f94784918df070e9c5d5005f1a03b0a966ed3d5",
}
_BOUNDED_SHA256 = "8e4092a235d79930af122638c6a3d3766d7028243e474e972431e2e5fdaad9c6"
_EPOCH_FIELDS = (
    "source_run_id",
    "source_scope_id",
    "source_build_id",
    "acquisition_manifest_sha256",
    "acquisition_bundle_sha256",
    "country_decisions_sha256",
    "table_payload_sha256",
    "claim_count",
)


def read_pinned(path: Path, expected: str) -> bytes:
    """Read bounded local bytes and refuse an unexpected digest."""
    if not path.is_file() or path.stat().st_size > 128 * 1024 * 1024:
        raise ValueError(
            f"SEAD sensitivity source is missing or unbounded: {path.name}"
        )
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"SEAD sensitivity source identity differs: {path.name}")
    return raw


def build_sensitivity(
    repository: Path,
    *,
    historical_boundary_root: Path,
    retained_bounded_product: Path | None = None,
) -> dict[str, Any]:
    """Derive the retained Sweden comparison without publishing or modifying sources.

    Hashes bind specific read bytes and the bounded output, not loaded code or an
    atomic multi-file snapshot. The source admission is not a producer receipt.
    An explicitly supplied product must reproduce the pinned historical bytes
    and pass whole-product validation before it can serve the same comparison.
    """
    root = Path(repository).absolute()
    data = root / "data"
    source_identity = producer_identity()
    source_files = source_identity.get("files")
    source_sha256 = source_identity.get("sha256")
    if not isinstance(source_files, list) or not isinstance(source_sha256, str):
        raise ValueError("SEAD sensitivity host source identity is invalid")
    captured = {path: read_pinned(root / path, digest) for path, digest in PINS.items()}
    features_json = json.loads(
        captured["data/sead/normalized/nordic_temporal_evidence.geojson"]
    )
    retained = json.loads(captured["data/sead/normalized/chronology_claims.json"])
    rows = list(
        csv.DictReader(
            io.StringIO(
                captured[
                    "docs/report/countries/sweden/sweden_land_use_synthesis_v66.csv"
                ].decode("utf-8"),
                newline="",
            )
        )
    )
    if (
        not isinstance(features_json, dict)
        or features_json.get("type") != "FeatureCollection"
        or not isinstance(features_json.get("features"), list)
    ):
        raise ValueError("SEAD temporal feature collection differs")
    if (
        not isinstance(retained, dict)
        or retained.get("schema_version") != "sead-chronology-claim-bundle.v1"
        or not isinstance(retained.get("claims"), list)
    ):
        raise ValueError("SEAD retained chronology schema differs")
    retained_payload = (
        read_pinned(retained_bounded_product, _BOUNDED_SHA256)
        if retained_bounded_product is not None
        else None
    )
    expected = governed_sead_expected_identity(
        data, historical_country_authority_root=historical_boundary_root
    )
    snapshot = read_materialized_sead_full_evidence_admission(
        data / "sead/raw/acquisitions" / SEAD_GOVERNED_EVIDENCE_RUN_ID,
        expected_identity=expected,
    )
    if retained_payload is None:
        manifest, bounded = build_bounded_chronology_product(snapshot)
        validate_bounded_chronology_product(manifest, bounded)
        product_origin = "source_replay"
    else:
        manifest, bounded = read_bounded_chronology_product(retained_payload)
        product_origin = "retained_pinned_product"
    if manifest.get("claim_bundle_sha256") != _BOUNDED_SHA256 or any(
        field not in retained
        or field not in bounded
        or retained[field] != bounded[field]
        for field in _EPOCH_FIELDS
    ):
        raise ValueError("SEAD bounded source epoch or product identity differs")
    bounded_rows = bounded.get("claims")
    if not isinstance(bounded_rows, list):
        raise ValueError("SEAD bounded chronology claims are missing")
    groups = classify_groups(
        features_json["features"], retained["claims"], bounded_rows
    )
    compared = summarize_rows(rows, groups)
    for path, digest in PINS.items():
        read_pinned(root / path, digest)
    if retained_bounded_product is not None:
        read_pinned(retained_bounded_product, _BOUNDED_SHA256)
    if producer_identity() != source_identity:
        raise ValueError("SEAD sensitivity host source identity changed")
    return {
        "schema_version": "sweden-fieldwork-bounded-sead-sensitivity.v1",
        "chronology_policy": "bounded-v2",
        "input_sha256": dict(PINS),
        "bounded_claim_bundle_sha256": _BOUNDED_SHA256,
        "bounded_product_origin": product_origin,
        "host_python_source_sha256": source_sha256,
        "host_python_source_files": len(source_files),
        "feature_population": {
            "legacy_features": len(features_json["features"]),
            "bounded_eligible_groups": len(groups["eligible"]),
            "bounded_held_groups": len(groups["held"]),
        },
        "target_window_count": len(compared),
        "scope": (
            "The population is the retained legacy numeric SEAD feature layer, not "
            "all SEAD chronology claims. Eligible interior means numeric interval "
            "overlap under the bounded policy, not observed sample membership. "
            "Legacy rows are retained reference counts. Held legacy-anchor overlap uses "
            "the old point-shaped interval solely to explain a legacy count; it does "
            "not locate the one-sided date in that window. Held spatial groups have "
            "unknown temporal membership. Boundary-only eligible groups remain "
            "ambiguous because source endpoint inclusion is not established. Site "
            "counts in different categories may overlap and are not additive."
        ),
        "identity_limitations": (
            "Normalized input bytes are checked before and after calculation and "
            "the acquisition is admitted into immutable memory, but this is not an "
            "atomic multi-file read, producer-code receipt, or source reauthentication."
        ),
        "rights_and_use": (
            "Derived archaeology context only; no source-use rights, ecological "
            "validation or event admission is established."
        ),
        "rows": compared,
    }
