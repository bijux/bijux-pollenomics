"""Exercise shard-specific observation with actual serial pytest processes."""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from bijux_pollenomics_dev.ci.formal.consumer_shards import (
    ConsumerPlan,
    build_plan,
    encode_plan,
    parse_plan,
    result_from_observation,
    validate_results,
)

HEAD = "a" * 40
RECEIPT = "b" * 64
NODE = "test_sample.py::test_checker"


def _run_worker(
    tmp_path: Path, action: str, *, extra: bool = False, existing: bool = False
) -> tuple[ConsumerPlan, subprocess.CompletedProcess[str], Path, Path]:
    source = tmp_path / "test_sample.py"
    source.write_text(
        "import os, subprocess, pytest\n"
        "def test_checker():\n"
        f"    {action}\n"
        "def test_other(): pass\n"
    )
    checker = str(Path(sys.executable).resolve())
    p = build_plan(
        head=HEAD,
        receipt_sha256=RECEIPT,
        nodes=(NODE,),
        required=(NODE,),
        checkers=((NODE, checker),),
        shard_count=1,
    )
    plan_path = tmp_path / "plan.json"
    plan_path.write_bytes(encode_plan(p))
    assert parse_plan(plan_path.read_bytes()) == p
    observation = tmp_path / "observation.json"
    if existing:
        observation.write_text("preserve")
    junit = tmp_path / "junit.xml"
    launcher = tmp_path / "launch.py"
    launcher.write_text(
        "import sys, pytest\n"
        "from bijux_pollenomics_dev.ci.formal import gate\n"
        "gate.CHECKERS = (gate.Checker('fixture', 'fixture', 'BIJUX_FIXTURE_CHECKER', "
        "(('test_sample', 'test_checker'),)),)\n"
        "gate.REQUIRED_CONSUMER_TESTS = (('test_sample', 'test_checker'),)\n"
        "raise SystemExit(pytest.main(sys.argv[1:]))\n"
    )
    env = dict(
        os.environ,
        BIJUX_FORMAL_SHARD_PLAN=str(plan_path),
        BIJUX_FORMAL_SHARD_INDEX="0",
        BIJUX_FORMAL_OBSERVATION_PATH=str(observation),
        BIJUX_FIXTURE_CHECKER=checker,
    )
    command = [
        sys.executable,
        str(launcher),
        "-c",
        "/dev/null",
        f"--rootdir={tmp_path}",
        "-q",
        "-p",
        "no:cacheprovider",
        "-p",
        "bijux_pollenomics_dev.ci.formal.consumer_junit",
        "-p",
        "bijux_pollenomics_dev.ci.formal.consumer_observation",
        f"--junitxml={junit}",
        NODE,
    ]
    if extra:
        command.append("test_sample.py::test_other")
    process = subprocess.run(
        command, cwd=tmp_path, env=env, capture_output=True, text=True, check=False
    )
    return p, process, observation, junit


def test_real_observer_attests_direct_checker_launch(tmp_path: Path) -> None:
    p, process, observation, junit = _run_worker(
        tmp_path,
        "subprocess.run([os.environ['BIJUX_FIXTURE_CHECKER'], '-c', 'pass'], check=True)",
    )
    assert process.returncode == 0, process.stdout + process.stderr
    result = result_from_observation(
        plan=p,
        shard=0,
        exit_code=process.returncode,
        junit=junit.read_bytes(),
        raw=observation.read_bytes(),
    )
    validate_results(p, (result,), head=HEAD, receipt_sha256=RECEIPT)


@pytest.mark.parametrize(
    "action",
    [
        "pass",
        "pytest.skip('not observed')",
        "subprocess.run(['/usr/bin/true'], check=True)",
        "subprocess.run([os.environ['BIJUX_FIXTURE_CHECKER'], '-c', 'pass'], check=True); assert False",
    ],
)
def test_missing_skipped_wrong_or_failed_checker_cannot_attest(
    tmp_path: Path, action: str
) -> None:
    _, process, observation, _ = _run_worker(tmp_path, action)
    assert process.returncode != 0
    assert not observation.exists()


def test_unassigned_collected_node_cannot_attest(tmp_path: Path) -> None:
    _, process, observation, _ = _run_worker(
        tmp_path,
        "subprocess.run([os.environ['BIJUX_FIXTURE_CHECKER'], '-c', 'pass'], check=True)",
        extra=True,
    )
    assert process.returncode != 0
    assert not observation.exists()


def test_observation_output_cannot_overwrite_existing_file(tmp_path: Path) -> None:
    _, process, observation, _ = _run_worker(
        tmp_path,
        "subprocess.run([os.environ['BIJUX_FIXTURE_CHECKER'], '-c', 'pass'], check=True)",
        existing=True,
    )
    assert process.returncode != 0
    assert observation.read_text() == "preserve"


@pytest.mark.parametrize(
    "change", [{"head": "c" * 40}, {"shard": True}, {"receipt_sha256": "c" * 64}]
)
def test_observation_parser_refuses_wrong_execution_identity(
    change: dict[str, object],
) -> None:
    p = build_plan(
        head=HEAD,
        receipt_sha256=RECEIPT,
        nodes=(NODE,),
        required=(NODE,),
        checkers=(),
        shard_count=1,
    )
    payload = {
        "schema_version": "formal-consumer-observation.v2",
        "plan_digest": p.digest,
        "head": p.head,
        "receipt_sha256": p.receipt_sha256,
        "shard": 0,
        "observed": [],
    }
    payload.update(change)
    with pytest.raises(ValueError):
        result_from_observation(
            plan=p, shard=0, exit_code=0, junit=b"", raw=json.dumps(payload).encode()
        )


def test_extra_checker_does_not_replace_or_expand_primary_attestation(
    tmp_path: Path,
) -> None:
    p, process, observation, junit = _run_worker(
        tmp_path,
        "subprocess.run(['/usr/bin/true'], check=True); "
        "subprocess.run([os.environ['BIJUX_FIXTURE_CHECKER'], '-c', 'pass'], check=True)",
    )
    assert process.returncode == 0, process.stdout + process.stderr
    result = result_from_observation(
        plan=p,
        shard=0,
        exit_code=process.returncode,
        junit=junit.read_bytes(),
        raw=observation.read_bytes(),
    )
    assert result.observed == p.checkers
    validate_results(p, (result,), head=HEAD, receipt_sha256=RECEIPT)


@pytest.mark.parametrize(
    "action,accepted",
    [
        (
            "subprocess.run([os.environ['CHECK_A'], '-c', 'pass'], check=True); subprocess.run([os.environ['CHECK_B']], check=True)",
            True,
        ),
        ("subprocess.run([os.environ['CHECK_A'], '-c', 'pass'], check=True)", False),
        ("subprocess.run([os.environ['CHECK_B']], check=True)", False),
        ("subprocess.run(['/usr/bin/false'], check=False)", False),
        ("pytest.skip('checker input unavailable')", False),
    ],
)
def test_shared_consumer_observes_each_owned_checker(
    tmp_path: Path, action: str, accepted: bool
) -> None:
    (tmp_path / "test_sample.py").write_text(
        "import os, subprocess, pytest\ndef test_checker():\n    " + action + "\n"
    )
    checker_a = str(Path(sys.executable).resolve())
    checker_b = "/usr/bin/true"
    plan = build_plan(
        head=HEAD,
        receipt_sha256=RECEIPT,
        nodes=(NODE,),
        required=(NODE,),
        checkers=((NODE, checker_a), (NODE, checker_b)),
        shard_count=1,
    )
    plan_path = tmp_path / "plan.json"
    plan_path.write_bytes(encode_plan(plan))
    observation = tmp_path / "observation.json"
    junit = tmp_path / "junit.xml"
    launcher = tmp_path / "launch.py"
    launcher.write_text(
        "import sys, pytest\n"
        "from bijux_pollenomics_dev.ci.formal import gate\n"
        "gate.CHECKERS = (gate.Checker('a','a','CHECK_A',(('test_sample','test_checker'),)),"
        "gate.Checker('b','b','CHECK_B',(('test_sample','test_checker'),)))\n"
        "gate.REQUIRED_CONSUMER_TESTS = (('test_sample','test_checker'),)\n"
        "raise SystemExit(pytest.main(sys.argv[1:]))\n"
    )
    environment = dict(
        os.environ,
        BIJUX_FORMAL_SHARD_PLAN=str(plan_path),
        BIJUX_FORMAL_SHARD_INDEX="0",
        BIJUX_FORMAL_OBSERVATION_PATH=str(observation),
        CHECK_A=checker_a,
        CHECK_B=checker_b,
    )
    process = subprocess.run(
        [
            sys.executable,
            str(launcher),
            "-c",
            "/dev/null",
            f"--rootdir={tmp_path}",
            "-q",
            "-p",
            "no:cacheprovider",
            "-p",
            "bijux_pollenomics_dev.ci.formal.consumer_junit",
            "-p",
            "bijux_pollenomics_dev.ci.formal.consumer_observation",
            f"--junitxml={junit}",
            NODE,
        ],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert (process.returncode == 0) is accepted, process.stdout + process.stderr
    if accepted:
        result = result_from_observation(
            plan=plan,
            shard=0,
            exit_code=process.returncode,
            junit=junit.read_bytes(),
            raw=observation.read_bytes(),
        )
        assert result.observed == plan.checkers
        validate_results(plan, (result,), head=HEAD, receipt_sha256=RECEIPT)
    else:
        assert not observation.exists()
