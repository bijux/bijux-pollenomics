"""Separate source permissions gate internal access and public surfaces."""

import base64
from dataclasses import replace
from hashlib import sha256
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


def identity(key, content, revision="a"):
    return SourceIdentity(key, revision * 64, sha256(content).hexdigest())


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
    source = identity("private-source", b"3")
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    calls = []

    def loader(_source):
        calls.append("opened")
        return b"3"

    records = [
        decision(source, "counts", "analysis"),
        decision(source, "counts", "internal"),
    ]
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            plan,
            records,
            context={},
            verify=None,
            load_source=loader,
            compute=lambda _: 3,
        )
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            plan,
            records[:1],
            context={},
            verify=verify,
            load_source=loader,
            compute=lambda _: 3,
        )
    assert not calls
    result = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=loader,
        compute=lambda data: int(data["private-source"]),
    )
    assert result.value == 3 and calls == ["opened"]
    with pytest.raises(SourceUseRefusal):
        InternalResult(plan, 3)
    stale = MaterializationPlan(
        (replace(source, evidence_sha256="c" * 64),), ("counts",), "controlled-research"
    )
    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            stale,
            records,
            context={},
            verify=verify,
            load_source=loader,
            compute=lambda _: 3,
        )
    assert calls == ["opened"]


def test_mismatched_evidence_never_reaches_computation():
    source = identity("site", b"approved")
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    records = [decision(source, "counts", use) for use in ("analysis", "internal")]
    calls = []
    with pytest.raises(SourceUseRefusal, match="evidence differs"):
        materialize_internal(
            plan,
            records,
            context={},
            verify=verify,
            load_source=lambda _: b"changed",
            compute=lambda _: calls.append("computed"),
        )
    assert not calls


def test_restricted_composite_is_internal_but_public_surfaces_reveal_no_input():
    first = identity("private-identifier-LEAKME", b"private-secret-LEAKME")
    second = identity("second-source", b"second", revision="c")
    plan = MaterializationPlan((first, second), ("counts",), "controlled-research")
    records = [
        decision(src, "counts", use)
        for src in plan.sources
        for use in ("analysis", "internal", "derivative")
    ]
    content = {first.native_key: b"private-secret-LEAKME", second.native_key: b"second"}
    calls = []

    def load(src):
        calls.append(src.native_key)
        return content[src.native_key]

    with pytest.raises(SourceUseRefusal):
        materialize_internal(
            plan,
            records[:-1],
            context={},
            verify=verify,
            load_source=load,
            compute=lambda _: 987654321.125,
        )
    assert not calls
    internal = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=load,
        compute=lambda _: 987654321.125,
    )
    records += [
        decision(first, "derived_cover", "public"),
        decision(first, "exports", "public"),
    ]
    files = public_surfaces(
        internal,
        records,
        output_data_class="derived_cover",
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
    source = identity("site", b"0")
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    records = [decision(source, "counts", use) for use in ("analysis", "internal")]
    result = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=lambda _: b"0",
        compute=lambda _: 0,
    )
    records += [
        decision(source, "derived_cover", "public"),
        decision(source, "exports", "public"),
    ]
    files = public_surfaces(
        result,
        records,
        context={},
        output_data_class="derived_cover",
        verify=verify,
        coordinates=(20.0, 60.0),
    )
    assert json.loads(files["embedded.json"]) == {"status": "available", "value": 0}
    assert not json.loads(files["map.geojson"])["features"]
    records += [
        decision(source, "maps", "public"),
        decision(source, "coordinates", "public"),
        decision(source, "coordinates", "coordinate"),
    ]
    files = public_surfaces(
        result,
        records,
        context={},
        output_data_class="derived_cover",
        verify=verify,
        coordinates=(20.0, 60.0),
    )
    assert json.loads(files["map.geojson"])["features"][0]["geometry"][
        "coordinates"
    ] == [20.0, 60.0]
    invalid = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=lambda _: b"0",
        compute=lambda _: True,
    )
    with pytest.raises(ValueError, match="finite numeric"):
        public_surfaces(
            invalid,
            records,
            context={},
            output_data_class="derived_cover",
            verify=verify,
        )


def test_computation_receives_the_exact_immutable_captured_bytes():
    source = identity("site", b"reviewed")
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    records = [decision(source, "counts", use) for use in ("analysis", "internal")]

    def compute(captured):
        assert captured["site"] == b"reviewed"
        with pytest.raises(TypeError):
            captured["site"] = b"changed"
        return len(captured["site"])

    result = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=lambda _: b"reviewed",
        compute=compute,
    )
    assert result.value == 8
    with pytest.raises(SourceUseRefusal, match="evidence differs"):
        materialize_internal(
            plan,
            records,
            context={},
            verify=verify,
            load_source=lambda _: bytearray(b"reviewed"),
            compute=compute,
        )


def test_public_counts_do_not_require_a_cover_decision():
    source = identity("site", b"3")
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    records = [
        decision(source, "counts", use) for use in ("analysis", "internal", "public")
    ]
    records.append(decision(source, "exports", "public"))
    result = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=lambda _: b"3",
        compute=lambda _: 3,
    )
    counts = public_surfaces(
        result, records, context={}, output_data_class="counts", verify=verify
    )
    cover = public_surfaces(
        result, records, context={}, output_data_class="derived_cover", verify=verify
    )
    assert json.loads(counts["embedded.json"]) == {"status": "available", "value": 3}
    assert json.loads(cover["embedded.json"]) == {"status": "withheld", "value": None}
    with pytest.raises(ValueError, match="output data class"):
        public_surfaces(
            result, records, context={}, output_data_class="unknown", verify=verify
        )


def test_internal_result_detaches_mutable_output_from_callers():
    source = identity("site", b"3")
    plan = MaterializationPlan((source,), ("counts",), "controlled-research")
    records = [decision(source, "counts", use) for use in ("analysis", "internal")]
    value = {"sample": [3]}
    result = materialize_internal(
        plan,
        records,
        context={},
        verify=verify,
        load_source=lambda _: b"3",
        compute=lambda _: value,
    )
    value["sample"].append(4)
    exposed = result.value
    exposed["sample"].append(5)
    assert result.value == {"sample": [3]}
