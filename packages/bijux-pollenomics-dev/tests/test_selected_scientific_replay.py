"""Receipt-bound scientific replay selection."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.path_selection import load_contract
from bijux_pollenomics_dev.ci.test_shards.selected_science import select_replay

ROOT = Path(__file__).resolve().parents[3]
BASE = "a" * 40
HEAD = "b" * 40


def receipt(*paths: str) -> dict[str, Any]:
    return {
        "schema_version": "scientific-change-receipt.v1",
        "event": "pull_request",
        "base_sha": BASE,
        "candidate_sha": HEAD,
        "changed_paths": list(paths),
        "comparison_sha256": "c" * 64,
    }


def choose(
    value: dict[str, Any],
    *,
    event: str = "pull_request",
    base: str = BASE,
    head: str = HEAD,
) -> bool:
    contract = load_contract(ROOT / "configs/ci/scientific-change-impact.json")
    return select_replay(
        value, event=event, base=base, candidate=head, contract=contract
    )


def test_relevant_engine_path_selects_independent_replay() -> None:
    assert choose(
        receipt(
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py"
        )
    )


@pytest.mark.parametrize(
    "path",
    [
        "README.md",
        "pyproject.toml",
        "uv.lock",
        "packages/pollenomics/src/pollenomics/__init__.py",
        "reports/science/reveals-theory-paper.md",
        ".github/workflows/verify.yml",
    ],
)
def test_known_unexamined_normal_paths_conservatively_select_replay(path: str) -> None:
    assert choose(receipt(path))


def test_unrelated_changelog_records_not_selected() -> None:
    assert not choose(receipt("CHANGELOG.md"))


@pytest.mark.parametrize(
    "paths",
    [[], ["unclassified/unknown.txt"], ["../bad"], ["CHANGELOG.md", "CHANGELOG.md"]],
)
def test_unknown_unsafe_empty_and_duplicate_paths_refuse(paths: list[str]) -> None:
    with pytest.raises(ValueError):
        choose(receipt(*paths))


def test_stale_sha_wrong_event_and_malformed_receipt_refuse() -> None:
    original = receipt("CHANGELOG.md")
    for value, event, base, head in (
        (original, "merge_group", BASE, HEAD),
        (original, "pull_request", HEAD, HEAD),
        (original, "pull_request", BASE, BASE),
        ({**original, "comparison_sha256": "bad"}, "pull_request", BASE, HEAD),
        ({**original, "unexpected": True}, "pull_request", BASE, HEAD),
    ):
        with pytest.raises(ValueError):
            choose(value, event=event, base=base, head=head)


def test_merge_group_uses_its_own_bound_event() -> None:
    value = {**receipt("CHANGELOG.md"), "event": "merge_group"}
    assert not choose(value, event="merge_group")


def test_execution_receipts_reject_skipped_and_stale_replay(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.ci.test_shards.selected_science import reconcile_replay

    node = "test_paired_rational_oracle.py::test_case"
    base = {
        "schema_version": "pytest-shard-receipt.v2",
        "revision": HEAD,
        "index": 0,
        "count": 1,
        "exit_code": 0,
        "universe": [node],
        "selected": [node],
        "collection_issues": [],
    }
    plan = {**base, "collection_only": True, "completed": [], "outcomes": []}
    phases = [
        {
            "kind": "test",
            "phase": phase,
            "outcome": "passed",
            "reason": None,
            "xfail": None,
        }
        for phase in ("setup", "call", "teardown")
    ]
    execution: dict[str, Any] = {
        **base,
        "collection_only": False,
        "completed": [node],
        "outcomes": [{"nodeid": node, "phases": phases}],
    }
    plan_path, result_path = tmp_path / "plan.json", tmp_path / "result.json"
    plan_path.write_text(json.dumps(plan))
    result_path.write_text(json.dumps(execution))
    assert reconcile_replay(plan_path, result_path, HEAD) == 1
    execution["outcomes"][0]["phases"][1]["outcome"] = "skipped"
    result_path.write_text(json.dumps(execution))
    with pytest.raises(ValueError):
        reconcile_replay(plan_path, result_path, HEAD)
    with pytest.raises(ValueError):
        reconcile_replay(plan_path, result_path, "d" * 40)


def test_ci_selected_without_executed_cases_is_nonpass(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import shutil
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals, selected_science

    contract = tmp_path / "configs/ci/scientific-change-impact.json"
    contract.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "configs/ci/scientific-change-impact.json", contract)
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"sha": BASE}}}))
    source = (
        tmp_path / "artifacts/bijux-pollenomics-dev/lint/scientific-change/receipt.json"
    )
    source.parent.mkdir(parents=True)
    source.write_text(
        json.dumps(
            receipt(
                "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py"
            )
        )
    )
    monkeypatch.chdir(tmp_path)
    for key, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_SHA": HEAD,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(required_reveals, "_head", lambda _: HEAD)
    monkeypatch.setattr(required_reveals, "_check_clean_inputs", lambda _: None)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0),
    )
    monkeypatch.setattr(selected_science, "_run_replay", lambda *args: 0)
    with pytest.raises(ValueError):
        selected_science.main()
    assert not list(
        (tmp_path / "artifacts/bijux-pollenomics-dev/lint/selected-science").glob(
            "*/result.json"
        )
    )


def test_ci_refuses_change_receipt_mutation_during_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import shutil
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals, selected_science

    contract = tmp_path / "configs/ci/scientific-change-impact.json"
    contract.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "configs/ci/scientific-change-impact.json", contract)
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"base": {"sha": BASE}}}))
    source = (
        tmp_path / "artifacts/bijux-pollenomics-dev/lint/scientific-change/receipt.json"
    )
    source.parent.mkdir(parents=True)
    source.write_text(
        json.dumps(
            receipt(
                "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py"
            )
        )
    )
    monkeypatch.chdir(tmp_path)
    for key, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": "pull_request",
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_SHA": HEAD,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(required_reveals, "_head", lambda _: HEAD)
    monkeypatch.setattr(required_reveals, "_check_clean_inputs", lambda _: None)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0),
    )

    def mutate(*args: object) -> int:
        source.write_text(json.dumps(receipt("CHANGELOG.md")))
        return 3

    monkeypatch.setattr(selected_science, "_run_replay", mutate)
    with pytest.raises(ValueError, match="receipt.*changed"):
        selected_science.main()


def test_unknown_receipt_schema_is_nonpass() -> None:
    value = {**receipt("CHANGELOG.md"), "schema_version": "future-schema"}
    with pytest.raises(ValueError):
        choose(value)


@pytest.mark.parametrize("event_name", ["pull_request", "merge_group"])
def test_ci_unrelated_change_records_not_selected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, event_name: str
) -> None:
    import shutil
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals, selected_science

    contract = tmp_path / "configs/ci/scientific-change-impact.json"
    contract.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "configs/ci/scientific-change-impact.json", contract)
    event = tmp_path / "event.json"
    payload = (
        {"pull_request": {"base": {"sha": BASE}}}
        if event_name == "pull_request"
        else {"merge_group": {"base_sha": BASE, "head_sha": HEAD}}
    )
    event.write_text(json.dumps(payload))
    source = (
        tmp_path / "artifacts/bijux-pollenomics-dev/lint/scientific-change/receipt.json"
    )
    source.parent.mkdir(parents=True)
    source.write_text(json.dumps({**receipt("CHANGELOG.md"), "event": event_name}))
    monkeypatch.chdir(tmp_path)
    for key, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": event_name,
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_SHA": HEAD,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(required_reveals, "_head", lambda _: HEAD)
    monkeypatch.setattr(required_reveals, "_check_clean_inputs", lambda _: None)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0),
    )

    def no_execution(*args: object) -> None:
        raise AssertionError("unrelated change invoked science replay")

    monkeypatch.setattr(selected_science, "_run_replay", no_execution)
    selected_science.main()
    results = list(
        (tmp_path / "artifacts/bijux-pollenomics-dev/lint/selected-science").glob(
            "*/result.json"
        )
    )
    assert len(results) == 1
    result = json.loads(results[0].read_text())
    assert result["status"] == "not_selected" and result["executed"] == 0
    assert result["candidate_sha"] == HEAD and result["base_sha"] == BASE


def test_unknown_ci_event_refuses(monkeypatch: pytest.MonkeyPatch) -> None:
    from bijux_pollenomics_dev.ci.test_shards import selected_science

    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "unrecognized")
    with pytest.raises(ValueError, match="event"):
        selected_science.main()


@pytest.mark.parametrize("event_name", ["pull_request", "merge_group"])
def test_ci_relevant_change_runs_exact_candidate_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, event_name: str
) -> None:
    import shutil
    from types import SimpleNamespace

    from bijux_pollenomics_dev.ci.test_shards import required_reveals, selected_science

    contract = tmp_path / "configs/ci/scientific-change-impact.json"
    contract.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / "configs/ci/scientific-change-impact.json", contract)
    event = tmp_path / "event.json"
    payload = (
        {"pull_request": {"base": {"sha": BASE}}}
        if event_name == "pull_request"
        else {"merge_group": {"base_sha": BASE, "head_sha": HEAD}}
    )
    event.write_text(json.dumps(payload))
    source = (
        tmp_path / "artifacts/bijux-pollenomics-dev/lint/scientific-change/receipt.json"
    )
    source.parent.mkdir(parents=True)
    source.write_text(
        json.dumps(
            {
                **receipt(
                    "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py"
                ),
                "event": event_name,
            }
        )
    )
    monkeypatch.chdir(tmp_path)
    for key, value in {
        "GITHUB_ACTIONS": "true",
        "GITHUB_EVENT_NAME": event_name,
        "GITHUB_EVENT_PATH": str(event),
        "GITHUB_SHA": HEAD,
    }.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setattr(required_reveals, "_head", lambda _: HEAD)
    monkeypatch.setattr(required_reveals, "_check_clean_inputs", lambda _: None)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(returncode=0),
    )
    seen = []

    def execute(
        root: Path, revision: str, environment: dict[str, str], destination: Path
    ) -> int:
        seen.append((root, revision, environment["GITHUB_SHA"]))
        return 3

    monkeypatch.setattr(selected_science, "_run_replay", execute)
    selected_science.main()
    assert seen == [(tmp_path, HEAD, HEAD)]
    result = json.loads(
        next(
            (tmp_path / "artifacts/bijux-pollenomics-dev/lint/selected-science").glob(
                "*/result.json"
            )
        ).read_text()
    )
    assert result["status"] == "passed" and result["executed"] == 3
    assert result["candidate_sha"] == HEAD and result["base_sha"] == BASE


@pytest.mark.parametrize(
    "path",
    [
        "formal/Pollenomics/Commands/Data/Pairing.lean",
        "formal/Tests/Data/PairingAudit.lean",
        "formal/Pollenomics.lean",
        "formal/Pollenomics/Data/Pairing.lean",
        "formal/README.md",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/formal/axioms.py",
        "formal/lakefile.toml",
        "formal/lean-toolchain",
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_axioms.py",
    ],
)
def test_formal_science_paths_select_replay(path: str) -> None:
    assert choose(receipt(path))


def test_formal_science_with_unknown_path_still_refuses() -> None:
    with pytest.raises(ValueError, match="selection unresolved"):
        choose(
            receipt("formal/Pollenomics/Data/Pairing.lean", "unclassified/unknown.txt")
        )
