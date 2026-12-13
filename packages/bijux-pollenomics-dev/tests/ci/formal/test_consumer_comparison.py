"""Reject incomplete or inconsistent serial-versus-shard evidence."""

from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_comparison import compare_results
from bijux_pollenomics_dev.ci.formal.consumer_shards import build_plan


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
