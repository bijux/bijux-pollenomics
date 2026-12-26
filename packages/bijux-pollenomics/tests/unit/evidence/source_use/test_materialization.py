"""Separate source permissions gate internal access and public surfaces."""

import base64
from dataclasses import replace
import json

import pytest

from bijux_pollenomics.evidence.source_use.decisions import (
    DecisionRecord,
    SourceIdentity,
    UseRequest,
)
from bijux_pollenomics.evidence.source_use.materialization import (
    InternalResult,
    MaterializationPlan,
    SourceUseRefusal,
    materialize_internal,
)
from bijux_pollenomics.evidence.source_use.publication import public_surfaces


def decision(source, data_class, use):
    request = UseRequest(source, data_class, use, "controlled-research")
    return DecisionRecord(
        f"{source.native_key}:{data_class}:{use}",
        request,
        "allow",
        "preparer",
        "reviewer",
        "independent_reviewer",
        "controlled-evidence",
    )


def verify(_record):
    return True


def test_missing_or_unverified_decisions_refuse_before_loading():
    source = SourceIdentity("private-source", "a" * 64, "b" * 64)
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    calls = []

    def loader():
        calls.append("opened")
        return 3

    records = [
        decision(source, "counts", "analysis"),
        decision(source, "counts", "internal"),
    ]
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            plan, records, context={}, verify=None, load_and_compute=loader
        )
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            plan, records[:1], context={}, verify=verify, load_and_compute=loader
        )
    assert not calls
    result = materialize_internal(
        plan, records, context={}, verify=verify, load_and_compute=loader
    )
    assert result.value == 3 and calls == ["opened"]
    with pytest.raises(SourceUseRefusal):
        InternalResult(plan, 3)
    stale = MaterializationPlan(
        (replace(source, evidence_sha256="c" * 64),), ("counts",), "controlled-research"
    )
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            stale, records, context={}, verify=verify, load_and_compute=loader
        )
    assert calls == ["opened"]


def test_restricted_composite_is_internal_but_public_surfaces_reveal_no_input():
    first = SourceIdentity("private-identifier-LEAKME", "a" * 64, "b" * 64)
    second = SourceIdentity("second-source", "c" * 64, "d" * 64)
    plan = MaterializationPlan((first, second), ("counts",), "controlled-research")
    records = [
        decision(src, "counts", use)
        for src in plan.sources
        for use in ("analysis", "internal", "derivative")
    ]
    calls = []
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            plan,
            records[:-1],
            context={},
            verify=verify,
            load_and_compute=lambda: calls.append("opened"),
        )
    assert not calls
    internal = materialize_internal(
        plan, records, context={}, verify=verify, load_and_compute=lambda: 987654321.125
    )
    records += [
        decision(first, "derived_cover", "public"),
        decision(first, "exports", "public"),
    ]
    files = public_surfaces(
        internal,
        records,
        context={"note": "private-secret-LEAKME"},
        verify=verify,
        coordinates=(19.987654, 67.876543),
    )
    assert set(files) == {
        "status.csv",
        "summary.svg",
        "thumbnail.svg",
        "card.html",
        "map.geojson",
        "embedded.json",
        "archive-metadata.json",
        "release.txt",
    }
    for contents in files.values():
        for secret in (
            b"LEAKME",
            b"987654321.125",
            b"19.987654",
            b"67.876543",
            base64.b64encode(b"private-secret-LEAKME"),
        ):
            assert secret not in contents
    assert json.loads(files["embedded.json"]) == {"status": "withheld", "value": None}
    assert json.loads(files["map.geojson"])["features"] == []


def test_public_numeric_result_and_coordinates_require_separate_decisions():
    source = SourceIdentity("site", "a" * 64, "b" * 64)
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    records = [decision(source, "counts", use) for use in ("analysis", "internal")]
    result = materialize_internal(
        plan, records, context={}, verify=verify, load_and_compute=lambda: 0
    )
    records += [
        decision(source, "derived_cover", "public"),
        decision(source, "exports", "public"),
    ]
    files = public_surfaces(
        result, records, context={}, verify=verify, coordinates=(20.0, 60.0)
    )
    assert json.loads(files["embedded.json"]) == {"status": "available", "value": 0}
    assert not json.loads(files["map.geojson"])["features"]
    records += [
        decision(source, "maps", "public"),
        decision(source, "coordinates", "public"),
        decision(source, "coordinates", "coordinate"),
    ]
    files = public_surfaces(
        result, records, context={}, verify=verify, coordinates=(20.0, 60.0)
    )
    assert json.loads(files["map.geojson"])["features"][0]["geometry"][
        "coordinates"
    ] == [20.0, 60.0]
    invalid = materialize_internal(
        plan, records, context={}, verify=verify, load_and_compute=lambda: True
    )
    with pytest.raises(ValueError, match="finite numeric"):
        public_surfaces(invalid, records, context={}, verify=verify)
