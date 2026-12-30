"""Exercise exact consumer-shard accounting without enabling gate concurrency."""

from dataclasses import replace
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any
from xml.etree import ElementTree

import pytest

from bijux_pollenomics_dev.ci.formal import consumer_shards
from bijux_pollenomics_dev.ci.formal.consumer_shards import (
    CURRENT_PLACEMENT,
    PLAN_MULTI_CHECKER,
    PLAN_SINGLE_CHECKER,
    RETAINED_PLACEMENT,
    ConsumerPlan,
    ConsumerResult,
    _junit_cases,
    build_plan,
    encode_plan,
    parse_collection,
    parse_plan,
    resolve_registry_node,
    validate_results,
)

HEAD = "a" * 40
RECEIPT = "b" * 64
NODES = ("one.py::test_first", "two.py::test_second[p]", "one.py::test_third")
REQUIRED = (NODES[0], NODES[1])
CHECKERS = ((NODES[0], "/verified/checker-a"), (NODES[1], "/verified/checker-b"))


def test_outer_junit_summary_must_match_cases() -> None:
    root = ElementTree.Element(
        "testsuites", tests="1", failures="0", errors="0", skipped="0"
    )
    root.append(ElementTree.fromstring(junit((NODES[0],))))
    assert _junit_cases(ElementTree.tostring(root)) == ((NODES[0], False),)
    for field in ("tests", "failures", "errors", "skipped"):
        changed = ElementTree.fromstring(ElementTree.tostring(root))
        changed.set(field, "2")
        with pytest.raises(ValueError, match="summary"):
            _junit_cases(ElementTree.tostring(changed))


def test_registry_resolution_uses_collected_function_and_class_nodes() -> None:
    nodes = (
        "packages/bijux-pollenomics/tests/unit/adna/test_records.py::test_plain",
        "packages/bijux-pollenomics/tests/unit/adna/test_records.py::AdnaTests::test_owned",
        "packages/bijux-pollenomics/tests/unit/adna/test_records.py::test_parameter[x]",
        "packages/bijux-pollenomics/tests/unit/adna/test_records.py::test_parameter[x::y]",
    )
    module = "packages.bijux-pollenomics.tests.unit.adna.test_records"
    assert resolve_registry_node(nodes, module, "test_plain") == nodes[0]
    assert resolve_registry_node(nodes, module + ".AdnaTests", "test_owned") == nodes[1]
    assert resolve_registry_node(nodes, module, "test_parameter[x]") == nodes[2]
    assert resolve_registry_node(nodes, module, "test_parameter[x::y]") == nodes[3]
    with pytest.raises(ValueError, match="one collected node"):
        resolve_registry_node(nodes, module, "test_parameter")
    with pytest.raises(ValueError, match="one collected node"):
        resolve_registry_node((nodes[0], nodes[0]), module, "test_plain")


def plan(**overrides: Any) -> ConsumerPlan:
    args: dict[str, Any] = {
        "head": HEAD,
        "receipt_sha256": RECEIPT,
        "nodes": NODES,
        "required": REQUIRED,
        "checkers": CHECKERS,
        "shard_count": 2,
    }
    args.update(overrides)
    return build_plan(**args)


def junit(
    nodes: tuple[str, ...],
    *,
    skipped: tuple[str, ...] = (),
    failed: tuple[str, ...] = (),
    omit_property: tuple[str, ...] = (),
    duplicate_property: tuple[str, ...] = (),
) -> bytes:
    suite = ElementTree.Element("testsuite")
    for node in nodes:
        case = ElementTree.SubElement(suite, "testcase", name=node, classname="tests")
        props = ElementTree.SubElement(case, "properties")
        if node not in omit_property:
            ElementTree.SubElement(props, "property", name="formal_nodeid", value=node)
        if node in duplicate_property:
            ElementTree.SubElement(props, "property", name="formal_nodeid", value=node)
        if node in skipped:
            ElementTree.SubElement(case, "skipped")
        if node in failed:
            ElementTree.SubElement(case, "failure")
    return ElementTree.tostring(suite)


def results(p: ConsumerPlan) -> tuple[ConsumerResult, ...]:
    return tuple(
        ConsumerResult(
            shard=index,
            exit_code=0,
            plan_digest=p.digest,
            head=p.head,
            receipt_sha256=p.receipt_sha256,
            junit=junit(nodes),
            observed=tuple(pair for pair in p.checkers if pair[0] in nodes),
        )
        for index, nodes in enumerate(p.assignments)
    )


@pytest.mark.parametrize(
    "document",
    [
        b"not json",
        b'{"schema_version":"formal-consumer-collection.v1","nodes":[],"nodes":["a.py::test_a"]}',
        b'{"schema_version":"wrong","nodes":["a.py::test_a"]}',
        b'{"schema_version":"formal-consumer-collection.v1","nodes":["a.py::test_a","a.py::test_a"]}',
        b'{"schema_version":"formal-consumer-collection.v1","nodes":[true]}',
        b'{"schema_version":"formal-consumer-collection.v1","nodes":[],"extra":0}',
    ],
)
def test_untrusted_collection_document_refuses(document: bytes) -> None:
    with pytest.raises(ValueError):
        parse_collection(document)


def test_plan_preserves_order_and_exact_partition() -> None:
    p = plan()
    assert p.assignments == ((NODES[0], NODES[2]), (NODES[1],))
    assert p == plan()
    assert p.digest != plan(nodes=tuple(reversed(NODES))).digest
    validate_results(p, results(p), head=HEAD, receipt_sha256=RECEIPT)


def test_placement_epochs_preserve_receipts_and_refuse_relabeling() -> None:
    retained = plan(placement=RETAINED_PLACEMENT)
    current = plan(placement=CURRENT_PLACEMENT)
    for item in (retained, current):
        assert parse_plan(encode_plan(item)) == item
        validate_results(item, results(item), head=HEAD, receipt_sha256=RECEIPT)
    assert retained.digest != current.digest
    changed = json.loads(encode_plan(current))
    changed["schema_version"] = "formal-consumer-shard-plan.v1"
    changed.pop("placement")
    with pytest.raises(ValueError):
        parse_plan(json.dumps(changed).encode())
    changed = json.loads(encode_plan(retained))
    changed["schema_version"] = "formal-consumer-shard-plan.v2"
    changed["placement"] = CURRENT_PLACEMENT
    with pytest.raises(ValueError):
        parse_plan(json.dumps(changed).encode())
    changed["placement"] = "0" * 64
    with pytest.raises(ValueError):
        parse_plan(json.dumps(changed).encode())


def test_one_consumer_requires_both_checker_owners() -> None:
    owners = ((NODES[0], "/verified/normalizer"), (NODES[0], "/verified/weighted"))
    p = plan(checkers=owners)
    assert parse_plan(encode_plan(p)) == p
    valid = results(p)
    validate_results(p, valid, head=HEAD, receipt_sha256=RECEIPT)
    index = next(i for i, result in enumerate(valid) if result.observed)
    for observed in (
        owners[:1],
        (owners[0], owners[0]),
        (owners[0], (NODES[0], "/foreign")),
    ):
        changed = list(valid)
        changed[index] = replace(changed[index], observed=observed)
        with pytest.raises(ValueError, match="observations"):
            validate_results(p, tuple(changed), head=HEAD, receipt_sha256=RECEIPT)
    with pytest.raises(ValueError, match="ownership"):
        plan(checkers=(owners[0], owners[0]))
    with pytest.raises(ValueError, match="ownership"):
        plan(checkers=owners, placement=RETAINED_PLACEMENT)
    with pytest.raises(ValueError, match="ownership"):
        plan(checkers=owners, schema=PLAN_SINGLE_CHECKER)


def test_single_checker_plan_epoch_keeps_its_observation_contract() -> None:
    old = plan(schema=PLAN_SINGLE_CHECKER)
    current = plan(schema=PLAN_MULTI_CHECKER)
    assert old.digest != current.digest
    assert parse_plan(encode_plan(old)) == old
    validate_results(old, results(old), head=HEAD, receipt_sha256=RECEIPT)
    changed = json.loads(encode_plan(old))
    changed["schema_version"] = PLAN_MULTI_CHECKER
    with pytest.raises(ValueError, match="digest or assignment"):
        parse_plan(json.dumps(changed).encode())


def test_registered_historical_placement_is_bound_to_its_weights(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old_weights = {NODES[1]: 12}
    old_digest = consumer_shards._placement_digest(old_weights)
    monkeypatch.setattr(
        consumer_shards, "HISTORICAL_PLACEMENTS", {old_digest: old_weights}
    )
    prior = plan(placement=old_digest)
    assert parse_plan(encode_plan(prior)) == prior
    old_weights[NODES[1]] = 13
    with pytest.raises(ValueError, match="placement identity"):
        parse_plan(encode_plan(prior))


@pytest.mark.parametrize("count", (3, 4, 5, 6, 7, 8, 9, 10, 11, 12))
def test_additional_workers_preserve_exact_coverage_and_ownership(count: int) -> None:
    nodes = (
        *NODES,
        "three.py::test_fourth",
        "four.py::test_fifth",
        "five.py::test_sixth",
        "six.py::test_seventh",
        "seven.py::test_eighth",
        "eight.py::test_ninth",
        "nine.py::test_tenth",
        "ten.py::test_eleventh",
        "eleven.py::test_twelfth",
    )
    p = plan(nodes=nodes, shard_count=count)
    assert p.assignments == tuple(nodes[index::count] for index in range(count))
    assert parse_plan(encode_plan(p)) == p
    observed = results(p)
    validate_results(p, observed, head=HEAD, receipt_sha256=RECEIPT)
    with pytest.raises(ValueError, match="exactly one result"):
        validate_results(p, observed[:-1], head=HEAD, receipt_sha256=RECEIPT)
    with pytest.raises(ValueError, match="missing or duplicate"):
        validate_results(
            p, (*observed[:-1], observed[0]), head=HEAD, receipt_sha256=RECEIPT
        )
    changed = replace(observed[0], observed=())
    with pytest.raises(ValueError, match="ownership"):
        validate_results(p, (changed, *observed[1:]), head=HEAD, receipt_sha256=RECEIPT)


@pytest.mark.parametrize(
    "overrides",
    [
        {"head": "a" * 39},
        {"receipt_sha256": "B" * 64},
        {"nodes": ()},
        {"nodes": (NODES[0], NODES[0])},
        {"nodes": ("missing-node-delimiter",)},
        {"nodes": ("../external.py::test",)},
        {"nodes": ("/external.py::test",)},
        {"nodes": ("missing.py::",)},
        {"required": ("missing.py::test",)},
        {"required": (NODES[0], NODES[0])},
        {"checkers": ((NODES[0], "/bin/a"), (NODES[0], "/bin/a"))},
        {"checkers": ((NODES[0], "relative"),)},
        {"required": (NODES[1],)},
        {"checkers": (("missing.py::test", "/bin/a"),)},
        {"shard_count": True},
        {"shard_count": 0},
        {"shard_count": 4},
        {
            "nodes": (*NODES, *(f"extra.py::test_{n}" for n in range(10))),
            "shard_count": 13,
        },
    ],
)
def test_invalid_collection_and_assignment_refuse(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValueError):
        plan(**overrides)


def test_optional_skip_is_allowed_but_required_skip_is_refused() -> None:
    p = plan()
    a, b = results(p)
    validate_results(
        p,
        (replace(a, junit=junit(p.assignments[0], skipped=(NODES[2],))), b),
        head=HEAD,
        receipt_sha256=RECEIPT,
    )
    with pytest.raises(ValueError, match="required"):
        validate_results(
            p,
            (replace(a, junit=junit(p.assignments[0], skipped=(NODES[0],))), b),
            head=HEAD,
            receipt_sha256=RECEIPT,
        )


def test_results_reject_cases_outside_a_suite() -> None:
    p = plan()
    first, second = results(p)
    orphan = ElementTree.Element("testsuites")
    suite = ElementTree.fromstring(first.junit)
    orphan.extend(suite)
    with pytest.raises(ValueError, match="belong directly to a test suite"):
        validate_results(
            p,
            (replace(first, junit=ElementTree.tostring(orphan)), second),
            head=HEAD,
            receipt_sha256=RECEIPT,
        )


@pytest.mark.parametrize(
    "change",
    [
        {"exit_code": 1},
        {"exit_code": True},
        {"head": "c" * 40},
        {"receipt_sha256": "c" * 64},
        {"plan_digest": "c" * 64},
        {"shard": 1},
        {"shard": True},
        {"junit": b"not xml"},
        {"junit": b"<other/>"},
        {"junit": b"<!DOCTYPE x><testsuite/>"},
        {"junit": b'<testsuite tests="0" failures="1"/>'},
        {"observed": ([NODES[0], "/verified/checker-a"],)},
        {"observed": ()},
        {"observed": ((NODES[0], "/wrong/checker"),)},
        {"observed": (CHECKERS[0], CHECKERS[0])},
    ],
)
def test_failed_stale_duplicated_or_unobserved_worker_refuses(
    change: dict[str, Any],
) -> None:
    p = plan()
    a, b = results(p)
    with pytest.raises(ValueError):
        validate_results(
            p, (replace(a, **change), b), head=HEAD, receipt_sha256=RECEIPT
        )


@pytest.mark.parametrize(
    "bad",
    [
        junit((NODES[0],)),
        junit((NODES[0], NODES[2], NODES[2])),
        junit((NODES[0], NODES[1])),
        junit((NODES[0], NODES[2]), omit_property=(NODES[0],)),
        junit((NODES[0], NODES[2]), duplicate_property=(NODES[0],)),
        junit((NODES[0], NODES[2]), failed=(NODES[2],)),
    ],
)
def test_malformed_missing_extra_or_failed_junit_refuses(bad: bytes) -> None:
    p = plan()
    a, b = results(p)
    with pytest.raises(ValueError):
        validate_results(
            p, (replace(a, junit=bad), b), head=HEAD, receipt_sha256=RECEIPT
        )


def test_missing_worker_and_changed_receipt_refuse() -> None:
    p = plan()
    with pytest.raises(ValueError):
        validate_results(p, results(p)[:1], head=HEAD, receipt_sha256=RECEIPT)
    with pytest.raises(ValueError):
        validate_results(p, results(p), head=HEAD, receipt_sha256="c" * 64)
    with pytest.raises(ValueError):
        validate_results(
            replace(p, digest="c" * 64), results(p), head=HEAD, receipt_sha256=RECEIPT
        )


def test_accepts_actual_pytest_junit_node_property(tmp_path: Path) -> None:
    source = tmp_path / "test_sample.py"
    source.write_text("def test_ok():\n    assert True\n")
    report = tmp_path / "junit.xml"
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "pytest",
            "-c",
            "/dev/null",
            "-q",
            "-p",
            "bijux_pollenomics_dev.ci.formal.consumer_junit",
            str(source),
            f"--rootdir={tmp_path}",
            f"--junitxml={report}",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stdout + proc.stderr
    node = "test_sample.py::test_ok"
    p = build_plan(
        head=HEAD,
        receipt_sha256=RECEIPT,
        nodes=(node,),
        required=(node,),
        checkers=(),
        shard_count=1,
    )
    result = ConsumerResult(
        0, proc.returncode, p.digest, HEAD, RECEIPT, report.read_bytes(), ()
    )
    validate_results(p, (result,), head=HEAD, receipt_sha256=RECEIPT)


def test_real_collector_writes_only_after_successful_complete_collection(
    tmp_path: Path,
) -> None:
    source = tmp_path / "test_cases.py"
    source.write_text("def test_a(): pass\ndef test_b(): pass\n")
    output = tmp_path / "collected.json"
    env = dict(os.environ, BIJUX_FORMAL_COLLECTION_PATH=str(output))
    command = [
        sys.executable,
        "-m",
        "pytest",
        "-c",
        "/dev/null",
        f"--rootdir={tmp_path}",
        "--collect-only",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "bijux_pollenomics_dev.ci.formal.consumer_collection",
        str(source),
    ]
    result = subprocess.run(
        command, cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads(output.read_text()) == {
        "schema_version": "formal-consumer-collection.v1",
        "nodes": ["test_cases.py::test_a", "test_cases.py::test_b"],
    }
    assert parse_collection(output.read_bytes()) == (
        "test_cases.py::test_a",
        "test_cases.py::test_b",
    )
    again = subprocess.run(
        command, cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )
    assert again.returncode != 0
    assert len(json.loads(output.read_text())["nodes"]) == 2


def test_real_collector_refuses_collection_error_and_normal_execution(
    tmp_path: Path,
) -> None:
    source = tmp_path / "test_broken.py"
    source.write_text("raise ValueError('collection failed')\n")
    output = tmp_path / "collected.json"
    env = dict(os.environ, BIJUX_FORMAL_COLLECTION_PATH=str(output))
    prefix = [
        sys.executable,
        "-m",
        "pytest",
        "-c",
        "/dev/null",
        f"--rootdir={tmp_path}",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "bijux_pollenomics_dev.ci.formal.consumer_collection",
    ]
    failed = subprocess.run(
        [*prefix, "--collect-only", str(source)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert failed.returncode != 0 and not output.exists()
    ordinary = subprocess.run(
        [*prefix, str(source)],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert ordinary.returncode != 0 and not output.exists()


def test_real_collection_and_two_worker_junit_cover_same_nodes(tmp_path: Path) -> None:
    source = tmp_path / "test_cases.py"
    source.write_text(
        "import pytest\n"
        "def test_alpha(): assert True\n"
        "@pytest.mark.parametrize('value', [1, 2])\n"
        "def test_parameter(value): assert value > 0\n"
        "def test_omega(): assert True\n"
    )
    collection = tmp_path / "collected.json"
    env = dict(os.environ, BIJUX_FORMAL_COLLECTION_PATH=str(collection))
    base = [
        sys.executable,
        "-m",
        "pytest",
        "-c",
        "/dev/null",
        f"--rootdir={tmp_path}",
        "-q",
        "-p",
        "no:cacheprovider",
    ]
    collected = subprocess.run(
        [
            *base,
            "--collect-only",
            "-p",
            "bijux_pollenomics_dev.ci.formal.consumer_collection",
            str(source),
        ],
        cwd=tmp_path,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert collected.returncode == 0, collected.stdout + collected.stderr
    nodes = parse_collection(collection.read_bytes())
    assert len(nodes) == 4
    p = build_plan(
        head=HEAD,
        receipt_sha256=RECEIPT,
        nodes=nodes,
        required=nodes,
        checkers=(),
        shard_count=2,
    )
    processes = []
    for index, selected in enumerate(p.assignments):
        report = tmp_path / f"worker-{index}.xml"
        command = [
            *base,
            "-p",
            "bijux_pollenomics_dev.ci.formal.consumer_junit",
            f"--basetemp={tmp_path / f'worker-{index}'}",
            f"--junitxml={report}",
            *selected,
        ]
        process = subprocess.Popen(
            command,
            cwd=tmp_path,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        processes.append((process, report))
    worker_results = []
    for index, (process, report) in enumerate(processes):
        stdout, _ = process.communicate(timeout=30)
        assert process.returncode == 0, stdout
        worker_results.append(
            ConsumerResult(
                index,
                process.returncode,
                p.digest,
                HEAD,
                RECEIPT,
                report.read_bytes(),
                (),
            )
        )
    validate_results(p, tuple(worker_results), head=HEAD, receipt_sha256=RECEIPT)


def test_serialized_plan_rejects_changed_assignment_and_duplicate_fields() -> None:
    p = plan()
    raw = encode_plan(p)
    assert parse_plan(raw) == p
    payload = json.loads(raw)
    payload["assignments"][0], payload["assignments"][1] = (
        payload["assignments"][1],
        payload["assignments"][0],
    )
    with pytest.raises(ValueError, match="assignment"):
        parse_plan(json.dumps(payload).encode())
    with pytest.raises(ValueError, match="duplicate"):
        parse_plan(raw[:-1] + b',"head":"' + HEAD.encode() + b'"}')
