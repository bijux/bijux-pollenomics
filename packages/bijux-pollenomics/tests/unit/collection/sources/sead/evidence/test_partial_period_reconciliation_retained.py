"""Exercise the governed reconciliation against exact retained source inputs."""

from collections import Counter
import hashlib
import os
from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.sead.evidence.partial_period_reconciliation import (
    build_partial_period_reconciliation,
)


def test_governed_retained_partial_period_reconciliation():
    root_value = os.environ.get("BIJUX_SEAD_RECONCILIATION_DATA_ROOT")
    authority_value = os.environ.get("BIJUX_SEAD_RECONCILIATION_AUTHORITY_ROOT")
    if not root_value or not authority_value:
        pytest.skip(
            "exact retained SEAD data and historical authority are not configured"
        )
    root = Path(root_value)
    authority = Path(authority_value)
    if not root.is_absolute() or not authority.is_absolute():
        raise ValueError("SEAD retained source roots must be absolute")
    cache = root / "sead/raw/nordic_sites.json"
    lineage = root / "sead/normalized/source_lineage.json"
    old_cache = hashlib.sha256(cache.read_bytes()).hexdigest()
    old_lineage = hashlib.sha256(lineage.read_bytes()).hexdigest()
    assert (
        old_cache == "d864d2636763c76c8ffe51983a9e5c6f8d517a0aae33ea640635bd911f7960a6"
    )
    assert (
        old_lineage
        == "86d539d9a1a26ff39b61859f0d100e0afdbf8775c73207982f368b89e766f010"
    )
    result = build_partial_period_reconciliation(
        root,
        authority,
        lineage_sha256=old_lineage,
        cache_sha256=old_cache,
    )
    assert (result["claim_count"], result["site_count"]) == (323, 32)
    assert Counter(row["relative_age_id"] for row in result["claims"]) == {
        390: 173,
        452: 141,
        659: 6,
        1026: 1,
        1027: 1,
        1135: 1,
    }
    assert all(row["revised"]["time_start_bp"] is None for row in result["claims"])
    assert all(row["revised"]["time_end_bp"] is None for row in result["claims"])
    site = next(row for row in result["sites"] if row["site_id"] == 4519)
    assert site["previous"] == [1400, 1949]
    assert site["refreshed_baseline"] == [1400, 1400]
    assert site["revised"] == [None, None]
    assert hashlib.sha256(cache.read_bytes()).hexdigest() == old_cache
    assert hashlib.sha256(lineage.read_bytes()).hexdigest() == old_lineage
