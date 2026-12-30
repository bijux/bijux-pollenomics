"""Fail-closed accounting for serial consumer shards.

The caller owns collection, worker execution and audit-receipt validation. This
module does not run tests, authenticate workers, or enable gate concurrency.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib
import json
from pathlib import PurePath, PurePosixPath
import re
from types import MappingProxyType
from xml.etree import ElementTree

from .consumer_costs import CONSUMER_COST_HINTS
from .consumer_costs_retained import RETAINED_CONSUMER_COST_HINTS

MAX_EXPERIMENTAL_WORKERS = 4
MAX_CONSUMER_SHARDS = 12
RETAINED_PLACEMENT = "retained-v1"
PLAN_RETAINED = "formal-consumer-shard-plan.v1"
PLAN_SINGLE_CHECKER = "formal-consumer-shard-plan.v2"
PLAN_MULTI_CHECKER = "formal-consumer-shard-plan.v3"


def _placement_digest(costs: Mapping[str, int]) -> str:
    """Bind a placement profile to its exact canonical weights."""
    return hashlib.sha256(
        json.dumps(dict(costs), sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


CURRENT_PLACEMENT = _placement_digest(CONSUMER_COST_HINTS)
# A future cost refresh must retain its predecessor here under its content digest.
HISTORICAL_PLACEMENTS: Mapping[str, Mapping[str, int]] = MappingProxyType({})


@dataclass(frozen=True)
class ConsumerPlan:
    """Bind a collected test population to a head, receipt and assignment."""

    head: str
    receipt_sha256: str
    nodes: tuple[str, ...]
    required: tuple[str, ...]
    checkers: tuple[tuple[str, str], ...]
    assignments: tuple[tuple[str, ...], ...]
    digest: str
    placement: str = CURRENT_PLACEMENT
    schema: str = PLAN_MULTI_CHECKER


@dataclass(frozen=True)
class ConsumerResult:
    """One process exit, JUnit document and checker-observer record."""

    shard: int
    exit_code: int
    plan_digest: str
    head: str
    receipt_sha256: str
    junit: bytes
    observed: tuple[tuple[str, str], ...]


def _identity(value: str, length: int) -> bool:
    return (
        type(value) is str and re.fullmatch(rf"[0-9a-f]{{{length}}}", value) is not None
    )


def _node(value: object) -> bool:
    if (
        type(value) is not str
        or not value
        or len(value) > 4096
        or any(ord(char) < 32 or ord(char) == 127 for char in value)
    ):
        return False
    path, delimiter, name = value.partition("::")
    source = PurePosixPath(path)
    return (
        bool(delimiter and name and path.endswith(".py"))
        and not source.is_absolute()
        and ".." not in source.parts
    )


def resolve_registry_node(nodes: tuple[str, ...], module: str, name: str) -> str:
    """Resolve a JUnit owner to exactly one collected pytest node."""
    matches = []
    for node in nodes:
        path, marker, suffix = node.partition(".py::")
        if not marker:
            continue
        junit_module = path.replace("/", ".")
        if module == junit_module:
            expected_suffix = name
        elif module.startswith(junit_module + "."):
            owner = module[len(junit_module) + 1 :].replace(".", "::")
            expected_suffix = f"{owner}::{name}"
        else:
            continue
        if suffix == expected_suffix:
            matches.append(node)
    if len(matches) != 1:
        raise ValueError("Registry test must resolve to one collected node")
    return matches[0]


def parse_collection(raw: bytes) -> tuple[str, ...]:
    """Validate the complete collection document emitted by the pytest collector."""
    if type(raw) is not bytes or len(raw) > 16 * 1024 * 1024:
        raise ValueError("Collection document is invalid or too large")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Collection document has duplicate fields")
            result[key] = value
        return result

    try:
        payload = json.loads(raw, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Collection document is malformed") from error
    if (
        type(payload) is not dict
        or set(payload) != {"schema_version", "nodes"}
        or payload["schema_version"] != "formal-consumer-collection.v1"
        or type(payload["nodes"]) is not list
        or not payload["nodes"]
        or any(not _node(node) for node in payload["nodes"])
        or len(set(payload["nodes"])) != len(payload["nodes"])
    ):
        raise ValueError("Collection document does not contain unique test nodes")
    return tuple(payload["nodes"])


def _plan_digest(
    head: str,
    receipt_sha256: str,
    nodes: tuple[str, ...],
    required: tuple[str, ...],
    checkers: tuple[tuple[str, str], ...],
    assignments: tuple[tuple[str, ...], ...],
    placement: str,
    schema: str,
) -> str:
    payload = {
        "schema_version": schema,
        "head": head,
        "receipt_sha256": receipt_sha256,
        "nodes": nodes,
        "required": required,
        "checkers": checkers,
        "assignments": assignments,
    }
    if placement != RETAINED_PLACEMENT:
        payload["placement"] = placement
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def build_plan(
    *,
    head: str,
    receipt_sha256: str,
    nodes: tuple[str, ...],
    required: tuple[str, ...],
    checkers: tuple[tuple[str, str], ...],
    shard_count: int,
    placement: str = CURRENT_PLACEMENT,
    schema: str | None = None,
) -> ConsumerPlan:
    """Partition a trusted, complete ordered collection without losing nodes."""
    if schema is None:
        schema = (
            PLAN_RETAINED if placement == RETAINED_PLACEMENT else PLAN_MULTI_CHECKER
        )
    if schema not in (PLAN_RETAINED, PLAN_SINGLE_CHECKER, PLAN_MULTI_CHECKER) or (
        (schema == PLAN_RETAINED) != (placement == RETAINED_PLACEMENT)
    ):
        raise ValueError("Consumer plan schema and placement differ")
    if not _identity(head, 40) or not _identity(receipt_sha256, 64):
        raise ValueError("Invalid checkout or proof receipt identity")
    if (
        type(nodes) is not tuple
        or not nodes
        or any(not _node(node) for node in nodes)
        or len(set(nodes)) != len(nodes)
    ):
        raise ValueError("Collected test nodes must be nonempty and unique")
    if (
        type(required) is not tuple
        or any(not _node(node) for node in required)
        or len(set(required)) != len(required)
        or not set(required) <= set(nodes)
    ):
        raise ValueError("Required test nodes must belong to the collection")
    if type(checkers) is not tuple:
        raise ValueError("Checker ownership must be an exact tuple")
    owners: set[str] = set()
    ownership_pairs: set[tuple[str, str]] = set()
    for pair in checkers:
        if type(pair) is not tuple or len(pair) != 2:
            raise ValueError("Invalid checker ownership entry")
        node, binary = pair
        if (
            not _node(node)
            or node not in nodes
            or node not in required
            or type(binary) is not str
            or not PurePath(binary).is_absolute()
            or any(ord(char) < 32 or ord(char) == 127 for char in binary)
            or pair in ownership_pairs
            or (schema != PLAN_MULTI_CHECKER and node in owners)
        ):
            raise ValueError(
                "Checker ownership must identify one selected node and executable"
            )
        owners.add(node)
        ownership_pairs.add(pair)
    if type(shard_count) is not int or not 1 <= shard_count <= min(
        MAX_CONSUMER_SHARDS, len(nodes)
    ):
        raise ValueError("Shard count exceeds the supported nonempty workers")
    costs: Mapping[str, int]
    if placement == RETAINED_PLACEMENT:
        costs = RETAINED_CONSUMER_COST_HINTS
    elif placement == CURRENT_PLACEMENT:
        costs = CONSUMER_COST_HINTS
    elif placement in HISTORICAL_PLACEMENTS:
        costs = HISTORICAL_PLACEMENTS[placement]
        if _placement_digest(costs) != placement:
            raise ValueError("Historical consumer placement identity differs")
    else:
        raise ValueError("Unknown consumer placement profile")
    # Costs affect placement only; the full collected population remains binding.
    rank = {node: index for index, node in enumerate(nodes)}
    assigned: list[list[str]] = [[] for _ in range(shard_count)]
    loads = [0] * shard_count
    for node in sorted(nodes, key=lambda item: (-costs.get(item, 1), rank[item])):
        shard = min(range(shard_count), key=lambda index: (loads[index], index))
        assigned[shard].append(node)
        loads[shard] += costs.get(node, 1)
    assignments = tuple(
        tuple(sorted(group, key=rank.__getitem__)) for group in assigned
    )
    digest = _plan_digest(
        head, receipt_sha256, nodes, required, checkers, assignments, placement, schema
    )
    return ConsumerPlan(
        head,
        receipt_sha256,
        nodes,
        required,
        checkers,
        assignments,
        digest,
        placement,
        schema,
    )


def encode_plan(plan: ConsumerPlan) -> bytes:
    """Serialize a plan including the independently recomputable digest."""
    rebuilt = build_plan(
        head=plan.head,
        receipt_sha256=plan.receipt_sha256,
        nodes=plan.nodes,
        required=plan.required,
        checkers=plan.checkers,
        shard_count=len(plan.assignments),
        placement=plan.placement,
        schema=plan.schema,
    )
    if rebuilt != plan:
        raise ValueError("Cannot encode an inconsistent shard plan")
    payload = {
        "schema_version": plan.schema,
        "head": plan.head,
        "receipt_sha256": plan.receipt_sha256,
        "nodes": plan.nodes,
        "required": plan.required,
        "checkers": plan.checkers,
        "assignments": plan.assignments,
        "digest": plan.digest,
    }
    if plan.placement != RETAINED_PLACEMENT:
        payload["placement"] = plan.placement
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()


def parse_plan(raw: bytes) -> ConsumerPlan:
    """Reconstruct and independently validate a serialized shard plan."""
    if type(raw) is not bytes or len(raw) > 16 * 1024 * 1024:
        raise ValueError("Shard plan is invalid or too large")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Shard plan has duplicate fields")
            result[key] = value
        return result

    try:
        payload = json.loads(raw, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Shard plan is malformed") from error
    if type(payload) is not dict:
        raise ValueError("Shard plan has an invalid structure")
    schema = payload.get("schema_version")
    placement = (
        RETAINED_PLACEMENT if schema == PLAN_RETAINED else payload.get("placement")
    )
    fields = {
        "schema_version",
        "head",
        "receipt_sha256",
        "nodes",
        "required",
        "checkers",
        "assignments",
        "digest",
    }
    if schema in (PLAN_SINGLE_CHECKER, PLAN_MULTI_CHECKER):
        fields.add("placement")
    if (
        type(payload) is not dict
        or set(payload) != fields
        or type(schema) is not str
        or schema not in (PLAN_RETAINED, PLAN_SINGLE_CHECKER, PLAN_MULTI_CHECKER)
        or (
            schema in (PLAN_SINGLE_CHECKER, PLAN_MULTI_CHECKER)
            and type(placement) is not str
        )
        or (
            schema in (PLAN_SINGLE_CHECKER, PLAN_MULTI_CHECKER)
            and placement == RETAINED_PLACEMENT
        )
        or type(payload["nodes"]) is not list
        or type(payload["required"]) is not list
        or type(payload["checkers"]) is not list
        or type(payload["assignments"]) is not list
        or any(type(pair) is not list or len(pair) != 2 for pair in payload["checkers"])
        or any(type(shard) is not list for shard in payload["assignments"])
    ):
        raise ValueError("Shard plan has an invalid structure")
    if type(placement) is not str:
        raise ValueError("Shard plan has an invalid placement profile")
    plan = build_plan(
        head=payload["head"],
        receipt_sha256=payload["receipt_sha256"],
        nodes=tuple(payload["nodes"]),
        required=tuple(payload["required"]),
        checkers=tuple(tuple(pair) for pair in payload["checkers"]),
        shard_count=len(payload["assignments"]),
        placement=placement,
        schema=schema,
    )
    if payload["digest"] != plan.digest or payload["assignments"] != [
        list(shard) for shard in plan.assignments
    ]:
        raise ValueError("Shard plan digest or assignment differs")
    return plan


def _junit_cases(raw: bytes) -> tuple[tuple[str, bool], ...]:
    """Read test node identities injected as JUnit properties by a collector."""
    if (
        type(raw) is not bytes
        or len(raw) > 16 * 1024 * 1024
        or b"<!DOCTYPE" in raw.upper()
    ):
        raise ValueError("JUnit document is invalid or too large")
    try:
        root = ElementTree.fromstring(raw)
    except ElementTree.ParseError as error:
        raise ValueError("JUnit document is malformed") from error
    if root.tag not in {"testsuite", "testsuites"}:
        raise ValueError("JUnit document root is invalid")
    if not any(True for _ in root.iter("testsuite")) or any(
        child.tag == "testcase" and parent.tag != "testsuite"
        for parent in root.iter()
        for child in parent
    ):
        raise ValueError("JUnit cases must belong directly to a test suite")
    for suite in (
        item for item in root.iter() if item.tag in {"testsuite", "testsuites"}
    ):
        entries = list(suite.iter("testcase"))
        observed_counts = {
            "tests": len(entries),
            "failures": sum(case.find("failure") is not None for case in entries),
            "errors": sum(case.find("error") is not None for case in entries),
            "skipped": sum(case.find("skipped") is not None for case in entries),
        }
        for label, count in observed_counts.items():
            value = suite.get(label)
            if value is not None and (
                not value.isascii() or not value.isdecimal() or int(value) != count
            ):
                raise ValueError("JUnit suite summary differs from its test cases")
    cases = []
    for case in root.iter("testcase"):
        if case.get("classname") is None or not case.get("name"):
            raise ValueError("JUnit case requires a class and name")
        properties = [
            item.get("value")
            for item in case.findall("./properties/property")
            if item.get("name") == "formal_nodeid"
        ]
        if (
            len(properties) != 1
            or not isinstance(properties[0], str)
            or not _node(properties[0])
        ):
            raise ValueError("JUnit case requires exactly one collected node identity")
        nodeid = properties[0]
        if case.find("failure") is not None or case.find("error") is not None:
            raise ValueError("Consumer test failed or errored")
        cases.append((nodeid, case.find("skipped") is not None))
    return tuple(cases)


def validate_results(
    plan: ConsumerPlan,
    results: tuple[ConsumerResult, ...],
    *,
    head: str,
    receipt_sha256: str,
) -> None:
    """Require exact collection, observations, identities and successful exits.

    A checker observation is one test-call attribution with at least one direct
    launch, matching the existing observer; it does not count checker executions.
    """
    rebuilt = build_plan(
        head=plan.head,
        receipt_sha256=plan.receipt_sha256,
        nodes=plan.nodes,
        required=plan.required,
        checkers=plan.checkers,
        shard_count=len(plan.assignments),
        placement=plan.placement,
        schema=plan.schema,
    )
    if plan != rebuilt or head != plan.head or receipt_sha256 != plan.receipt_sha256:
        raise ValueError("Plan, checkout or proof receipt identity differs")
    if type(results) is not tuple or len(results) != len(plan.assignments):
        raise ValueError("Every shard requires exactly one result")
    seen: set[int] = set()
    for result in results:
        if type(result) is not ConsumerResult:
            raise ValueError("Invalid shard result")
        if (
            type(result.shard) is not int
            or result.shard < 0
            or result.shard >= len(plan.assignments)
            or result.shard in seen
        ):
            raise ValueError("Shard result identity is missing or duplicate")
        seen.add(result.shard)
        if (
            type(result.exit_code) is not int
            or result.exit_code != 0
            or result.plan_digest != plan.digest
            or result.head != plan.head
            or result.receipt_sha256 != plan.receipt_sha256
        ):
            raise ValueError("Shard failed or belongs to a different execution")
        cases = _junit_cases(result.junit)
        nodeids = [node for node, _ in cases]
        if len(nodeids) != len(set(nodeids)) or set(nodeids) != set(
            plan.assignments[result.shard]
        ):
            raise ValueError("JUnit cases do not exactly match the assigned collection")
        if any(skipped and node in plan.required for node, skipped in cases):
            raise ValueError("A required consumer was skipped")
        expected = tuple(pair for pair in plan.checkers if pair[0] in nodeids)
        if (
            type(result.observed) is not tuple
            or any(
                type(pair) is not tuple
                or len(pair) != 2
                or any(type(item) is not str for item in pair)
                for pair in result.observed
            )
            or len(result.observed) != len(expected)
            or set(result.observed) != set(expected)
        ):
            raise ValueError("Checker observations differ from assigned ownership")


def result_from_observation(
    *,
    plan: ConsumerPlan,
    shard: int,
    exit_code: int,
    junit: bytes,
    raw: bytes,
) -> ConsumerResult:
    """Decode one worker observation without trusting its execution metadata."""
    if type(raw) is not bytes or len(raw) > 16 * 1024 * 1024:
        raise ValueError("Consumer observation is invalid or too large")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Consumer observation has duplicate fields")
            result[key] = value
        return result

    try:
        payload = json.loads(raw, object_pairs_hook=unique)
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ValueError("Consumer observation is malformed") from error
    if (
        type(payload) is not dict
        or set(payload)
        != {
            "schema_version",
            "plan_digest",
            "head",
            "receipt_sha256",
            "shard",
            "observed",
        }
        or payload["schema_version"]
        != (
            "formal-consumer-observation.v1"
            if plan.schema != PLAN_MULTI_CHECKER
            else "formal-consumer-observation.v2"
        )
        or payload["plan_digest"] != plan.digest
        or payload["head"] != plan.head
        or payload["receipt_sha256"] != plan.receipt_sha256
        or type(payload["shard"]) is not int
        or payload["shard"] != shard
        or type(payload["observed"]) is not list
        or any(
            type(pair) is not list
            or len(pair) != 2
            or any(type(item) is not str for item in pair)
            for pair in payload["observed"]
        )
    ):
        raise ValueError("Consumer observation has invalid execution identity")
    return ConsumerResult(
        shard=shard,
        exit_code=exit_code,
        plan_digest=plan.digest,
        head=plan.head,
        receipt_sha256=plan.receipt_sha256,
        junit=junit,
        observed=tuple(tuple(pair) for pair in payload["observed"]),
    )
