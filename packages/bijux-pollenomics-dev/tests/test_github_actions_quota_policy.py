"""GitHub Actions runner-allocation policy contracts."""

from __future__ import annotations

from itertools import product
import json
from pathlib import Path
import re

import pytest
import yaml

from bijux_pollenomics.config import DEFAULT_PUBLISHED_COUNTRIES
from bijux_pollenomics.reporting.bundles.report_partitions import (
    build_report_partition_plan,
)

REPO_ROOT = Path(__file__).resolve().parents[3]
DEPENDABOT_SKIP = "github.event.pull_request.user.login != 'dependabot[bot]'"
DEPENDABOT_NOTIFICATION_WORKFLOWS = {"dependency-notice.yml"}
DEPENDABOT_NAME_PREFIX = "${{ (github.event.pull_request.user.login == 'dependabot[bot]' || (github.event.pull_request.user.login == 'github-actions[bot]' && github.event.pull_request.head.ref == 'automation/dependency-lock-refresh')) && 'unverified dependency / ' || '' }}"
DEPENDENCY_NOTICE_CONDITION = "${{ github.event.pull_request.user.login == 'dependabot[bot]' || (github.event.pull_request.user.login == 'github-actions[bot]' && github.event.pull_request.head.ref == 'automation/dependency-lock-refresh') }}"
MATRIX_REFERENCE = re.compile(r"\$\{\{\s*matrix\.([a-zA-Z0-9_-]+)\s*\}\}")
PULL_REQUEST_EVENTS = {
    "pull_request",
    "pull_request_review",
    "pull_request_target",
}
FORMAL_SHARD_EXPRESSION = "${{ fromJSON((github.event_name == 'workflow_dispatch' && inputs.compare_twelve_shards) && '[0,1,2,3,4,5,6,7,8,9,10,11]' || '[0,1,2,3,4,5,6,7]') }}"
FORMAL_DISPATCH_GUARD = "${{ ((github.event_name != 'pull_request' && github.event_name != 'pull_request_target' && github.event_name != 'pull_request_review') || (github.event.pull_request.user.login != 'dependabot[bot]' && (github.event.pull_request.user.login != 'github-actions[bot]' || github.event.pull_request.head.ref != 'automation/dependency-lock-refresh'))) && (github.event_name == 'workflow_dispatch' && inputs.INPUT) }}"
FORMAL_DISPATCH_JOBS = {
    "checkout-pack-source": "compare_pack_consumers",
    "packed-consumer-shards": "compare_pack_consumers",
    "packed-consumer-comparison": "compare_pack_consumers",
    "serial-reference": "serial_reference",
    "serial-comparison": "serial_reference",
}
RULESET_PATH = REPO_ROOT / ".github" / "rulesets" / "main-branch-protection.json"
STATUS_DOCUMENTATION_PATH = REPO_ROOT / ".github" / "required-status-checks.md"


def declared_matrix_values(value: object) -> object:
    """Resolve known dynamic dimensions for pull-request events only."""
    if value == FORMAL_SHARD_EXPRESSION:
        return [str(shard) for shard in range(8)]
    if value != "${{ fromJSON(needs.rebuild-plan.outputs.scope_partitions) }}":
        return value
    policy = json.loads(
        (REPO_ROOT / "configs/ci/reproducible-report-build.json").read_text()
    )
    plan = build_report_partition_plan(
        DEFAULT_PUBLISHED_COUNTRIES,
        country_group_size=policy["partitioning"]["country_group_size"],
    )
    return [part.identity for part in plan.partitions if part.kind != "foundation"]


def workflow_documents() -> list[tuple[Path, dict[str, object]]]:
    workflows = []
    for path in sorted((REPO_ROOT / ".github" / "workflows").glob("*.yml")):
        document = yaml.load(path.read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
        assert isinstance(document, dict), f"{path.name} must contain a YAML mapping"
        workflows.append((path, document))
    return workflows


def matrix_replacements(
    *,
    matrix: dict[str, object],
    matrix_keys: list[str],
    workflow_name: str,
    job_name: str,
) -> list[dict[str, str]]:
    replacements: list[dict[str, str]] = []
    dimensions: list[list[str]] = []
    for key in matrix_keys:
        if key not in matrix:
            continue
        values = declared_matrix_values(matrix[key])
        assert isinstance(values, list), (
            f"{workflow_name} job {job_name} matrix must resolve {key}"
        )
        assert all(isinstance(value, str) for value in values)
        dimensions.append(values)

    if len(dimensions) == len(matrix_keys):
        for combination in product(*dimensions):
            replacements.append(dict(zip(matrix_keys, combination, strict=True)))

    included = matrix.get("include", [])
    assert isinstance(included, list)
    for entry in included:
        assert isinstance(entry, dict)
        if not all(key in entry for key in matrix_keys):
            continue
        assert all(isinstance(entry[key], str) for key in matrix_keys)
        replacements.append({key: entry[key] for key in matrix_keys})

    assert replacements, (
        f"{workflow_name} job {job_name} matrix must resolve {', '.join(matrix_keys)}"
    )
    return replacements


def test_dynamic_report_matrix_preserves_every_concrete_check_name() -> None:
    replacements = matrix_replacements(
        matrix={
            "lane": ["reference", "replay"],
            "partition": "${{ fromJSON(needs.rebuild-plan.outputs.scope_partitions) }}",
        },
        matrix_keys=["lane", "partition"],
        workflow_name="scientific-verification.yml",
        job_name="rebuild-scopes",
    )
    scopes = declared_matrix_values(
        "${{ fromJSON(needs.rebuild-plan.outputs.scope_partitions) }}"
    )
    assert isinstance(scopes, list) and scopes
    assert {(row["lane"], row["partition"]) for row in replacements} == {
        (lane, scope) for lane in ("reference", "replay") for scope in scopes
    }


def render_check_name(
    check_name: str,
    replacements: dict[str, str],
) -> str:
    return MATRIX_REFERENCE.sub(
        lambda match: replacements[match.group(1)],
        check_name,
    )


def pull_request_check_names() -> set[str]:
    names = set()
    for path, document in workflow_documents():
        events = document.get("on")
        assert isinstance(events, dict), f"{path.name} must define workflow events"
        if not PULL_REQUEST_EVENTS.intersection(events):
            continue

        jobs = document.get("jobs")
        assert isinstance(jobs, dict), f"{path.name} must define workflow jobs"
        for job_name, job in jobs.items():
            assert isinstance(job, dict), (
                f"{path.name} job {job_name} must be a mapping"
            )
            if path.name == "lra-exact-inputs.yml" and job_name in FORMAL_DISPATCH_JOBS:
                assert job.get("if") == FORMAL_DISPATCH_GUARD.replace(
                    "inputs.INPUT", f"inputs.{FORMAL_DISPATCH_JOBS[job_name]}"
                ), f"{job_name} dispatch guard changed; review PR eligibility"
                continue
            check_name = job.get("name", job_name)
            assert isinstance(check_name, str)
            check_name = check_name.removeprefix(DEPENDABOT_NAME_PREFIX)
            matrix_keys = sorted(set(MATRIX_REFERENCE.findall(check_name)))
            if not matrix_keys:
                names.add(check_name)
                continue

            strategy = job.get("strategy")
            assert isinstance(strategy, dict), (
                f"{path.name} job {job_name} must define a matrix strategy"
            )
            matrix = strategy.get("matrix")
            assert isinstance(matrix, dict)
            for replacements in matrix_replacements(
                matrix=matrix,
                matrix_keys=matrix_keys,
                workflow_name=path.name,
                job_name=job_name,
            ):
                names.add(render_check_name(check_name, replacements))
    return names


def required_status_check_names() -> set[str]:
    ruleset = json.loads(RULESET_PATH.read_text(encoding="utf-8"))
    required_status_rules = [
        rule for rule in ruleset["rules"] if rule["type"] == "required_status_checks"
    ]
    assert len(required_status_rules) == 1
    return {
        check["context"]
        for check in required_status_rules[0]["parameters"]["required_status_checks"]
    }


def standard_owned_job_is_unreachable(
    job_name: str, jobs: dict[str, object], visited: frozenset[str] = frozenset()
) -> bool:
    """Prove that an ordinary dependent job cannot run in this consumer."""
    assert job_name not in visited, "workflow job dependencies must be acyclic"
    job = jobs[job_name]
    assert isinstance(job, dict)
    condition = job.get("if", "")
    if condition in {
        "${{ github.repository == 'bijux/bijux-std' }}",
        "${{ always() && github.repository == 'bijux/bijux-std' }}",
    }:
        return True
    assert isinstance(condition, str)
    if "always()" in condition:
        return False
    needs = job.get("needs", [])
    if isinstance(needs, str):
        needs = [needs]
    assert isinstance(needs, list)
    return any(
        standard_owned_job_is_unreachable(name, jobs, visited | {job_name})
        for name in needs
    )


def test_optional_pull_request_jobs_preserve_dependency_runner_policy() -> None:
    for path, document in workflow_documents():
        if path.name in DEPENDABOT_NOTIFICATION_WORKFLOWS:
            continue
        events = document.get("on")
        assert isinstance(events, dict), f"{path.name} must define workflow events"
        if not PULL_REQUEST_EVENTS.intersection(events):
            continue

        jobs = document.get("jobs")
        assert isinstance(jobs, dict), f"{path.name} must define workflow jobs"
        for job_name, job in jobs.items():
            assert isinstance(job, dict), (
                f"{path.name} job {job_name} must be a mapping"
            )
            condition = job.get("if", "")
            assert isinstance(condition, str)
            if path.name == "bijux-std.yml" and standard_owned_job_is_unreachable(
                job_name, jobs
            ):
                continue
            assert DEPENDABOT_SKIP in condition, (
                f"{path.name} job {job_name} must skip Dependabot PRs "
                "before allocating a runner"
            )


def test_required_status_checks_are_emitted_by_pull_request_workflows() -> None:
    required = required_status_check_names()
    missing = required - pull_request_check_names()

    assert not missing, (
        "required status checks must be emitted by pull-request workflows: "
        f"{sorted(missing)}"
    )


def test_required_status_check_documentation_matches_ruleset() -> None:
    documented = set(
        re.findall(
            r"^- `([^`]+)` \(from workflow ",
            STATUS_DOCUMENTATION_PATH.read_text(encoding="utf-8"),
            flags=re.MULTILINE,
        )
    )

    assert documented == required_status_check_names()


def test_dependency_proposals_cannot_allocate_package_runners_or_required_names() -> (
    None
):
    workflow = dict(workflow_documents())[REPO_ROOT / ".github/workflows/verify.yml"]
    jobs = workflow["jobs"]
    assert isinstance(jobs, dict)
    assert set(jobs) == {"repository", "package", "verification_ready"}
    for job in jobs.values():
        assert isinstance(job, dict)
        assert DEPENDABOT_SKIP in str(job.get("if", ""))
        assert str(job["name"]).startswith(DEPENDABOT_NAME_PREFIX)
    events = workflow["on"]
    assert isinstance(events, dict)
    assert "push" not in events


def test_dependency_notice_is_bounded_read_only_and_cannot_merge() -> None:
    workflow = dict(workflow_documents())[
        REPO_ROOT / ".github/workflows/dependency-notice.yml"
    ]
    assert workflow["permissions"] == {"contents": "read"}
    jobs = workflow["jobs"]
    assert isinstance(jobs, dict)
    assert set(jobs) == {"notice"}
    notice = jobs["notice"]
    assert isinstance(notice, dict)
    assert notice["name"] == "dependency / owner review notice"
    assert notice["timeout-minutes"] == "1"
    assert notice["if"] == DEPENDENCY_NOTICE_CONDITION
    assert all("uses" not in step for step in notice["steps"])
    script = "\n".join(step.get("run", "") for step in notice["steps"])
    for forbidden in (
        "gh api",
        "gh pr merge",
        "checkout",
        "uv sync",
        "make lint",
        "make test",
    ):
        assert forbidden not in script
    automerge = dict(workflow_documents())[
        REPO_ROOT / ".github/workflows/automerge-pr.yml"
    ]
    events = automerge["on"]
    assert isinstance(events, dict)
    assert set(events) == {"workflow_dispatch"}
    assert automerge["permissions"] == {"contents": "read"}
    jobs = automerge["jobs"]
    assert isinstance(jobs, dict)
    for job in jobs.values():
        assert isinstance(job, dict)
        steps = job["steps"]
        assert isinstance(steps, list)
        assert all(isinstance(step, dict) and "uses" not in step for step in steps)


def test_formal_consumer_matrix_uses_only_pull_request_shards() -> None:
    names = pull_request_check_names()
    assert {f"formal consumer shard {i}" for i in range(8)} <= names
    assert not {f"formal consumer shard {i}" for i in range(8, 12)} & names
    assert "formal packed consumer shard 0" not in names
    assert "formal serial reference" not in names


def test_changed_dynamic_matrix_is_not_guessed() -> None:
    with pytest.raises(AssertionError, match="matrix must resolve shard"):
        matrix_replacements(
            matrix={
                "shard": FORMAL_SHARD_EXPRESSION.replace("0,1,2,3,4,5,6,7]", "0,1]")
            },
            matrix_keys=["shard"],
            workflow_name="lra-exact-inputs.yml",
            job_name="consumer-shards",
        )


def test_changed_formal_dispatch_guard_requires_review(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    document = {
        "on": {"pull_request": {}},
        "jobs": {"serial-reference": {"if": "true"}},
    }
    monkeypatch.setattr(
        __import__(__name__, fromlist=["workflow_documents"]),
        "workflow_documents",
        lambda: [(Path("lra-exact-inputs.yml"), document)],
    )
    with pytest.raises(AssertionError, match="dispatch guard changed"):
        pull_request_check_names()


def test_delivery_preflight_runs_status_policy_for_its_inputs() -> None:
    workflow = dict(workflow_documents())[
        REPO_ROOT / ".github/workflows/delivery-preflight.yml"
    ]
    events = workflow["on"]
    assert isinstance(events, dict)
    pull_request = events["pull_request"]
    assert isinstance(pull_request, dict)
    paths = pull_request["paths"]
    assert isinstance(paths, list)
    assert {
        ".github/workflows/**",
        ".github/rulesets/main-branch-protection.json",
        ".github/required-status-checks.md",
        "packages/bijux-pollenomics-dev/tests/test_github_actions_quota_policy.py",
        "configs/ci/reproducible-report-build.json",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/bundles/report_partitions/**",
        "packages/bijux-pollenomics/src/bijux_pollenomics/config.py",
    } <= set(paths)
    jobs = workflow["jobs"]
    assert isinstance(jobs, dict)
    steps = jobs["delivery-preflight-tests"]["steps"]
    assert any(
        "packages/bijux-pollenomics-dev/tests/test_github_actions_quota_policy.py"
        in str(step.get("run", ""))
        for step in steps
    )


def test_unknown_dimension_cannot_be_hidden_by_include() -> None:
    with pytest.raises(AssertionError, match="matrix must resolve shard"):
        matrix_replacements(
            matrix={"shard": "${{ unknown }}", "include": [{"shard": "0"}]},
            matrix_keys=["shard"],
            workflow_name="lra-exact-inputs.yml",
            job_name="consumer-shards",
        )


def test_include_only_matrix_remains_supported() -> None:
    assert matrix_replacements(
        matrix={"include": [{"shard": "alpha"}, {"shard": "beta"}]},
        matrix_keys=["shard"],
        workflow_name="fixture.yml",
        job_name="fixture",
    ) == [{"shard": "alpha"}, {"shard": "beta"}]


def test_missing_axis_does_not_hide_an_unknown_present_axis() -> None:
    with pytest.raises(AssertionError, match="matrix must resolve shard"):
        matrix_replacements(
            matrix={
                "shard": "${{ unknown }}",
                "include": [{"lane": "x", "shard": "0"}],
            },
            matrix_keys=["lane", "shard"],
            workflow_name="fixture.yml",
            job_name="fixture",
        )
