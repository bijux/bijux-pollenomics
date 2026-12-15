"""Verify that cost hints use complete, successful shard observations."""

import json
from pathlib import Path
from xml.etree.ElementTree import Element, SubElement, tostring

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_cost_profile import cost_hints, read_run


def _run(root: Path) -> None:
    assignments = [["a", "b"], ["c"]]
    plan = {"nodes": ["a", "b", "c"], "assignments": assignments}
    for index, nodes in enumerate(assignments):
        shard = root / f"formal-consumer-{index}"
        shard.mkdir(parents=True)
        (shard / "plan.json").write_text(json.dumps(plan))
        suite = Element("testsuite")
        for node in nodes:
            case = SubElement(suite, "testcase", time="4" if node == "a" else "1")
            props = SubElement(case, "properties")
            SubElement(props, "property", name="formal_nodeid", value=node)
            if node == "b":
                SubElement(case, "skipped")
        (shard / "junit.xml").write_bytes(tostring(suite))


def test_complete_runs_generate_rounded_costs(tmp_path: Path) -> None:
    _run(tmp_path)
    observed = read_run(tmp_path)
    assert observed == {"a": 4, "c": 1}
    assert cost_hints([observed, {"a": 6, "c": 1}]) == {"a": 50}
    with pytest.raises(ValueError, match="two"):
        cost_hints([observed])


def test_missing_or_failed_shards_are_rejected(tmp_path: Path) -> None:
    _run(tmp_path)
    report = tmp_path / "formal-consumer-1" / "junit.xml"
    raw = report.read_text()
    report.write_text(raw.replace("</testcase>", "<failure /></testcase>"))
    with pytest.raises(ValueError, match="failed"):
        read_run(tmp_path)
    report.write_text(raw.replace('value="c"', 'value="a"'))
    with pytest.raises(ValueError, match="duplicate"):
        read_run(tmp_path)
    report.write_text(raw)
    (tmp_path / "formal-consumer-1" / "plan.json").write_text("{}")
    with pytest.raises(ValueError, match="different plans"):
        read_run(tmp_path)
    incomplete = {
        "nodes": ["a", "b", "c", "d"],
        "assignments": [["a", "b"], ["c"], ["d"]],
    }
    for index in (0, 1):
        (tmp_path / f"formal-consumer-{index}" / "plan.json").write_text(
            json.dumps(incomplete)
        )
    with pytest.raises(ValueError, match="incomplete"):
        read_run(tmp_path)
