"""Reject incomplete or inconsistent serial-versus-shard evidence."""

import hashlib
import json
from pathlib import Path
import sys
from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_comparison import (
    compare_results,
    compare_timings,
    main,
)
from bijux_pollenomics_dev.ci.formal.consumer_shards import build_plan, encode_plan


def test_serial_shard_comparison_requires_exact_nodes_and_skip_postures() -> None:
    nodes = ("tests/a.py::Suite::test_one", "tests/b.py::test_two[x::y]")
    plan = build_plan(
        head="a" * 40,
        receipt_sha256="b" * 64,
        nodes=nodes,
        required=(nodes[0],),
        checkers=(),
        shard_count=2,
    )
    serial = b'<testsuite><testcase classname="tests.a.Suite" name="test_one"/><testcase classname="tests.b" name="test_two[x::y]"><skipped/></testcase></testsuite>'

    def shard(node: str, skipped: bool = False) -> bytes:
        case = ElementTree.Element("testcase", classname="test", name="test")
        properties = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(properties, "property", name="formal_nodeid", value=node)
        if skipped:
            ElementTree.SubElement(case, "skipped")
        suite = ElementTree.Element("testsuite")
        suite.append(case)
        return ElementTree.tostring(suite)

    shards = (shard(nodes[0]), shard(nodes[1], skipped=True))
    assert compare_results(plan, serial, shards) == {
        "test_count": 2,
        "skipped_count": 1,
    }
    with pytest.raises(ValueError, match="skip dispositions"):
        compare_results(plan, serial, (shards[0], shard(nodes[1])))
    with pytest.raises(ValueError, match="ordered collection"):
        compare_results(
            plan,
            serial.replace(
                b'<testcase classname="tests.a.Suite" name="test_one"/>', b""
            ),
            shards,
        )
    with pytest.raises(ValueError, match="assignment"):
        compare_results(plan, serial, (shards[0], shard(nodes[0])))
    with pytest.raises(ValueError, match="count"):
        compare_results(plan, serial, (shards[0],))
    skipped_required = serial.replace(
        b'<testcase classname="tests.a.Suite" name="test_one"/>',
        b'<testcase classname="tests.a.Suite" name="test_one"><skipped/></testcase>',
    )
    with pytest.raises(ValueError, match="Required test was skipped"):
        compare_results(plan, skipped_required, (shard(nodes[0], True), shards[1]))
    with pytest.raises(ValueError, match="summary differs"):
        compare_results(
            plan, serial.replace(b"<testsuite>", b'<testsuite tests="3">'), shards
        )


def test_timing_evidence_binds_durations_to_the_verified_population() -> None:
    nodes = ("tests/a.py::test_one", "tests/b.py::test_two")
    plan = build_plan(
        head="a" * 40,
        receipt_sha256="b" * 64,
        nodes=nodes,
        required=(nodes[0],),
        checkers=(),
        shard_count=2,
    )
    serial = b'<testsuite><testcase classname="tests.a" name="test_one" time="1.250"/><testcase classname="tests.b" name="test_two" time="0.004"><skipped/></testcase></testsuite>'

    def shard(node: str, duration: str, *, skipped: bool = False) -> bytes:
        suite = ElementTree.Element("testsuite")
        case = ElementTree.SubElement(
            suite, "testcase", classname="test", name="test", time=duration
        )
        properties = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(properties, "property", name="formal_nodeid", value=node)
        if skipped:
            ElementTree.SubElement(case, "skipped")
        return ElementTree.tostring(suite)

    shards = (shard(nodes[0], "0.700"), shard(nodes[1], "0.002", skipped=True))
    coverage, report = compare_timings(plan, serial, shards)
    assert coverage == {"test_count": 2, "skipped_count": 1}
    assert report == {
        "schema_version": "formal-consumer-timings.v1",
        "head": "a" * 40,
        "plan_digest": plan.digest,
        "cases": [
            {
                "node_sha256": hashlib.sha256(nodes[0].encode()).hexdigest(),
                "skipped": False,
                "serial_seconds": "1.250",
                "shard": 0,
                "sharded_seconds": "0.700",
            },
            {
                "node_sha256": hashlib.sha256(nodes[1].encode()).hexdigest(),
                "skipped": True,
                "serial_seconds": "0.004",
                "shard": 1,
                "sharded_seconds": "0.002",
            },
        ],
    }
    for invalid in ("", "NaN", "-1", " 1", "1e9", "9" * 41):
        with pytest.raises(ValueError, match="duration"):
            compare_timings(plan, serial, (shard(nodes[0], invalid), shards[1]))
    with pytest.raises(ValueError, match="duration"):
        compare_timings(plan, serial.replace(b' time="1.250"', b""), shards)
    with pytest.raises(ValueError, match="assignment"):
        compare_timings(plan, serial, (shard(nodes[1], "0.7"), shards[1]))


def test_timing_command_does_not_publish_a_failed_comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    node = "tests/a.py::test_one"
    plan = build_plan(
        head="a" * 40,
        receipt_sha256="b" * 64,
        nodes=(node,),
        required=(node,),
        checkers=(),
        shard_count=1,
    )
    plan_path, serial_path, shard_path, timing_path = (
        tmp_path / name
        for name in ("plan.json", "serial.xml", "shard.xml", "timings.json")
    )
    plan_path.write_bytes(encode_plan(plan))
    serial_path.write_text(
        '<testsuite><testcase classname="tests.a" name="test_one" time="2.000"/></testsuite>'
    )
    shard_path.write_text(
        '<testsuite><testcase classname="tests.a" name="test_one" time="1.000">'
        '<properties><property name="formal_nodeid" value="tests/a.py::test_one"/>'
        "</properties></testcase></testsuite>"
    )
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "comparison",
            "--plan",
            str(plan_path),
            "--serial",
            str(serial_path),
            "--shard",
            str(shard_path),
            "--timings",
            str(timing_path),
        ],
    )
    main()
    assert json.loads(capsys.readouterr().out) == {"test_count": 1, "skipped_count": 0}
    assert json.loads(timing_path.read_text())["cases"][0]["sharded_seconds"] == "1.000"
    timing_path.unlink()
    shard_path.write_text(shard_path.read_text().replace('time="1.000"', 'time="NaN"'))
    with pytest.raises(ValueError, match="duration"):
        main()
    assert not timing_path.exists()
    assert capsys.readouterr().out == ""


def test_four_worker_comparison_rejects_missing_or_duplicate_results() -> None:
    nodes = tuple(f"tests/a.py::test_{index}" for index in range(5))
    plan = build_plan(
        head="a" * 40,
        receipt_sha256="b" * 64,
        nodes=nodes,
        required=(nodes[0],),
        checkers=(),
        shard_count=4,
    )
    serial = ElementTree.Element("testsuite")
    shards = [ElementTree.Element("testsuite") for _ in plan.assignments]
    for index, node in enumerate(nodes):
        ElementTree.SubElement(
            serial, "testcase", classname="tests.a", name=f"test_{index}", time="1.000"
        )
        case = ElementTree.SubElement(
            shards[index % 4],
            "testcase",
            classname="tests.a",
            name=f"test_{index}",
            time="0.500",
        )
        properties = ElementTree.SubElement(case, "properties")
        ElementTree.SubElement(properties, "property", name="formal_nodeid", value=node)
    raw_serial = ElementTree.tostring(serial)
    raw_shards = tuple(ElementTree.tostring(shard) for shard in shards)
    coverage, timings = compare_timings(plan, raw_serial, raw_shards)
    assert coverage == {"test_count": 5, "skipped_count": 0}
    cases = timings["cases"]
    assert isinstance(cases, list) and len(cases) == 5
    with pytest.raises(ValueError, match="count"):
        compare_timings(plan, raw_serial, raw_shards[:-1])
    with pytest.raises(ValueError, match="assignment"):
        compare_timings(plan, raw_serial, (*raw_shards[:-1], raw_shards[0]))
