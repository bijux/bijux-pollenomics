from __future__ import annotations

import json
import os
from pathlib import Path
import re
import shlex
import subprocess

import pytest

from bijux_pollenomics.governance.country_coverage import INPUT_PATHS
from bijux_pollenomics.provenance import gates as gate_module
from bijux_pollenomics.provenance.gates import build_product_gate_specification
from tests.support.repository import REPOSITORY_ROOT


def test_product_map_gate_binds_generated_report_tree() -> None:
    repository_root = REPOSITORY_ROOT

    specification = build_product_gate_specification(repository_root, "map")

    assert "docs/report" in specification.input_paths
    reporting_tests = "packages/bijux-pollenomics/tests/unit/reporting"
    assert reporting_tests in specification.argv
    assert reporting_tests in specification.input_paths
    assert specification.timeout_seconds == 540.0
    runtime_identity = dict(specification.runtime_identity)
    assert runtime_identity["command_executable_path"].endswith("/pytest")
    if os.path.isfile(runtime_identity["command_executable_path"]):
        assert runtime_identity["command_executable_sha256"].startswith("sha256:")
    else:
        assert runtime_identity["command_executable_sha256"] == "unavailable"
    assert runtime_identity["runner_python"]
    assert runtime_identity["python_implementation"]
    assert runtime_identity["python_version"]


def test_doc_count_gate_attests_exact_shard_receipt_reconciliation() -> None:
    specification = build_product_gate_specification(REPOSITORY_ROOT, "doc-counts")

    assert specification.argv[1:3] == (
        "-m",
        "bijux_pollenomics_dev.ci.test_shards",
    )
    assert "--expected-universe-file" in specification.argv
    assert "--junit-output" in specification.argv
    assert specification.argv[specification.argv.index("--count") + 1] == "2"
    assert specification.argv[specification.argv.index("--revision") + 1] == (
        subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=REPOSITORY_ROOT,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()
    )
    assert {
        ".github/workflows/scientific-verification.yml",
        "artifacts/execution-control/doc-count-plan",
        "artifacts/execution-control/doc-count-shards",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/test_shards",
    } <= set(specification.input_paths)
    assert dict(specification.environment)["PYTHONPATH"].split(os.pathsep) == [
        str(REPOSITORY_ROOT / "packages" / name / "src")
        for name in (
            "bijux-pollenomics",
            "bijux-pollenomics-dev",
            "bijux-pollenomics-lra",
            "pollenomics",
        )
    ]
    assert specification.timeout_seconds == 120.0


def test_make_gate_inputs_and_timeout_match_product_specifications() -> None:
    repository_root = REPOSITORY_ROOT
    environment = {
        key: value
        for key, value in os.environ.items()
        if key != "POLLENOMICS_GATE_TIMEOUT_SECONDS"
    }
    completed = subprocess.run(
        ["make", "-pn"],
        cwd=repository_root,
        env=environment,
        check=True,
        capture_output=True,
        text=True,
    )

    prefixes = {
        "science": "SCIENCE",
        "data": "DATA",
        "map": "MAP",
        "provenance": "PROVENANCE",
        "doc-counts": "DOC_COUNT",
    }
    for gate_id, prefix in prefixes.items():
        match = re.search(
            rf"^POLLENOMICS_{prefix}_INPUTS := (.*)$",
            completed.stdout,
            flags=re.MULTILINE,
        )
        assert match is not None
        make_inputs = tuple(sorted(match.group(1).split()))
        specification = build_product_gate_specification(repository_root, gate_id)
        assert make_inputs == specification.input_paths
        expected_timeout = 120.0 if gate_id == "doc-counts" else 540.0
        assert specification.timeout_seconds == expected_timeout
        assert {
            "Makefile",
            "makes/pollenomics-verification.mk",
            "packages/bijux-pollenomics/pyproject.toml",
            "pyproject.toml",
            "uv.lock",
        } <= set(specification.input_paths)
        if gate_id == "doc-counts":
            assert set(INPUT_PATHS) <= set(specification.input_paths)

        for test_name in gate_module._GATE_TESTS[gate_id]:
            test_path = (
                repository_root
                / "packages/bijux-pollenomics/tests/regression/test_docs_breadth.py"
                if test_name.startswith("../regression/")
                else repository_root
                / "packages/bijux-pollenomics/tests/unit"
                / test_name
            )
            assert test_path.exists(), test_path

    assert re.search(
        r"^POLLENOMICS_GATE_TIMEOUT_SECONDS = 540$",
        completed.stdout,
        flags=re.MULTILINE,
    )
    assert re.search(
        r"^POLLENOMICS_DOC_COUNT_REDUCER_TIMEOUT_SECONDS := 120$",
        completed.stdout,
        flags=re.MULTILINE,
    )


def test_gate_inputs_recursively_bind_owned_python_sources() -> None:
    source_root = REPOSITORY_ROOT / "packages/bijux-pollenomics/src/bijux_pollenomics"
    owned_roots = {
        "science": ("analysis", "core", "evidence"),
        "data": ("adna", "collection"),
        "map": ("evidence", "reporting"),
        "provenance": (
            "analysis/propagation",
            "core",
            "evidence/classification",
            "evidence/sources/neotoma",
            "provenance",
        ),
        "doc-counts": ("governance", "reporting/review"),
    }

    for gate_id, relative_roots in owned_roots.items():
        specification = build_product_gate_specification(REPOSITORY_ROOT, gate_id)
        expected = {
            path.relative_to(REPOSITORY_ROOT).as_posix()
            for relative_root in relative_roots
            for path in (source_root / relative_root).rglob("*.py")
        }
        assert expected <= set(specification.input_paths)


def test_make_release_evidence_does_not_rerun_recorded_gates() -> None:
    repository_root = REPOSITORY_ROOT

    completed = subprocess.run(
        ["make", "-n", "release-evidence"],
        cwd=repository_root,
        check=True,
        capture_output=True,
        text=True,
    )

    assert not _release_evidence_reruns_gates(completed.stdout)
    modules = [
        words[words.index("-m") + 1]
        for line in completed.stdout.replace("\\\n", " ").splitlines()
        if "-m" in (words := shlex.split(line))
    ]
    assert "bijux_pollenomics.provenance.gates.temporary" in modules
    assert "bijux_pollenomics.provenance.gates" not in modules
    assert "bijux_pollenomics.provenance.gate_runner" not in modules
    assert "provenance request" in completed.stdout
    assert "provenance write" in completed.stdout


def test_make_has_explicit_gate_refresh_and_candidate_addressed_outputs() -> None:
    repository_root = REPOSITORY_ROOT
    makefile = (repository_root / "makes/pollenomics-verification.mk").read_text(
        encoding="utf-8"
    )

    assert (
        "refresh-release-gates: verify-science verify-data verify-map "
        "verify-provenance verify-doc-counts"
    ) in makefile
    assert "release-evidence: release-evidence-request" in makefile
    assert "release-evidence: verify-science" not in makefile
    assert "release-evidence/$(POLLENOMICS_RELEASE_CANDIDATE_ID)" in makefile


def test_release_gate_inputs_match_policy_bundles() -> None:
    policy = json.loads(
        (REPOSITORY_ROOT / "configs/release_evidence_policy.json").read_text(
            encoding="utf-8"
        )
    )
    artifacts = {entry["identity"]: entry for entry in policy["required_artifacts"]}
    specification = build_product_gate_specification(REPOSITORY_ROOT, "provenance")
    makefile = (REPOSITORY_ROOT / "makes/pollenomics-verification.mk").read_text(
        encoding="utf-8"
    )

    for identity, variable in (
        ("classification", "POLLENOMICS_CLASSIFICATION_EVIDENCE"),
        ("propagation", "POLLENOMICS_PROPAGATION_EVIDENCE"),
    ):
        bundle = artifacts[identity]["path"].removesuffix("/manifest.json")
        assert bundle in specification.input_paths
        assert f"{variable} := {bundle}\n" in makefile

    gate_directory = specification.artifacts_directory
    assert gate_directory == "artifacts/release-verification/gates"
    assert f"POLLENOMICS_GATE_ARTIFACTS := {gate_directory}\n" in makefile
    for gate_id in policy["required_gate_ids"]:
        assert artifacts[f"gate-{gate_id}"]["path"] == (
            f"{gate_directory}/{gate_id}.json"
        )


def _release_evidence_reruns_gates(stdout: str) -> bool:
    """Recognize direct gate and pytest commands in Make's printed recipes."""
    for line in stdout.replace("\\\n", " ").splitlines():
        lexer = shlex.shlex(line, posix=True, punctuation_chars=";&|")
        lexer.whitespace_split = True
        lexer.commenters = ""
        tokens = list(lexer)
        for option, module in zip(tokens, tokens[1:], strict=False):
            if option == "-m" and module in {
                "pytest",
                "bijux_pollenomics.provenance.gate_runner",
                "bijux_pollenomics.provenance.gates",
            }:
                return True
        command_start = True
        for token in tokens:
            if token in {";", "&&", "||", "|", "&"}:
                command_start = True
            elif command_start:
                if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*=.*", token):
                    continue
                if token in {"env", "-i", "--ignore-environment"}:
                    continue
                if Path(token).name in {"pytest", "py.test"}:
                    return True
                command_start = False
    return False


@pytest.mark.parametrize(
    ("command", "reruns_gates"),
    [
        (
            "python -m bijux_pollenomics.provenance.gates.temporary "
            '--directory "/owned/temporary/release-evidence/pytest"',
            False,
        ),
        ("python -m bijux_pollenomics.provenance request", False),
        ("python -m bijux_pollenomics.provenance write", False),
        ("python -m bijux_pollenomics.provenance.gate_runner --gate-id science", True),
        ("python -m bijux_pollenomics.provenance.gates --gate-id science", True),
        ("python -m pytest -q", True),
        ('"/owned/environment/bin/pytest" -q', True),
        ('PYTHONPATH="/owned/source tree" "/owned/environment/bin/pytest" -q', True),
        ("env -i LANG=C pytest -q", True),
        ("echo ready && pytest -q", True),
        ("echo ready; py.test -q", True),
        ("python -m bijux_pollenomics.provenance write\npytest -q", True),
        ("python \\\n -m bijux_pollenomics.provenance.gate_runner", True),
    ],
)
def test_release_evidence_command_boundary(command: str, reruns_gates: bool) -> None:
    assert _release_evidence_reruns_gates(command) is reruns_gates


def test_recorded_gate_resolves_distinct_test_paths_and_rejects_escapes() -> None:
    from bijux_pollenomics.provenance.gates.specification import _gate_test_path
    from bijux_pollenomics.provenance.release_evidence import ReleaseEvidenceError

    assert _gate_test_path("../regression/test_first.py").endswith(
        "/tests/regression/test_first.py"
    )
    assert _gate_test_path("../regression/test_second.py").endswith(
        "/tests/regression/test_second.py"
    )
    assert _gate_test_path("core/test_time.py").endswith(
        "/tests/unit/core/test_time.py"
    )
    for name in (
        "",
        "/tmp/test.py",
        "../other/test.py",
        "../regression/../unit/x",
        "core//x",
        "core/./x",
        "core\\x",
    ):
        with pytest.raises(ReleaseEvidenceError, match="invalid recorded test path"):
            _gate_test_path(name)


def test_recorded_gate_checks_workspace_membership_before_source_paths(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics.provenance.gates.specification import _source_pythonpath
    from bijux_pollenomics.provenance.release_evidence import ReleaseEvidenceError

    names = (
        "bijux-pollenomics",
        "bijux-pollenomics-dev",
        "bijux-pollenomics-lra",
        "pollenomics",
    )
    root_project = tmp_path / "pyproject.toml"
    root_project.write_text('[tool.uv.workspace]\nmembers = ["packages/*"]\n')
    for name in names:
        package = tmp_path / "packages" / name
        (package / "src").mkdir(parents=True)
        (package / "pyproject.toml").write_text(f'[project]\nname = "{name}"\n')
    assert _source_pythonpath(tmp_path).split(os.pathsep) == [
        str(tmp_path / "packages" / name / "src") for name in names
    ]
    (tmp_path / "packages" / names[0] / "pyproject.toml").unlink()
    with pytest.raises(ReleaseEvidenceError, match="workspace source membership"):
        _source_pythonpath(tmp_path)
    (tmp_path / "packages" / names[0] / "pyproject.toml").write_text(
        f'[project]\nname = "{names[0]}"\n'
    )
    root_project.write_text(
        '[tool.uv.workspace]\nmembers = ["packages/pollenomics", "packages/*"]\n'
    )
    with pytest.raises(ReleaseEvidenceError, match="member patterns differ"):
        _source_pythonpath(tmp_path)
    root_project.write_text(
        '[tool.uv.workspace]\nmembers = ["packages/*"]\n'
        'exclude = ["packages/bijux-pollenomics-lra"]\n'
    )
    with pytest.raises(ReleaseEvidenceError, match="exclusions are not approved"):
        _source_pythonpath(tmp_path)


def test_recorded_gate_specification_keeps_each_regression_path(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics.provenance.gates import specification

    monkeypatch.setitem(
        specification._GATE_TESTS,
        "science",
        (
            "../regression/test_first.py",
            "../regression/test_second.py",
            "core/test_time.py",
        ),
    )
    result = build_product_gate_specification(REPOSITORY_ROOT, "science")
    for path in (
        "packages/bijux-pollenomics/tests/regression/test_first.py",
        "packages/bijux-pollenomics/tests/regression/test_second.py",
        "packages/bijux-pollenomics/tests/unit/core/test_time.py",
    ):
        assert path in result.argv
        assert path in result.input_paths
