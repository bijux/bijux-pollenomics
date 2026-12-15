"""Verify that cost hints use complete, successful shard observations."""

import json
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, fromstring, tostring

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_cost_profile import cost_hints, read_run


def _run(root: Path) -> None:
    assignments = [["suite.py::test_a", "suite.py::test_b"], ["suite.py::test_c"]]
    plan = {
        "nodes": ["suite.py::test_a", "suite.py::test_b", "suite.py::test_c"],
        "assignments": assignments,
    }
    for index, nodes in enumerate(assignments):
        shard = root / f"formal-consumer-{index}"
        shard.mkdir(parents=True)
        (shard / "plan.json").write_text(json.dumps(plan))
        suite = Element("testsuite")
        for node in nodes:
            case = SubElement(
                suite,
                "testcase",
                name=node,
                classname="suite",
                time="4" if node == "suite.py::test_a" else "1",
            )
            props = SubElement(case, "properties")
            SubElement(props, "property", name="formal_nodeid", value=node)
            if node == "suite.py::test_b":
                SubElement(case, "skipped")
        (shard / "junit.xml").write_bytes(tostring(suite))


def test_complete_runs_generate_rounded_costs(tmp_path: Path) -> None:
    _run(tmp_path)
    observed = read_run(tmp_path)
    assert observed == {"suite.py::test_a": 4, "suite.py::test_c": 1}
    assert cost_hints([observed, {"suite.py::test_a": 6, "suite.py::test_c": 1}]) == {
        "suite.py::test_a": 50
    }
    with pytest.raises(ValueError, match="two"):
        cost_hints([observed])


def test_missing_or_failed_shards_are_rejected(tmp_path: Path) -> None:
    _run(tmp_path)
    report = tmp_path / "formal-consumer-1" / "junit.xml"
    raw = report.read_text()
    report.write_text(raw.replace("</testcase>", "<failure /></testcase>"))
    with pytest.raises(ValueError, match="failed"):
        read_run(tmp_path)
    report.write_text(
        raw.replace('value="suite.py::test_c"', 'value="suite.py::test_a"')
    )
    with pytest.raises(ValueError, match="duplicate"):
        read_run(tmp_path)
    report.write_text(raw)
    (tmp_path / "formal-consumer-1" / "plan.json").write_text("{}")
    with pytest.raises(ValueError, match="different plans"):
        read_run(tmp_path)
    incomplete = {
        "nodes": [
            "suite.py::test_a",
            "suite.py::test_b",
            "suite.py::test_c",
            "suite.py::test_d",
        ],
        "assignments": [
            ["suite.py::test_a", "suite.py::test_b"],
            ["suite.py::test_c"],
            ["suite.py::test_d"],
        ],
    }
    for index in (0, 1):
        (tmp_path / f"formal-consumer-{index}" / "plan.json").write_text(
            json.dumps(incomplete)
        )
    with pytest.raises(ValueError, match="incomplete"):
        read_run(tmp_path)


def test_cost_evidence_rejects_conflicting_properties_and_summaries(
    tmp_path: Path,
) -> None:
    _run(tmp_path)
    report = tmp_path / "formal-consumer-1" / "junit.xml"
    original = report.read_bytes()
    suite = fromstring(original)
    properties = suite.find("./testcase/properties")
    assert properties is not None
    SubElement(
        properties, "property", name="formal_nodeid", value="other.py::test_other"
    )
    report.write_bytes(tostring(suite))
    with pytest.raises(ValueError, match="exactly one"):
        read_run(tmp_path)
    suite = fromstring(original)
    suite.set("tests", "3")
    report.write_bytes(tostring(suite))
    with pytest.raises(ValueError, match="summary"):
        read_run(tmp_path)


def test_cost_hints_require_repeated_observation_of_the_same_tests() -> None:
    with pytest.raises(ValueError, match="same nonempty"):
        cost_hints([{"suite.py::test_a": 4}, {}])
    with pytest.raises(ValueError, match="same nonempty"):
        cost_hints([{}, {}])
