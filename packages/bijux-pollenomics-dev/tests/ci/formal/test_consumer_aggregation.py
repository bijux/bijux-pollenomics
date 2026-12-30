"""Exercise distributed evidence against an independently completed audit."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import subprocess
import sys
from typing import Any
from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_aggregation import (
    validate_distributed_results,
)
from bijux_pollenomics_dev.ci.formal.consumer_shards import (
    CURRENT_PLACEMENT,
    PLAN_MULTI_CHECKER,
    PLAN_SINGLE_CHECKER,
    RETAINED_PLACEMENT,
    build_plan,
    encode_plan,
)

HEAD = "a" * 40
BUILD = b'{"build":"verified"}'
DIGEST = hashlib.sha256(BUILD).hexdigest()
NODES = ("one.py::test_first", "two.py::test_second")
CHECKERS = ((NODES[0], "/proof/checker"),)


def evidence(
    required: tuple[str, ...] = NODES,
    placement: str = CURRENT_PLACEMENT,
    schema: str | None = None,
) -> tuple[bytes, tuple[tuple[bytes, bytes, bytes], ...]]:
    plan = build_plan(
        head=HEAD,
        receipt_sha256=DIGEST,
        nodes=NODES,
        required=required,
        checkers=CHECKERS,
        shard_count=2,
        placement=placement,
        schema=schema,
    )
    shards = []
    for index, nodes in enumerate(plan.assignments):
        suite = ElementTree.Element("testsuite")
        for node in nodes:
            case = ElementTree.SubElement(
                suite, "testcase", classname="tests", name=node
            )
            props = ElementTree.SubElement(case, "properties")
            ElementTree.SubElement(props, "property", name="formal_nodeid", value=node)
        observation = json.dumps(
            {
                "schema_version": (
                    "formal-consumer-observation.v1"
                    if plan.schema != PLAN_MULTI_CHECKER
                    else "formal-consumer-observation.v2"
                ),
                "plan_digest": plan.digest,
                "head": HEAD,
                "receipt_sha256": DIGEST,
                "shard": index,
                "observed": [list(pair) for pair in CHECKERS if pair[0] in nodes],
            }
        ).encode()
        shards.append((encode_plan(plan), ElementTree.tostring(suite), observation))
    audit = json.dumps({"status": "passed", "build_receipt": DIGEST}).encode()
    return audit, tuple(shards)


def test_all_shards_are_bound_to_the_audited_build() -> None:
    audit, shards = evidence()
    validate_distributed_results(
        head=HEAD,
        build_receipt=BUILD,
        audit_receipt=audit,
        reference_plan=shards[0][0],
        shards=shards,
    )


def test_mixed_placement_epochs_fail_aggregation() -> None:
    audit, current = evidence()
    _, retained = evidence(placement=RETAINED_PLACEMENT)
    with pytest.raises(ValueError, match="disagree"):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=current[0][0],
            shards=(current[0], retained[1]),
        )


def test_current_gate_refuses_complete_retained_placement() -> None:
    audit, retained = evidence(placement=RETAINED_PLACEMENT)
    validate_distributed_results(
        head=HEAD,
        build_receipt=BUILD,
        audit_receipt=audit,
        reference_plan=retained[0][0],
        shards=retained,
    )
    with pytest.raises(ValueError, match="placement profile"):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=retained[0][0],
            shards=retained,
            expected_placement=CURRENT_PLACEMENT,
        )


def test_current_gate_refuses_earlier_single_checker_epoch() -> None:
    audit, retained = evidence(schema=PLAN_SINGLE_CHECKER)
    validate_distributed_results(
        head=HEAD,
        build_receipt=BUILD,
        audit_receipt=audit,
        reference_plan=retained[0][0],
        shards=retained,
    )
    with pytest.raises(ValueError, match="plan schema"):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=retained[0][0],
            shards=retained,
            expected_schema=PLAN_MULTI_CHECKER,
        )


@pytest.mark.parametrize(
    "placement,schema,reason",
    [
        (RETAINED_PLACEMENT, None, "Consumer placement profile differs"),
        (CURRENT_PLACEMENT, PLAN_SINGLE_CHECKER, "Consumer plan schema differs"),
    ],
)
def test_current_aggregate_cli_rejects_earlier_plan_epochs(
    tmp_path: Path, placement: str, schema: str | None, reason: str
) -> None:
    audit, retained = evidence(placement=placement, schema=schema)
    audit_dir = tmp_path / "audit"
    audit_dir.mkdir()
    (audit_dir / "build.json").write_bytes(BUILD)
    (audit_dir / "audit.json").write_bytes(audit)
    reference = tmp_path / "reference.json"
    reference.write_bytes(retained[0][0])
    command = [
        sys.executable,
        "-m",
        "bijux_pollenomics_dev.ci.formal.consumer_aggregation",
        "--head",
        HEAD,
        "--audit",
        str(audit_dir),
        "--reference",
        str(reference),
    ]
    for index, (plan, junit, observation) in enumerate(retained):
        folder = tmp_path / f"shard-{index}"
        folder.mkdir()
        (folder / "plan.json").write_bytes(plan)
        (folder / "junit.xml").write_bytes(junit)
        (folder / "observation.json").write_bytes(observation)
        command.extend(("--shard", str(folder)))
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode != 0
    assert reason in result.stderr


@pytest.mark.parametrize(
    "change",
    [
        "missing",
        "duplicate",
        "stale_build",
        "failed_audit",
        "changed_head",
        "missing_checker",
        "failed_test",
        "duplicate_audit_field",
    ],
)
def test_distributed_evidence_fails_closed(change: str) -> None:
    audit, shards = evidence()
    build, head = BUILD, HEAD
    if change == "missing":
        shards = shards[:-1]
    elif change == "duplicate":
        shards = (shards[0], shards[0])
    elif change == "stale_build":
        build = b"different"
    elif change == "failed_audit":
        audit = json.dumps({"status": "running", "build_receipt": DIGEST}).encode()
    elif change == "changed_head":
        head = "b" * 40
    elif change == "missing_checker":
        data = json.loads(shards[0][2])
        data["observed"] = []
        shards = ((shards[0][0], shards[0][1], json.dumps(data).encode()), shards[1])
    elif change == "failed_test":
        suite = ElementTree.fromstring(shards[0][1])
        ElementTree.SubElement(suite[0], "failure")
        shards = ((shards[0][0], ElementTree.tostring(suite), shards[0][2]), shards[1])
    elif change == "duplicate_audit_field":
        audit = (
            '{"status":"running","status":"passed","build_receipt":"' + DIGEST + '"}'
        ).encode()
    with pytest.raises(ValueError):
        validate_distributed_results(
            head=head,
            build_receipt=build,
            audit_receipt=audit,
            reference_plan=shards[0][0],
            shards=shards,
        )


def test_unexpected_nonchecker_skip_fails_aggregation() -> None:
    audit, shards = evidence(required=(NODES[0],))
    suite = ElementTree.fromstring(shards[1][1])
    ElementTree.SubElement(
        suite[0], "skipped", {"type": "pytest.skip", "message": "source missing"}
    )
    changed = (shards[0], (shards[1][0], ElementTree.tostring(suite), shards[1][2]))
    with pytest.raises(ValueError, match="Undeclared consumer skip"):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=shards[0][0],
            shards=changed,
        )


def test_common_shortened_worker_collection_fails_reference_comparison() -> None:
    audit, shards = evidence()
    full = build_plan(
        head=HEAD,
        receipt_sha256=DIGEST,
        nodes=NODES + ("three.py::test_source_case",),
        required=NODES,
        checkers=CHECKERS,
        shard_count=2,
    )
    with pytest.raises(ValueError, match="full-checkout reference"):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=encode_plan(full),
            shards=shards,
        )
    with pytest.raises(ValueError):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=b"",
            shards=shards,
        )


def test_reference_rejects_changed_checker_ownership() -> None:
    audit, shards = evidence()
    reference = build_plan(
        head=HEAD,
        receipt_sha256=DIGEST,
        nodes=NODES,
        required=NODES,
        checkers=((NODES[0], "/different/checker"),),
        shard_count=2,
    )
    with pytest.raises(ValueError, match="full-checkout reference"):
        validate_distributed_results(
            head=HEAD,
            build_receipt=BUILD,
            audit_receipt=audit,
            reference_plan=encode_plan(reference),
            shards=shards,
        )


def test_packed_and_full_results_require_the_same_audited_population() -> None:
    from bijux_pollenomics_dev.ci.formal.consumer_pack_comparison import compare

    audit, shards = evidence()
    args: dict[str, Any] = {
        "head": HEAD,
        "build_receipt": BUILD,
        "audit_receipt": audit,
        "reference_plan": shards[0][0],
    }
    assert compare(**args, full=shards, packed=shards) == {"tests": 2, "skipped": 0}
    with pytest.raises(ValueError):
        compare(**args, full=shards, packed=shards[:-1])
    bad = json.loads(shards[0][2])
    bad["observed"] = []
    modified = ((shards[0][0], shards[0][1], json.dumps(bad).encode()), shards[1])
    with pytest.raises(ValueError):
        compare(**args, full=shards, packed=modified)


def test_packed_and_full_results_refuse_different_allowed_skips(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.ci.formal.consumer_pack_comparison import compare
    from bijux_pollenomics_dev.ci.formal.consumer_skips import ALLOWED_SKIP_REASONS

    audit, shards = evidence(required=(NODES[0],))
    monkeypatch.setitem(ALLOWED_SKIP_REASONS, NODES[1], "source unavailable")
    suite = ElementTree.fromstring(shards[1][1])
    ElementTree.SubElement(
        suite[0], "skipped", {"type": "pytest.skip", "message": "source unavailable"}
    )
    skipped = (shards[0], (shards[1][0], ElementTree.tostring(suite), shards[1][2]))
    args: dict[str, Any] = {
        "head": HEAD,
        "build_receipt": BUILD,
        "audit_receipt": audit,
        "reference_plan": shards[0][0],
    }
    assert compare(**args, full=skipped, packed=skipped) == {"tests": 2, "skipped": 1}
    with pytest.raises(ValueError, match="skip dispositions differ"):
        compare(**args, full=shards, packed=skipped)
