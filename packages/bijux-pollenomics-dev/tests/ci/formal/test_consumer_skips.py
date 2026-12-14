"""Reject lost consumer coverage while retaining declared optional inputs."""

from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_skips import (
    ALLOWED_SKIP_REASONS,
    validate_declared_skips,
)


def _report(node: str, *, reason: str | None, kind: str = "pytest.skip") -> bytes:
    suite = ElementTree.Element("testsuite")
    case = ElementTree.SubElement(suite, "testcase", classname="test", name="test_case")
    props = ElementTree.SubElement(case, "properties")
    ElementTree.SubElement(props, "property", name="formal_nodeid", value=node)
    if reason is not None:
        ElementTree.SubElement(case, "skipped", {"type": kind, "message": reason})
    return ElementTree.tostring(suite)


@pytest.mark.parametrize("node,reason", list(ALLOWED_SKIP_REASONS.items()))
def test_declared_optional_source_skip_is_accepted(node: str, reason: str) -> None:
    validate_declared_skips(_report(node, reason=reason))
    validate_declared_skips(_report(node, reason=None))


def test_undeclared_or_changed_skip_is_refused() -> None:
    node, reason = next(iter(ALLOWED_SKIP_REASONS.items()))
    for report in (
        _report("tests/example.py::test_unexpected", reason="source missing"),
        _report(node, reason="a different source is missing"),
        _report(node, reason=reason, kind="pytest.xfail"),
    ):
        with pytest.raises(ValueError, match="Undeclared consumer skip"):
            validate_declared_skips(report)


def test_duplicate_skip_outcomes_are_refused() -> None:
    node, reason = next(iter(ALLOWED_SKIP_REASONS.items()))
    suite = ElementTree.fromstring(_report(node, reason=reason))
    ElementTree.SubElement(
        suite[0], "skipped", {"type": "pytest.skip", "message": reason}
    )
    with pytest.raises(ValueError, match="ambiguous skip"):
        validate_declared_skips(ElementTree.tostring(suite))
