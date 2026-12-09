"""Select an independent scientific replay from a same-commit change receipt."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from typing import Any

from bijux_pollenomics_dev.ci.path_selection import (
    ChangeImpactContract,
    select_changed_paths,
)
from bijux_pollenomics_dev.ci.test_shards.__main__ import verify_receipts

_SHA = re.compile(r"[0-9a-f]{40}\Z")
_DIGEST = re.compile(r"[0-9a-f]{64}\Z")


def select_replay(
    receipt: dict[str, Any],
    *,
    event: str,
    base: str,
    candidate: str,
    contract: ChangeImpactContract,
) -> bool:
    """Select science only for an exact, complete, classified CI receipt."""
    if set(receipt) != {
        "schema_version",
        "event",
        "base_sha",
        "candidate_sha",
        "changed_paths",
        "comparison_sha256",
    }:
        raise ValueError("change receipt fields differ")
    if receipt["schema_version"] != "scientific-change-receipt.v1":
        raise ValueError("unsupported change receipt schema")
    if event not in {"pull_request", "merge_group"} or receipt["event"] != event:
        raise ValueError("change receipt event differs")
    if (
        not _SHA.fullmatch(base)
        or not _SHA.fullmatch(candidate)
        or receipt["base_sha"] != base
        or receipt["candidate_sha"] != candidate
    ):
        raise ValueError("change receipt revision differs")
    digest = receipt["comparison_sha256"]
    if not isinstance(digest, str) or not _DIGEST.fullmatch(digest):
        raise ValueError("change receipt comparison identity invalid")
    paths = receipt["changed_paths"]
    if (
        not isinstance(paths, list)
        or not paths
        or not all(isinstance(path, str) for path in paths)
        or paths != sorted(set(paths))
    ):
        raise ValueError("change receipt paths invalid")
    impact = select_changed_paths(contract, paths)
    if impact.fail_closed or impact.unavailable_gates:
        raise ValueError("science change selection unresolved")
    return "science" in impact.selected_gates


def reconcile_replay(plan: Path, execution: Path, revision: str) -> int:
    """Require all selected cases to execute successfully at the exact revision."""
    return verify_receipts(
        [execution], count=1, revision=revision, expected_universe_file=plan
    )


def _read_json(path: Path) -> tuple[dict[str, Any], bytes]:
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 4 * 1024 * 1024:
        raise ValueError("science receipt is missing, unsafe, or too large")

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result: dict[str, object] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate receipt field")
            result[key] = value
        return result

    with path.open("rb") as handle:
        raw = handle.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise ValueError("science receipt exceeds size limit")
    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("science receipt must be an object")
    return value, raw


def _run_replay(
    root: Path, revision: str, environment: dict[str, str], receipt_root: Path
) -> int:
    """Run and independently reconcile the installed paired rational oracle."""
    from .required_reveals import check_install, run_command

    check_install(root)
    command = [
        sys.executable,
        "-B",
        "-m",
        "pytest",
        "--rootdir",
        str(root),
        "--noconftest",
        "-c",
        str(root / "configs/pytest.ini"),
        "-p",
        "pytest_timeout",
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.plugin",
        "-p",
        "bijux_pollenomics_dev.ci.test_shards.required_reveals",
        "--bijux-shard-count=1",
        "--bijux-shard-index=0",
        "-q",
        "-o",
        "timeout=30",
        "-o",
        f"cache_dir={receipt_root / 'cache'}",
        "--basetemp",
        str(receipt_root / "pytest"),
        "packages/bijux-pollenomics-lra/tests/unit/workflows/test_paired_rational_oracle.py",
    ]
    plan, execution = (
        receipt_root / "plan.json",
        receipt_root / "execution/shard-receipt.json",
    )
    run_command(
        [*command, "--collect-only", f"--bijux-shard-receipt={plan}"],
        root,
        environment,
        120,
    )
    run_command(
        [*command, f"--bijux-shard-receipt={execution}"], root, environment, 120
    )
    count = reconcile_replay(plan, execution, revision)
    check_install(root)
    return count


def main() -> None:
    """Require a same-candidate selected replay in PR and merge-group lint."""
    from bijux_pollenomics_dev.ci.path_selection import load_contract

    from .required_reveals import _check_clean_inputs, _head, check_context

    environment = dict(os.environ)
    if environment.get("GITHUB_ACTIONS") != "true":
        if environment.get("CI") == "true" or environment.get("GITHUB_EVENT_NAME"):
            raise ValueError("science CI identity incomplete")
        print("Selected science: local run unattested")
        return
    event = environment.get("GITHUB_EVENT_NAME", "")
    if event in {"push", "workflow_dispatch"}:
        print(f"Selected science: not applicable to {event}")
        return
    if event not in {"pull_request", "merge_group"}:
        raise ValueError("unsupported science CI event")
    root = Path.cwd().resolve(strict=True)
    candidate = _head(root)
    check_context(candidate, environment)
    payload, _ = _read_json(Path(environment["GITHUB_EVENT_PATH"]))
    if event == "pull_request":
        base = payload["pull_request"]["base"]["sha"]
    else:
        group = payload["merge_group"]
        base = group["base_sha"]
        if group["head_sha"] != candidate:
            raise ValueError("merge group candidate differs")
    source = (
        root / "artifacts/bijux-pollenomics-dev/lint/scientific-change/receipt.json"
    )
    receipt, receipt_bytes = _read_json(source)
    contract_path = root / "configs/ci/scientific-change-impact.json"
    contract = load_contract(contract_path)
    selected = select_replay(
        receipt, event=event, base=base, candidate=candidate, contract=contract
    )
    _check_clean_inputs(root)
    check = subprocess.run(
        ["git", "diff", "--quiet", "HEAD", "--", str(contract_path.relative_to(root))],
        cwd=root,
        timeout=10,
        check=False,
    )
    if check.returncode != 0:
        raise ValueError("science selection contract differs from checkout")
    parent = root / "artifacts/bijux-pollenomics-dev/lint/selected-science"
    parent.mkdir(parents=True, exist_ok=True)
    result_root = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
    result = {
        "schema_version": "selected-scientific-replay.v1",
        "candidate_sha": candidate,
        "base_sha": base,
        "event": event,
        "contract_sha256": contract.digest,
        "change_receipt_sha256": hashlib.sha256(receipt_bytes).hexdigest(),
    }
    if selected:
        for name in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTHONPATH"):
            environment.pop(name, None)
        environment.update(
            GITHUB_SHA=candidate,
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        count = _run_replay(root, candidate, environment, result_root)
        if type(count) is not int or count <= 0:
            raise ValueError("selected science did not execute")
        result["executed"] = count
        result["status"] = "passed"
    else:
        result["executed"] = 0
        result["status"] = "not_selected"
    _, receipt_after = _read_json(source)
    if receipt_after != receipt_bytes:
        raise ValueError("science change receipt changed during replay")
    if _head(root) != candidate:
        raise ValueError("science candidate changed during replay")
    _check_clean_inputs(root)
    if load_contract(contract_path).digest != contract.digest:
        raise ValueError("science selection contract changed during replay")
    (result_root / "result.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    print(f"Selected science: {result['status']} at {candidate}")


if __name__ == "__main__":
    main()
