"""Exercise timings only after full-checkout and audit qualification."""

import hashlib
import json
from pathlib import Path
from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.formal import consumer_cost_profile as profile
from bijux_pollenomics_dev.ci.formal.consumer_aggregation import (
    validate_distributed_results,
)
from bijux_pollenomics_dev.ci.formal.consumer_cost_profile import (
    build_report,
    cost_hints,
    read_run,
)
from bijux_pollenomics_dev.ci.formal.consumer_shards import build_plan, encode_plan
from bijux_pollenomics_dev.ci.formal.consumer_skips import ALLOWED_SKIP_REASONS

HEAD = "a" * 40
BUILD = b'{"build":"verified"}'
DIGEST = hashlib.sha256(BUILD).hexdigest()
NODES = ("one.py::test_first", "two.py::test_second")
CHECKERS = ((NODES[0], "/proof/checker"),)


def make_run(
    root: Path, required: tuple[str, ...] = NODES, *, optional_skip: bool | None = None
) -> None:
    optional, reason = next(iter(ALLOWED_SKIP_REASONS.items()))
    collection = NODES if optional_skip is None else NODES + (optional,)
    plan = build_plan(
        head=HEAD,
        receipt_sha256=DIGEST,
        nodes=collection,
        required=required,
        checkers=CHECKERS,
        shard_count=2,
    )
    (root / "formal-audit").mkdir(parents=True)
    (root / "formal-audit/build.json").write_bytes(BUILD)
    (root / "formal-audit/audit.json").write_text(
        json.dumps({"status": "passed", "build_receipt": DIGEST})
    )
    (root / "formal-reference-plan").mkdir()
    (root / "formal-reference-plan/plan.json").write_bytes(encode_plan(plan))
    for index, nodes in enumerate(plan.assignments):
        folder = root / f"formal-consumer-{index}"
        folder.mkdir()
        (folder / "plan.json").write_bytes(encode_plan(plan))
        suite = ElementTree.Element("testsuite")
        for node in nodes:
            case = ElementTree.SubElement(
                suite, "testcase", classname="tests", name=node, time="4"
            )
            props = ElementTree.SubElement(case, "properties")
            ElementTree.SubElement(props, "property", name="formal_nodeid", value=node)
            if node == optional and optional_skip:
                ElementTree.SubElement(
                    case, "skipped", {"type": "pytest.skip", "message": reason}
                )
        (folder / "junit.xml").write_bytes(ElementTree.tostring(suite))
        (folder / "observation.json").write_text(
            json.dumps(
                {
                    "schema_version": "formal-consumer-observation.v2",
                    "plan_digest": plan.digest,
                    "head": HEAD,
                    "receipt_sha256": DIGEST,
                    "shard": index,
                    "observed": [list(pair) for pair in CHECKERS if pair[0] in nodes],
                }
            )
        )


def test_complete_evidence_produces_seconds_and_decisecond_hints(
    tmp_path: Path,
) -> None:
    make_run(tmp_path)
    observed = read_run(tmp_path, head=HEAD)
    assert observed == dict.fromkeys(NODES, 4.0)
    assert cost_hints([observed, observed]) == dict.fromkeys(NODES, 40)
    with pytest.raises(ValueError, match="two"):
        cost_hints([observed])


@pytest.mark.parametrize("duration", ["1e1", "+1", " 1", "1 ", ".5", "9" * 41])
def test_advisory_profile_rejects_durations_outside_comparison_grammar(
    tmp_path: Path, duration: str
) -> None:
    make_run(tmp_path)
    path = tmp_path / "formal-consumer-0/junit.xml"
    suite = ElementTree.fromstring(path.read_bytes())
    suite[0].set("time", duration)
    path.write_bytes(ElementTree.tostring(suite))
    with pytest.raises(ValueError, match="duration"):
        read_run(tmp_path, head=HEAD)


@pytest.mark.parametrize(
    "change",
    [
        "wrong-head",
        "missing-worker",
        "extra-worker",
        "incomplete-plan",
        "wrong-reference",
        "tampered-audit",
        "missing-observation",
        "unexpected-skip",
        "invalid-duration",
        "changed-observation",
        "failed-test",
        "duplicate-plan-key",
        "duplicate-junit-property",
        "incorrect-summary",
        "duplicate-audit-key",
    ],
)
def test_unqualified_evidence_is_refused(tmp_path: Path, change: str) -> None:
    make_run(tmp_path)
    head = HEAD
    if change == "wrong-head":
        head = "b" * 40
    elif change == "missing-worker":
        (tmp_path / "formal-consumer-1").rename(tmp_path / "missing")
    elif change == "extra-worker":
        (tmp_path / "formal-consumer-2").mkdir()
    elif change == "incomplete-plan":
        (tmp_path / "formal-reference-plan/plan.json").write_text(
            json.dumps({"nodes": [NODES[0]], "assignments": [[NODES[0]]]})
        )
    elif change == "wrong-reference":
        full = build_plan(
            head=HEAD,
            receipt_sha256=DIGEST,
            nodes=NODES + ("three.py::test_missing",),
            required=NODES,
            checkers=CHECKERS,
            shard_count=2,
        )
        (tmp_path / "formal-reference-plan/plan.json").write_bytes(encode_plan(full))
    elif change == "tampered-audit":
        (tmp_path / "formal-audit/audit.json").write_text("{}")
    elif change == "duplicate-audit-key":
        (tmp_path / "formal-audit/audit.json").write_text(
            '{"status":"running","status":"passed","build_receipt":"' + DIGEST + '"}'
        )
    elif change == "missing-observation":
        (tmp_path / "formal-consumer-0/observation.json").unlink()
    elif change == "changed-observation":
        path = tmp_path / "formal-consumer-0/observation.json"
        observation = json.loads(path.read_bytes())
        observation["head"] = "b" * 40
        path.write_text(json.dumps(observation))
    elif change == "duplicate-plan-key":
        path = tmp_path / "formal-reference-plan/plan.json"
        path.write_bytes(
            path.read_bytes().replace(b"{", b'{"head":"' + b"a" * 40 + b'",', 1)
        )
    elif change in {
        "unexpected-skip",
        "invalid-duration",
        "failed-test",
        "duplicate-junit-property",
        "incorrect-summary",
    }:
        path = tmp_path / "formal-consumer-0/junit.xml"
        suite = ElementTree.fromstring(path.read_bytes())
        if change == "unexpected-skip":
            ElementTree.SubElement(suite[0], "skipped")
        elif change == "failed-test":
            ElementTree.SubElement(suite[0], "failure")
        elif change == "duplicate-junit-property":
            props = suite[0].find("properties")
            assert props is not None
            ElementTree.SubElement(
                props, "property", name="formal_nodeid", value=NODES[0]
            )
        elif change == "incorrect-summary":
            suite.set("tests", "9")
        else:
            suite[0].set("time", "NaN")
        path.write_bytes(ElementTree.tostring(suite))
    with pytest.raises((ValueError, OSError)):
        read_run(tmp_path, head=head)


def test_observation_sets_must_match() -> None:
    with pytest.raises(ValueError, match="same nonempty"):
        cost_hints([{"one.py::test_a": 4}, {}])


def test_declared_optional_skip_is_not_timed(tmp_path: Path) -> None:
    optional, reason = next(iter(ALLOWED_SKIP_REASONS.items()))
    nodes = NODES + (optional,)
    plan = build_plan(
        head=HEAD,
        receipt_sha256=DIGEST,
        nodes=nodes,
        required=NODES,
        checkers=CHECKERS,
        shard_count=2,
    )
    (tmp_path / "formal-audit").mkdir()
    (tmp_path / "formal-audit/build.json").write_bytes(BUILD)
    (tmp_path / "formal-audit/audit.json").write_text(
        json.dumps({"status": "passed", "build_receipt": DIGEST})
    )
    (tmp_path / "formal-reference-plan").mkdir()
    (tmp_path / "formal-reference-plan/plan.json").write_bytes(encode_plan(plan))
    for index, assigned in enumerate(plan.assignments):
        folder = tmp_path / f"formal-consumer-{index}"
        folder.mkdir()
        (folder / "plan.json").write_bytes(encode_plan(plan))
        suite = ElementTree.Element("testsuite")
        for node in assigned:
            case = ElementTree.SubElement(
                suite, "testcase", classname="tests", name=node, time="4"
            )
            props = ElementTree.SubElement(case, "properties")
            ElementTree.SubElement(props, "property", name="formal_nodeid", value=node)
            if node == optional:
                ElementTree.SubElement(
                    case, "skipped", {"type": "pytest.skip", "message": reason}
                )
        (folder / "junit.xml").write_bytes(ElementTree.tostring(suite))
        (folder / "observation.json").write_text(
            json.dumps(
                {
                    "schema_version": "formal-consumer-observation.v2",
                    "plan_digest": plan.digest,
                    "head": HEAD,
                    "receipt_sha256": DIGEST,
                    "shard": index,
                    "observed": [
                        list(pair) for pair in CHECKERS if pair[0] in assigned
                    ],
                }
            )
        )
    assert read_run(tmp_path, head=HEAD) == dict.fromkeys(NODES, 4.0)


def test_report_records_units_and_distinct_qualified_runs(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    make_run(first)
    make_run(second)
    report = build_report(HEAD, [("101:1", first), ("102:1", second)])
    assert report["checkout_sha"] == HEAD
    assert report["test_duration_unit"] == "seconds"
    assert report["weight_unit"] == "deciseconds"
    assert report["runs"] == [
        {"run_attempt": "101:1", "observed_tests": 2},
        {"run_attempt": "102:1", "observed_tests": 2},
    ]
    assert report["hints"] == dict.fromkeys(NODES, 40)


@pytest.mark.parametrize(
    "case",
    [
        "same-label",
        "same-run-other-attempt",
        "same-directory",
        "bad-label",
        "different-plan",
    ],
)
def test_report_rejects_non_independent_or_mismatched_inputs(
    tmp_path: Path, case: str
) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    make_run(first)
    make_run(second, (NODES[0],) if case == "different-plan" else NODES)
    inputs = [("101:1", first), ("102:1", second)]
    if case == "same-label":
        inputs[1] = ("101:1", second)
    elif case == "same-run-other-attempt":
        inputs[1] = ("101:2", second)
    elif case == "same-directory":
        inputs[1] = ("102:1", first)
    elif case == "bad-label":
        inputs[1] = ("0:1", second)
    elif case == "different-plan":
        assert read_run(second, head=HEAD) == dict.fromkeys(NODES, 4.0)
    with pytest.raises(ValueError):
        build_report(HEAD, inputs)


def test_report_reads_the_junit_bytes_that_passed_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    make_run(tmp_path)
    validate = validate_distributed_results
    path = tmp_path / "formal-consumer-0/junit.xml"

    def validate_then_change(
        *,
        head: str,
        build_receipt: bytes,
        audit_receipt: bytes,
        reference_plan: bytes,
        shards: tuple[tuple[bytes, bytes, bytes], ...],
    ) -> None:
        validate(
            head=head,
            build_receipt=build_receipt,
            audit_receipt=audit_receipt,
            reference_plan=reference_plan,
            shards=shards,
        )
        suite = ElementTree.fromstring(path.read_bytes())
        suite[0].set("time", "100000")
        path.write_bytes(ElementTree.tostring(suite))

    monkeypatch.setattr(profile, "validate_distributed_results", validate_then_change)
    assert read_run(tmp_path, head=HEAD) == dict.fromkeys(NODES, 4.0)


def test_report_refuses_different_successful_node_sets(tmp_path: Path) -> None:
    first, second = tmp_path / "first", tmp_path / "second"
    make_run(first, optional_skip=True)
    make_run(second, optional_skip=False)
    assert len(read_run(first, head=HEAD)) + 1 == len(read_run(second, head=HEAD))
    with pytest.raises(ValueError, match="same nonempty"):
        build_report(HEAD, [("101:1", first), ("102:1", second)])


def test_consistent_truncation_needs_an_authenticated_full_reference(
    tmp_path: Path,
) -> None:
    # A self-consistent, valid, shorter reference is indistinguishable here
    # from an authentic full-checkout collection; provenance is the caller's job.
    make_run(tmp_path)
    true_collection = NODES + ("three.py::test_missing",)
    reference = (tmp_path / "formal-reference-plan/plan.json").read_bytes()
    from bijux_pollenomics_dev.ci.formal.consumer_shards import parse_plan

    assert parse_plan(reference).nodes != true_collection
    assert read_run(tmp_path, head=HEAD) == dict.fromkeys(NODES, 4.0)
