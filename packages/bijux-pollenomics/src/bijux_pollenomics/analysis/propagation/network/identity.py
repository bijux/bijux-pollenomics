"""Deterministic propagation identifiers and digests."""

from __future__ import annotations

import hashlib


def _stable_id(prefix: str, *values: str) -> str:
    return f"{prefix}:{_stable_digest(*values)[:24]}"


def _stable_digest(*values: str) -> str:
    digest = hashlib.sha256()
    for value in values:
        if "\0" in value:
            raise ValueError("propagation identity components must not contain NUL")
        digest.update(value.encode("utf-8"))
        digest.update(b"\0")
    return digest.hexdigest()


def _configuration_digest(
    scenario, source_digest: str, target_digest: str, contract: str
) -> str:
    """Bind current evaluation identity to exact thresholds and declared units."""
    if contract == "1.0.0":
        return _stable_digest(scenario.scenario_id, source_digest, target_digest)
    if contract != "2.0.0":
        raise ValueError("unsupported propagation identity contract")
    distance = scenario.maximum_distance_km.as_integer_ratio()
    lag = scenario.maximum_lag_years.as_integer_ratio()
    return _stable_digest(
        "propagation-scenario-thresholds-v2",
        scenario.scenario_id,
        "km",
        str(distance[0]),
        str(distance[1]),
        "years",
        str(lag[0]),
        str(lag[1]),
        source_digest,
        target_digest,
    )
