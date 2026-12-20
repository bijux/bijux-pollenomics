"""Refuse incomplete, overlapping, failed, or revision-mismatched test shards."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import tempfile
from typing import Any
import xml.etree.ElementTree as ET

from . import shard_for


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Refuse ambiguous JSON names at every object depth."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key in shard evidence")
        result[key] = value
    return result


def _read_receipt(path: Path) -> dict[str, Any]:
    document = json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=_unique_object
    )
    if not isinstance(document, dict):
        raise ValueError("shard evidence must be an object")
    for field in ("index", "count", "exit_code"):
        if type(document.get(field)) is not int:
            raise ValueError(f"shard evidence {field} must be an integer")
    for field in ("schema_version", "revision"):
        if not isinstance(document.get(field), str) or not document[field]:
            raise ValueError(f"shard evidence {field} must be a nonempty string")
    for field in ("universe", "selected", "completed"):
        value = document.get(field)
        if not isinstance(value, list) or any(
            not isinstance(node, str) or not node for node in value
        ):
            raise ValueError(f"shard evidence {field} must contain node IDs")
    return document


def verify_receipts(
    paths: list[Path],
    *,
    count: int,
    revision: str,
    expected_universe_file: Path | None = None,
) -> int:
    """Require exact partition coverage and completed execution of every test."""
    if type(count) is not int or count < 1 or len(paths) != count:
        raise ValueError("test shard receipt count does not match the expected matrix")
    receipts = [_read_receipt(path) for path in paths]
    if {row["index"] for row in receipts} != set(range(count)):
        raise ValueError("missing or duplicate test shard index")
    universe = receipts[0]["universe"]
    if not universe or universe != sorted(set(universe)):
        raise ValueError("test universe must be nonempty, sorted, and unique")
    if expected_universe_file is not None:
        plan = _read_receipt(expected_universe_file)
        if (
            plan.get("schema_version") != "pytest-shard-receipt.v2"
            or plan.get("revision") != revision
            or plan.get("index") != 0
            or plan.get("count") != 1
            or plan.get("exit_code") != 0
            or plan.get("collection_only") is not True
            or plan.get("completed") != []
            or plan.get("outcomes") != []
            or plan.get("collection_issues") != []
            or plan.get("selected") != universe
            or plan.get("universe") != universe
        ):
            raise ValueError("test shards differ from the independent collection plan")
    completed: list[str] = []
    for row in receipts:
        if row["schema_version"] != "pytest-shard-receipt.v2":
            raise ValueError("unsupported shard receipt schema")
        if row.get("collection_only") is not False:
            raise ValueError("test shard must execute rather than only collect tests")
        if row.get("collection_issues") != []:
            raise ValueError(
                f"test collection unavailable: {row.get('collection_issues')}"
            )
        if row["count"] != count or row["revision"] != revision:
            raise ValueError("shard receipt identity mismatch")
        if row["universe"] != universe:
            raise ValueError("test collection differs between shards")
        expected = [node for node in universe if shard_for(node, count) == row["index"]]
        if row["selected"] != expected or row["completed"] != expected:
            raise ValueError(
                "test shard execution does not match its exact selected partition"
            )
        outcomes = row.get("outcomes")
        if (
            not isinstance(outcomes, list)
            or [
                item.get("nodeid") if isinstance(item, dict) else None
                for item in outcomes
            ]
            != expected
        ):
            raise ValueError("test shard outcome identities differ from its partition")
        for item in outcomes:
            phases = item.get("phases")
            if set(item) != {"nodeid", "phases"} or not isinstance(phases, list):
                raise ValueError(f"test phase outcomes incomplete: {item['nodeid']}")
            for result in phases:
                if (
                    not isinstance(result, dict)
                    or set(result) != {"kind", "phase", "outcome", "reason", "xfail"}
                    or result.get("outcome") != "passed"
                    or result.get("xfail") is not None
                    or result.get("reason") is not None
                ):
                    raise ValueError(
                        f"test phase did not pass: {item['nodeid']}: {result}"
                    )
            ordinary = [
                result["phase"] for result in phases if result["kind"] == "test"
            ]
            subtests = [result for result in phases if result["kind"] == "subtest"]
            if (
                ordinary != ["setup", "call", "teardown"]
                or len(ordinary) + len(subtests) != len(phases)
                or any(result["phase"] != "call" for result in subtests)
                or [result["kind"] for result in phases]
                != ["test", *(["subtest"] * len(subtests)), "test", "test"]
            ):
                raise ValueError(f"test phase outcomes incomplete: {item['nodeid']}")
        if row["exit_code"] != 0:
            raise ValueError("test shard did not pass")
        completed.extend(row["completed"])
    if sorted(completed) != universe:
        raise ValueError("test shard union does not equal the selected test universe")
    return len(universe)


def _write_junit(destination: Path, *, total: int, count: int) -> None:
    """Atomically attest successful reconciliation beneath repository artifacts."""
    destination = destination.resolve()
    if not destination.is_relative_to(Path.cwd().resolve() / "artifacts"):
        raise ValueError("reconciliation JUnit must be beneath repository artifacts")
    suite = ET.Element(
        "testsuite", name="test-shard-reconciliation", tests="1", failures="0"
    )
    case = ET.SubElement(suite, "testcase", name="exact-selected-universe")
    ET.SubElement(
        case, "system-out"
    ).text = (
        f"{total} selected tests accounted exactly once across {count} passing shards."
    )
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
        staged = Path(stream.name)
        stream.write(ET.tostring(suite, encoding="utf-8", xml_declaration=True))
    try:
        os.replace(staged, destination)
    finally:
        staged.unlink(missing_ok=True)


def main() -> int:
    """Verify the current workflow's downloaded compact receipts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt-root", type=Path, required=True)
    parser.add_argument("--count", type=int, required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--junit-output", type=Path)
    parser.add_argument("--expected-universe-file", type=Path)
    args = parser.parse_args()
    paths = sorted(args.receipt_root.rglob("shard-receipt.json"))
    total = verify_receipts(
        paths,
        count=args.count,
        revision=args.revision,
        expected_universe_file=args.expected_universe_file,
    )
    if args.junit_output is not None:
        _write_junit(args.junit_output, total=total, count=args.count)
    print(
        f"All {args.count} test shards passed; {total} selected tests accounted exactly once."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
