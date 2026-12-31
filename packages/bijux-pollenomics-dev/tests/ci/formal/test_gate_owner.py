"""The formal gate must execute, not merely enumerate, each named audit."""

import ast
from dataclasses import replace
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import cast
from xml.etree import ElementTree

import pytest
import yaml

from bijux_pollenomics_dev.ci.formal import gate

ROOT = Path(__file__).resolve().parents[5]


def test_checker_launch_observer_distinguishes_mock_from_real_process() -> None:
    script = """
import subprocess, sys
from unittest.mock import patch
from bijux_pollenomics_dev.ci.formal.checker_observation import CheckerLaunchObserver
observer = CheckerLaunchObserver({"example.py::test_real": sys.executable})
sys.addaudithook(observer.audit)
observer.start("example.py::test_real")
with patch("subprocess.run"):
    subprocess.run([sys.executable, "-c", "pass"])
try:
    observer.finish("example.py::test_real")
except ValueError:
    pass
else:
    raise AssertionError("mock was accepted as an actual launch")
observer.start("example.py::test_real")
subprocess.run([sys.executable, "-c", "pass"], check=True)
observer.finish("example.py::test_real")
"""
    subprocess.run([sys.executable, "-c", script], check=True)


def test_checker_launch_observer_requires_both_direct_launches() -> None:
    script = """
import subprocess, sys
from bijux_pollenomics_dev.ci.formal.checker_observation import CheckerLaunchObserver
node = 'example.py::test_both'
observer = CheckerLaunchObserver({node: (sys.executable, '/usr/bin/true')})
sys.addaudithook(observer.audit)
observer.start(node)
subprocess.run([sys.executable, '-c', 'pass'], check=True)
try:
    observer.finish(node)
except ValueError:
    pass
else:
    raise AssertionError('missing second checker was accepted')
observer.start(node)
subprocess.run(['/usr/bin/true'], check=True)
try:
    observer.finish(node)
except ValueError:
    pass
else:
    raise AssertionError('missing first checker was accepted')
observer.start(node)
subprocess.run([sys.executable, '-c', 'pass'], check=True)
subprocess.run(['/usr/bin/true'], check=True)
observer.finish(node)
"""
    subprocess.run([sys.executable, "-c", script], check=True)


def test_checker_launch_observer_records_pytest_call_outcomes(tmp_path: Path) -> None:
    (tmp_path / "test_launch.py").write_text(
        "import subprocess, sys\n"
        "from unittest.mock import patch\n"
        "def test_real():\n"
        "    subprocess.run([sys.executable, '-c', 'pass'], check=True)\n"
        "def test_mock():\n"
        "    with patch('subprocess.run'):\n"
        "        subprocess.run([sys.executable, '-c', 'pass'])\n"
        "def test_failure():\n"
        "    raise RuntimeError('original failure')\n"
    )
    script = """
import sys, pytest
from bijux_pollenomics_dev.ci.formal.checker_observation import CheckerLaunchObserver
root = sys.argv[1]
observer = CheckerLaunchObserver({
    f"test_launch.py::{name}": sys.executable
    for name in ("test_real", "test_mock", "test_failure")
})
sys.addaudithook(observer.audit)
code = pytest.main(["--rootdir", root, "-q", "-p", "no:cacheprovider",
                    f"--junitxml={root}/junit.xml", f"{root}/test_launch.py"],
                   plugins=[observer])
assert code == 1
"""
    subprocess.run([sys.executable, "-c", script, str(tmp_path)], check=True)
    cases = {
        item.attrib["name"]: item
        for item in ElementTree.parse(tmp_path / "junit.xml").iter("testcase")
    }
    assert cases["test_real"].find("failure") is None
    mock_failure = cases["test_mock"].find("failure")
    assert mock_failure is not None
    assert "Required checker was not launched" in (mock_failure.text or "")
    original_failure = cases["test_failure"].find("failure")
    assert original_failure is not None
    assert "original failure" in (original_failure.text or "")


def test_checker_launch_observer_refuses_unvisited_test(tmp_path: Path) -> None:
    (tmp_path / "test_unrelated.py").write_text("def test_unrelated():\n    pass\n")
    script = """
import sys, pytest
from bijux_pollenomics_dev.ci.formal.checker_observation import CheckerLaunchObserver
root = sys.argv[1]
observer = CheckerLaunchObserver({"missing.py::test_required": sys.executable})
sys.addaudithook(observer.audit)
code = pytest.main(["--rootdir", root, "-q", "-p", "no:cacheprovider",
                    f"{root}/test_unrelated.py"], plugins=[observer])
assert code == 1
"""
    subprocess.run([sys.executable, "-c", script, str(tmp_path)], check=True)


def test_checker_ownership_covers_lake_and_selected_consumers(tmp_path: Path) -> None:
    gate.validate_checker_ownership(ROOT, gate.CHECKERS, gate.CONSUMER_ARGS)
    with pytest.raises(ValueError, match="checker"):
        gate.validate_checker_ownership(ROOT, gate.CHECKERS[:-1], gate.CONSUMER_ARGS)
    with pytest.raises(ValueError, match="checker"):
        gate.validate_checker_ownership(
            ROOT, (*gate.CHECKERS, gate.CHECKERS[0]), gate.CONSUMER_ARGS
        )
    with pytest.raises(ValueError, match="checker"):
        gate.validate_checker_ownership(
            ROOT,
            (
                replace(gate.CHECKERS[0], binary=gate.CHECKERS[1].binary),
                replace(gate.CHECKERS[1], binary=gate.CHECKERS[0].binary),
                *gate.CHECKERS[2:],
            ),
            gate.CONSUMER_ARGS,
        )
    with pytest.raises(ValueError, match="consumer"):
        gate.validate_checker_ownership(
            ROOT,
            (
                replace(gate.CHECKERS[0], tests=(("missing.module", "missing"),)),
                *gate.CHECKERS[1:],
            ),
            gate.CONSUMER_ARGS,
        )
    with pytest.raises(ValueError, match="consumer"):
        gate.validate_checker_ownership(ROOT, gate.CHECKERS, ())
    three_taxon = next(
        item
        for item in gate.CHECKERS
        if item.binary == "three-taxon-normalization-checker"
    )
    mock_test = (three_taxon.tests[0][0], "test_checker_receives_exact_shares")
    wrong = tuple(
        replace(item, tests=(mock_test, *item.tests[1:]))
        if item == three_taxon
        else item
        for item in gate.CHECKERS
    )
    with pytest.raises(ValueError, match="consumer"):
        gate.validate_checker_ownership(ROOT, wrong, gate.CONSUMER_ARGS)
    with pytest.raises(ValueError, match="consumer"):
        gate.validate_checker_ownership(
            ROOT,
            (
                replace(gate.CHECKERS[0], env="BIJUX_LRA_UNKNOWN_CHECKER"),
                *gate.CHECKERS[1:],
            ),
            gate.CONSUMER_ARGS,
        )
    formal = tmp_path / "formal"
    formal.mkdir()
    lake = (ROOT / "formal/lakefile.toml").read_text()
    (formal / "lakefile.toml").write_text(
        lake
        + '\n[[lean_exe]]\nname = "orphan-checker"\nroot = "Pollenomics.Commands.Orphan"\n'
    )
    with pytest.raises(ValueError, match="checker"):
        gate.validate_checker_ownership(tmp_path, gate.CHECKERS, gate.CONSUMER_ARGS)


def test_strict_lint_elaborates_all_sources_and_rejects_warning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    monkeypatch.setattr(gate, "validate_proof_imports", lambda *args: None)
    commands: list[list[str]] = []

    def fake_run(
        command: list[str], **kwargs: object
    ) -> subprocess.CompletedProcess[str]:
        commands.append(command)
        fixture = Path(command[-1]).name == "unused-variable.lean"
        return subprocess.CompletedProcess(
            command, 1 if fixture else 0, "unused variable" if fixture else "", ""
        )

    monkeypatch.setattr(subprocess, "run", fake_run)
    gate.run_lint(ROOT / "formal", tmp_path)
    governed = {p.relative_to(tmp_path).as_posix() for p in tmp_path.rglob("*.lean")}
    executed = {
        command[-1]
        for command in commands
        if not command[-1].endswith("unused-variable.lean")
    }
    assert governed == executed
    assert all("-DwarningAsError=true" in command for command in commands)
    assert all("-Dlinter.unusedVariables=true" in command for command in commands)
    commands.clear()
    gate.run_lint(ROOT / "formal", tmp_path, False)
    executed = {
        command[-1]
        for command in commands
        if not command[-1].endswith("unused-variable.lean")
    }
    assert executed == governed - {item.path for item in gate.AUDITS}


@pytest.mark.skipif(shutil.which("lake") is None, reason="Lean toolchain unavailable")
def test_proof_import_boundary_uses_lean_dependency_parser(tmp_path: Path) -> None:
    shutil.copy(ROOT / "formal/lakefile.toml", tmp_path)
    shutil.copy(ROOT / "formal/lean-toolchain", tmp_path)
    shutil.copy(ROOT / "formal/lake-manifest.json", tmp_path)
    modules = tmp_path / ".lake/build/lib/lean/Pollenomics"
    (modules / "Data").mkdir(parents=True)
    (modules / "Commands/Data").mkdir(parents=True)
    (modules / "Data/Count.olean").touch()
    (modules / "Commands/Data/Pairing.olean").touch()
    (modules / "Commands.olean").touch()
    source = tmp_path / "Pollenomics/Proof.lean"
    source.parent.mkdir()
    source.write_text("def zero : Nat := 0\n")
    proof = tmp_path / "Pollenomics/Data/Count.lean"
    proof.parent.mkdir(parents=True)
    proof.write_text("def count : Nat := 0\n")
    command_source = tmp_path / "Pollenomics/Commands/Data/Pairing.lean"
    command_source.parent.mkdir(parents=True)
    command_source.write_text("def pairing : Nat := 0\n")
    command_root = tmp_path / "Pollenomics/Commands.lean"
    command_root.write_text("def commands : Nat := 0\n")
    gate.validate_proof_imports(tmp_path, (source, proof))
    source.write_text("import Pollenomics.Data.Count\n")
    gate.validate_proof_imports(tmp_path, (source, proof))
    source.write_text(
        "/- Command dependencies are not allowed in proofs. -/\n"
        "import Pollenomics.Data.Count -- ordinary proof import\n"
        "\nimport Pollenomics.Commands.Data.Pairing\n"
    )
    with pytest.raises(ValueError, match="imports a command module"):
        gate.validate_proof_imports(tmp_path, (source, proof))
    source.write_text("import Pollenomics.Commands\n")
    with pytest.raises(ValueError, match="Pollenomics/Commands.lean"):
        gate.validate_proof_imports(tmp_path, (source, proof, command_root))
    commands = tmp_path / "Pollenomics/Commands/Example.lean"
    commands.parent.mkdir(exist_ok=True)
    commands.write_text(source.read_text())
    tests = tmp_path / "Tests/Example.lean"
    tests.parent.mkdir()
    tests.write_text(source.read_text())
    gate.validate_proof_imports(tmp_path, (commands, tests))
    source.write_text("import Missing.Unknown\n")
    with pytest.raises(subprocess.CalledProcessError):
        gate.validate_proof_imports(tmp_path, (source, proof))


def test_proof_import_boundary_rejects_invalid_dependency_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = tmp_path / "Pollenomics.lean"
    source.touch()
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(args, 0, "invalid\n", ""),
    )
    with pytest.raises(ValueError, match="Invalid Lean dependency output"):
        gate.validate_proof_imports(tmp_path, (source,))


@pytest.mark.skipif(shutil.which("lake") is None, reason="Lean toolchain unavailable")
def test_module_reachability_uses_default_roots_and_current_imports(
    tmp_path: Path,
) -> None:
    (tmp_path / "lean-toolchain").write_text("leanprover/lean4:v4.28.0\n")
    config = (
        'name = "Pollenomics"\n'
        'defaultTargets = ["Pollenomics", "checker"]\n'
        '[[lean_lib]]\nname = "Pollenomics"\n'
        '[[lean_exe]]\nname = "checker"\nroot = "Pollenomics.Commands.Checker"\n'
    )
    (tmp_path / "lakefile.toml").write_text(config)
    sources = {
        "Pollenomics.lean": "import Pollenomics.Shared\n",
        "Pollenomics/Shared.lean": "import Pollenomics.Deep\n",
        "Pollenomics/Deep.lean": "def deep : Nat := 1\n",
        "Pollenomics/Commands/Checker.lean": "import Pollenomics.CheckerOnly\n",
        "Pollenomics/CheckerOnly.lean": "def checkerOnly : Nat := 1\n",
        "Pollenomics/Orphan.lean": "def orphan : Nat := 1\n",
    }
    for name, content in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        compiled = tmp_path / ".lake/build/lib/lean" / Path(name).with_suffix(".olean")
        compiled.parent.mkdir(parents=True, exist_ok=True)
        compiled.touch()
    # A stale object for the orphan must not make it reachable.
    with pytest.raises(ValueError, match="outside default build roots.*Orphan"):
        gate.validate_module_reachability(tmp_path)
    (tmp_path / "Pollenomics/Orphan.lean").unlink()
    gate.validate_module_reachability(tmp_path)
    (tmp_path / "lakefile.toml").write_text(
        config.replace('"Pollenomics", "checker"', '"Pollenomics"')
    )
    with pytest.raises(ValueError, match="checker must be a default"):
        gate.validate_module_reachability(tmp_path)
    (tmp_path / "lakefile.toml").write_text(config)
    (tmp_path / ".lake/build/lib/lean/Pollenomics/Deep.olean").unlink()
    with pytest.raises(ValueError, match="dependency object is missing"):
        gate.validate_module_reachability(tmp_path)


def test_strict_lint_rejects_trailing_whitespace(tmp_path: Path) -> None:
    source = tmp_path / "Pollenomics.lean"
    source.write_text("def value := 0  \n")
    with pytest.raises(ValueError, match="whitespace"):
        gate.validate_lean_style((source,))
    source.write_text("\tdef value := 0\n")
    with pytest.raises(ValueError, match="whitespace"):
        gate.validate_lean_style((source,))
    source.write_text('def value := "a\tb"\n')
    gate.validate_lean_style((source,))


def test_strict_lint_refuses_a_broken_warning_control(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda command, **kwargs: subprocess.CompletedProcess(
            command, 1, "", "tool error"
        ),
    )
    with pytest.raises(ValueError, match="warning-as-error control"):
        gate.run_lint(ROOT / "formal", tmp_path)


def test_failed_lint_invalidates_prior_audit_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_text('{"status":"passed"}')

    def fail(*args: object) -> None:
        raise ValueError("strict lint failed")

    monkeypatch.setattr(gate, "run_lint", fail)
    with pytest.raises(ValueError, match="strict lint"):
        gate.run_audit_stage(tmp_path)
    assert '"running"' in receipt.read_text()


def test_audit_registry_covers_every_authored_audit() -> None:
    gate.validate_audits(ROOT / "formal", gate.AUDITS)
    reduced = tuple(
        item for item in gate.AUDITS if item.theorem != "Pollenomics.ppeBoxCheck_sound"
    )
    with pytest.raises(ValueError, match="audit"):
        gate.validate_audits(ROOT / "formal", reduced)


def test_audit_stage_rejects_a_failed_axiom_validator(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        command = args[0]
        assert isinstance(command, list)
        assert "-DwarningAsError=true" in command
        assert "-Dlinter.unusedVariables=true" in command
        audit = str(command[-1])
        theorem = next(item.theorem for item in gate.AUDITS if item.path == audit)
        output = (
            f"'{theorem}' depends on axioms: [sorryAx]"
            if theorem == "Pollenomics.ppeBoxCheck_sound"
            else f"'{theorem}' does not depend on any axioms"
        )
        return subprocess.CompletedProcess(command, 0, output, "")

    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    monkeypatch.setattr(subprocess, "run", fake_run)
    with pytest.raises(ValueError, match="axiom"):
        gate.run_audits(ROOT / "formal", tmp_path)


def test_gate_rejects_missing_lake(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises((FileNotFoundError, subprocess.CalledProcessError)):
        gate.run_build(tmp_path)


def test_gate_refuses_stale_proof_source(tmp_path: Path) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    source = tmp_path / "Pollenomics/Data/Pairing.lean"
    source.write_text(source.read_text() + "\n-- changed\n")
    with pytest.raises(ValueError, match="source"):
        gate.validate_build_sources(ROOT / "formal", tmp_path)


def test_gate_refuses_a_missing_build_proof(tmp_path: Path) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    (tmp_path / "Pollenomics/Methods/LOVE/Covariance.lean").unlink()
    with pytest.raises(ValueError, match="source"):
        gate.validate_build_sources(ROOT / "formal", tmp_path)


def test_selected_consumers_bind_their_triggered_source_dependencies() -> None:
    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    imports = (
        (
            "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/country/test_site_geometry.py",
            "test_malformed_geometries_do_not_supply_source_points",
            "bijux_pollenomics.reporting.map_document.evidence_projection.neotoma_site_binding",
        ),
        (
            "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py",
            "test_native_point_reader_preserves_numeric_tokens_and_refuses_duplicate_keys",
            "bijux_pollenomics.reporting.lra_products.contracts",
        ),
        (
            "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py",
            "test_native_point_reader_preserves_numeric_tokens_and_refuses_duplicate_keys",
            "bijux_pollenomics.reporting.lra_products.workflow",
        ),
        (
            "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_chronology_assignment_confidence.py",
            "test_comparison_confidence_is_independent_of_locality_order",
            "bijux_pollenomics.reporting.models",
        ),
    )
    for source, name, module in imports:
        assert source in gate.CONSUMER_ARGS or f"{source}::{name}" in gate.CONSUMER_ARGS
        tree = ast.parse((ROOT / source).read_text(encoding="utf-8"))
        selected_nodes = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == name
        ]
        assert len(selected_nodes) == 1
        selected = selected_nodes[0]
        statements = [node for node in tree.body if isinstance(node, ast.ImportFrom)]
        statements.extend(
            node for node in ast.walk(selected) if isinstance(node, ast.ImportFrom)
        )
        assert any(node.module == module for node in statements)
        assert (
            "packages/bijux-pollenomics/src/" + module.replace(".", "/") + ".py"
            in paths
        )

    source = "packages/bijux-pollenomics-dev/tests/essd_reproduction/common_cover/test_count_bias.py"
    name = "test_retained_bus_input_and_independent_weight_recurrence"
    resource = (
        "reports/science/pollen-reconstruction/common-cover/conditional-adequacy.csv"
    )
    assert source in gate.CONSUMER_ARGS or f"{source}::{name}" in gate.CONSUMER_ARGS
    tree = ast.parse((ROOT / source).read_text(encoding="utf-8"))
    selected_nodes = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == name
    ]
    assert len(selected_nodes) == 1
    selected = selected_nodes[0]
    assert any(
        isinstance(node, ast.Constant) and node.value == resource
        for node in ast.walk(selected)
    )
    assert resource in paths


def test_taxon_contraction_is_a_required_directional_consumer() -> None:
    path = "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_taxon_contraction.py"
    node = (
        "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_taxon_contraction",
        "test_source_group_cancellation_with_compiled_checker",
    )
    assert f"{path}::{node[1]}" in gate.CONSUMER_ARGS
    assert node in gate.REQUIRED_CONSUMER_TESTS
    checker = next(
        item
        for item in gate.CHECKERS
        if item.binary == "directional-cancellation-checker"
    )
    assert node in checker.tests
    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    assert path in workflow["on"]["pull_request"]["paths"]


def test_shard_qualification_executes_formal_self_tests() -> None:
    workflow = yaml.load(
        (
            ROOT / ".github/workflows/formal-consumer-shard-qualification.yml"
        ).read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    steps = workflow["jobs"]["consumer-shard-qualification"]["steps"]
    commands = "\n".join(step.get("run", "") for step in steps)
    root = "packages/bijux-pollenomics-dev/tests/ci/formal/"
    for name in (
        "test_consumer_skips.py",
        "test_build_rechecks.py",
        "test_dependency_graph.py",
    ):
        assert root + name in commands
        assert root + name in paths or root + "test_consumer_*.py" in paths


def test_workflow_routes_gate_owner_and_keeps_job_name() -> None:
    assert (
        "packages/bijux-pollenomics-dev/tests/essd_reproduction/pft_covariance/test_laminar_construction.py"
        in gate.CONSUMER_ARGS
    )
    assert (
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_runtime_transfer.py"
        in gate.CONSUMER_ARGS
    )
    assert (
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_checkout_transport.py"
        in gate.CONSUMER_ARGS
    )
    for path in (
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_audit_shards.py",
        "packages/bijux-pollenomics-dev/tests/ci/formal/test_gate_sharding.py",
    ):
        assert path in gate.CONSUMER_ARGS
    workflow = (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text()
    for route in (
        "docs/development/laminar-covariance-feasibility.md",
        "reports/science/publication-correspondence/pft-crosswalk/joint-covariance/refusals.csv",
        "reports/source-lock.json",
        "formal/**",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/common_cover/count_bias.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/common_cover/conditional_adequacy.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/common_cover/cohort.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/common_cover/count_admission.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_static_basin/sources.py",
        "makes/root.mk",
        "configs/pytest.ini",
        "pyproject.toml",
        "packages/*/pyproject.toml",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/formal/**",
        ".github/actions/formal-proof-build/**",
        ".github/actions/formal-consumer-environment/**",
    ):
        assert f"'{route}'" in workflow
    config = yaml.load(workflow, Loader=yaml.BaseLoader)
    from bijux_pollenomics_dev.source_completion.nordic.swedish_persistence import (
        INPUTS as persistence_inputs,
    )
    from bijux_pollenomics_dev.source_completion.nordic.swedish_persistence import (
        ROOT as persistence_root,
    )

    paths = config["on"]["pull_request"]["paths"]
    for input_name in persistence_inputs:
        assert str(persistence_root / input_name) in paths
    assert config["concurrency"] == {
        "group": "lra-exact-inputs-${{ github.event_name }}-${{ github.event.pull_request.number || github.run_id }}",
        "cancel-in-progress": "${{ github.event_name == 'pull_request' }}",
    }
    jobs = config["jobs"]
    aggregate = jobs["exact-inputs"]
    assert aggregate["needs"] == [
        "proof-build",
        "audited-proof",
        "reference-collection",
        "consumer-shards",
    ]
    assert jobs["reference-collection"]["needs"] == ["proof-build", "audited-proof"]
    assert jobs["audited-proof"]["needs"] == ["proof-lint", "proof-axioms"]
    assert jobs["proof-lint"]["needs"] == "proof-build"
    assert jobs["proof-axioms"]["needs"] == "proof-build"
    assert jobs["consumer-shards"]["needs"] == [
        "proof-build",
        "audited-proof",
        "historical-joint-age-source",
    ]
    assert jobs["packed-consumer-shards"]["needs"] == [
        "proof-build",
        "audited-proof",
        "checkout-pack-source",
        "historical-joint-age-source",
    ]
    assert jobs["serial-reference"]["needs"] == ["historical-joint-age-source"]
    assert "always()" in aggregate["if"]
    assert jobs["consumer-shards"]["strategy"]["fail-fast"] == "false"
    shard_matrix = jobs["consumer-shards"]["strategy"]["matrix"]["shard"]
    assert "github.event_name == 'workflow_dispatch'" in shard_matrix
    assert "inputs.compare_twelve_shards" in shard_matrix
    assert "[0,1,2,3,4,5,6,7,8,9,10,11]" in shard_matrix
    assert "[0,1,2,3,4,5,6,7]" in shard_matrix
    assert config["env"]["CONSUMER_SHARD_COUNT"] == (
        "${{ (github.event_name == 'workflow_dispatch' && inputs.compare_twelve_shards) && '12' || '8' }}"
    )
    audit_commands = "\n".join(
        step.get("run", "") for step in jobs["proof-axioms"]["steps"]
    )
    build_commands = "\n".join(
        step.get("run", "") for step in jobs["proof-build"]["steps"]
    )
    worker_commands = "\n".join(
        step.get("run", "") for step in jobs["consumer-shards"]["steps"]
    )
    aggregate_commands = "\n".join(step.get("run", "") for step in aggregate["steps"])
    assert "formal.audit_bundle --build-root" in build_commands
    assert build_commands.count("--exclude=.lake/build/lib/lean/libleanshared.so") == 2
    assert "gate restore-transferred-runtime --build-root" in audit_commands
    assert "gate axioms-shard-transferred --shard" in audit_commands
    assert "--audit-manifest" in audit_commands
    assert "gate consumer-distributed --build-root" in worker_commands
    assert '--shard-count "$CONSUMER_SHARD_COUNT"' in worker_commands
    assert (
        "needs.audited-proof.result" in workflow
        and "needs.consumer-shards.result" in workflow
    )
    assert 'test "$BUILD_RESULT" = success' in aggregate_commands
    assert 'test "$AUDIT_RESULT" = success' in aggregate_commands
    assert 'test "$REFERENCE_RESULT" = success' in aggregate_commands
    assert (
        "--reference artifacts/formal-results/reference/plan.json" in aggregate_commands
    )
    assert 'test "$CONSUMER_RESULT" = success' in aggregate_commands
    assert "bijux_pollenomics_dev.ci.formal.consumer_aggregation" in aggregate_commands
    assert "for (( n=0; n<CONSUMER_SHARD_COUNT; n++ )); do" in aggregate_commands
    comparison_commands = "\n".join(
        step.get("run", "") for step in jobs["serial-comparison"]["steps"]
    )
    assert "for (( n=0; n<CONSUMER_SHARD_COUNT; n++ )); do" in comparison_commands
    proof_action = yaml.load(
        (ROOT / ".github/actions/formal-proof-build/action.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    proof_commands = "\n".join(
        step.get("run", "") for step in proof_action["runs"]["steps"]
    )
    assert "gate build --build-root" in proof_commands
    assert "lean-4.28.0-linux.tar.zst" in proof_commands
    assert (
        "ceb3a3f844f7aebf63245e2b51c28d5b0ed38942c19f93cf3febd520302160bd"
        in proof_commands
    )
    for name in ("proof-build", "proof-lint", "proof-axioms"):
        assert any(
            step.get("uses") == "./.github/actions/formal-proof-build"
            for step in jobs[name]["steps"]
        )
    for name in ("reference-collection", "consumer-shards"):
        assert any(
            step.get("uses") == "./.github/actions/formal-consumer-environment"
            for step in jobs[name]["steps"]
        )
    reference_steps = jobs["reference-collection"]["steps"]
    reference_checkout = next(
        step
        for step in reference_steps
        if step.get("uses", "").startswith("actions/checkout@")
    )
    assert "sparse-checkout" not in reference_checkout.get("with", {})
    reference_commands = "\n".join(step.get("run", "") for step in reference_steps)
    assert "gate consumer-reference --build-root" in reference_commands
    assert '--shard-count "$CONSUMER_SHARD_COUNT"' in reference_commands
    worker_checkout = next(
        step
        for step in jobs["consumer-shards"]["steps"]
        if step.get("uses", "").startswith("actions/checkout@")
    )
    for checkout in (reference_checkout, worker_checkout):
        assert checkout["env"]["GIT_HTTP_LOW_SPEED_LIMIT"] == "1024"
        assert checkout["env"]["GIT_HTTP_LOW_SPEED_TIME"] == "30"
    consumer_action = yaml.load(
        (ROOT / ".github/actions/formal-consumer-environment/action.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    prepare = next(
        step
        for step in consumer_action["runs"]["steps"]
        if step.get("uses") == "./.github/actions/formal-proof-build"
    )
    assert prepare["with"]["rebuild"] == "false"
    consumer_commands = "\n".join(
        step.get("run", "") for step in consumer_action["runs"]["steps"]
    )
    assert "zstd -d --long=31 --stdout" in consumer_commands
    assert "gate restore-transferred-runtime --build-root" in consumer_commands
    assert "zstd -3 --long=31" in build_commands
    assert "formal-proof-export/proof.tar.zst" in build_commands
    assert any(
        step.get("uses", "").startswith("actions/download-artifact@")
        and step.get("with", {}).get("name") == "formal-audit"
        and "run-id" not in step.get("with", {})
        for step in consumer_action["runs"]["steps"]
    )
    assert "cmp artifacts/formal-audit-download/build.json" in consumer_commands
    inputs = config["on"]["workflow_dispatch"]["inputs"]
    assert inputs["compare_checkout_workers"]["default"] == "false"
    assert inputs["compare_sparse_checkout"]["default"] == "false"
    sparse = worker_checkout["with"]["sparse-checkout"]
    assert "github.event_name == 'workflow_dispatch'" in sparse
    assert "inputs.compare_sparse_checkout" in sparse
    assert "env.SPARSE_CONSUMER_PATHS || ''" in sparse
    assert worker_checkout["with"]["sparse-checkout-cone-mode"] == "false"
    assert worker_checkout["with"]["filter"] == (
        "${{ github.event_name == 'workflow_dispatch' && "
        "inputs.compare_sparse_checkout && 'blob:limit=100m' || '' }}"
    )
    object_guard = next(
        step
        for step in jobs["consumer-shards"]["steps"]
        if step.get("name") == "Verify sparse checkout object completeness"
    )
    assert "github.event_name == 'workflow_dispatch'" in object_guard["if"]
    assert "inputs.compare_sparse_checkout" in object_guard["if"]
    assert "git rev-list --objects --missing=print HEAD" in object_guard["run"]
    assert "grep '^?'" in object_guard["run"]
    assert "test ! -e data/neotoma/ancillary-resources" in object_guard["run"]
    assert "test -f data/neotoma/source-resources/manifest.json" in object_guard["run"]
    assert jobs["consumer-shards"]["env"]["SPARSE_CONSUMER_PATHS"].splitlines() == [
        "/*",
        "!/data/neotoma/ancillary-resources/",
    ]
    checkout_experiment = jobs["consumer-shards"]["env"]["CHECKOUT_WORKERS"]
    assert "github.event_name == 'workflow_dispatch'" in checkout_experiment
    assert "inputs.compare_checkout_workers" in checkout_experiment
    assert "[1,3,5,7]" in checkout_experiment
    assert "&& '4' || '1'" in checkout_experiment
    assert worker_checkout["env"]["GIT_CONFIG_KEY_0"] == "checkout.workers"
    assert worker_checkout["env"]["GIT_CONFIG_VALUE_0"] == "${{ env.CHECKOUT_WORKERS }}"
    assert inputs["failure_control"]["default"] == "false"
    assert inputs["reference_failure_control"]["default"] == "false"
    assert inputs["serial_reference"]["default"] == "false"
    reference_control = next(
        step
        for step in reference_steps
        if step.get("name") == "Exercise reference failure handling"
    )
    assert "inputs.reference_failure_control" in reference_control["if"]
    assert reference_control["run"] == "exit 1"
    control = next(
        step
        for step in jobs["consumer-shards"]["steps"]
        if step.get("name") == "Exercise aggregate failure handling"
    )
    assert "github.event_name == 'workflow_dispatch'" in control["if"]
    assert (
        "inputs.failure_control" in control["if"]
        and "matrix.shard == 0" in control["if"]
    )
    assert control["run"] == "exit 1"
    assert jobs["serial-comparison"]["needs"] == ["serial-reference", "exact-inputs"]
    assert "inputs.serial_reference" in jobs["serial-reference"]["if"]


def _workflow_paths() -> list[str]:
    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    return cast(list[str], workflow["on"]["pull_request"]["paths"])


def test_sead_withdrawal_sources_trigger_exact_input_checks() -> None:
    paths = _workflow_paths()
    root = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/"
    for name in ("joint_withdrawal.py", "joint_withdrawal_population.py"):
        assert any(_matches_workflow_path(pattern, root + name) for pattern in paths)


def test_love_shell_additivity_inputs_trigger_exact_checks() -> None:
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Methods/LOVE/ForwardMass.lean",
        "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_forward_mass.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/forward.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/optimized.py",
        "data/method-certification/source-locked-linux-r/reference-bundle/oracle/C0024.csv",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)


def test_tibetanus_reassignment_inputs_trigger_exact_checks() -> None:
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Statistics/WindowReassignment.lean",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_source_chronology.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_source_chronology/sources.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_source_chronology/summary.py",
        "docs/report/pollen-reconstruction/tibetanus-point-age-sensitivity/report.json",
        "docs/report/pollen-reconstruction/tibetanus-point-age-sensitivity/inputs/retained-source-identities.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)


def test_love_signed_panel_inputs_trigger_exact_checks() -> None:
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Methods/LOVE/SignedPanel.lean",
        "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_equation.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/analytical.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/local.py",
        "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)


def test_love_grouped_conditioning_inputs_trigger_exact_checks() -> None:
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Methods/LOVE/GroupedConditioning.lean",
        "packages/bijux-pollenomics-lra/tests/regression/workflows/test_checked_love_conditioning.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/composition.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/local.py",
        "reports/science/analytical-love-ring-sensitivity/source-trace-cells.csv",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)


def test_landclim_support_reversal_inputs_trigger_exact_checks() -> None:
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Statistics/SupportSignReversal.lean",
        "packages/bijux-pollenomics-dev/tests/landscape_history/landclim/test_support_identity_witness.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/support_decomposition.py",
        "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
        "data/landclim/provenance/landclim-raw-predecessor.json",
        "data/landclim/raw/landclim_ii_reveals_results.zip",
        "data/boundaries/normalized/nordic_country_boundaries.geojson",
        "data/boundaries/raw/sweden.geojson",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)


@pytest.mark.parametrize(
    "case", ("missing", "missing-audit", "different-build", "matching-build")
)
def test_distributed_worker_requires_matching_audit_artifact(
    tmp_path: Path, case: str
) -> None:
    action = yaml.load(
        (ROOT / ".github/actions/formal-consumer-environment/action.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    step = next(
        item
        for item in action["runs"]["steps"]
        if item.get("name") == "Bind the completed audit to the restored proof"
    )
    script = step["run"]
    proof = tmp_path / "artifacts/lra-input-proof"
    proof.mkdir(parents=True)
    (proof / ".formal-gate-build.json").write_text("expected")
    if case != "missing":
        audit = tmp_path / "artifacts/formal-audit-download"
        audit.mkdir(parents=True)
        value = "expected" if case == "matching-build" else "different"
        if case == "missing-audit":
            value = "expected"
        (audit / "build.json").write_text(value)
        if case != "missing-audit":
            (audit / "audit.json").write_text("audit")
    result = subprocess.run(["bash", "-c", script], cwd=tmp_path, capture_output=True)
    if case == "matching-build":
        assert result.returncode == 0
        assert (proof / ".formal-gate-audits.json").read_text() == "audit"
    else:
        assert result.returncode != 0
        assert not (proof / ".formal-gate-audits.json").exists()


def test_neotoma_first_observed_inventory_is_required_and_routed(
    tmp_path: Path,
) -> None:
    module = "packages.bijux-pollenomics-dev.tests.lra_validation.test_neotoma_first_observed"
    selected = "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_first_observed.py"
    names = (
        "test_retained_betula_inventory_rejects_mutated_units_and_foreign_owner",
        "test_named_export_custody_preserves_refusals_without_event_promotion",
    )
    required = tuple((module, name) for name in names)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert all(f"{selected}::{name}" in gate.CONSUMER_ARGS for name in names)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_neotoma_chronology_order.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/neotoma_first_observed.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/propagation/neotoma_exports.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/event_estimation.py",
        "data/neotoma/relational/surfaces/variables/part-00001.json",
        "data/neotoma/source-selection-reference/selection-custody.json",
        "data/atlas/source-view-capture/capture.json",
        "data/atlas/source-view-capture/products/atlas/source-export/downloads/neotoma-site-12.pollen-series.json",
        "data/atlas/sample-chronology-source-view-capture/capture.json",
        "data/atlas/sample-chronology-source-view-capture/observations/source-export/1440-next/neotoma-site-3009.pollen-series.json",
        "docs/report/atlas/source-export/downloads/neotoma-site-3009.pollen-series.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def _matches_workflow_path(pattern: str, changed: str) -> bool:
    # Support the current literal, single-star and trailing-double-star routes.
    assert not any(token in pattern for token in ("!", "?", "[", "]", "**/"))
    expression = re.escape(pattern).replace(r"\*\*", ".*").replace(r"\*", "[^/]*")
    return re.fullmatch(expression, changed) is not None


def test_sample_coordinate_claims_are_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_coordinate_claims"
    selected = "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/recovery/test_coordinate_claims.py"
    names = (
        "test_public_consumer_withholds_conflicting_coordinate_claims",
        "test_source_complete_pair_is_required_and_compatible",
        "test_withheld_claims_cannot_be_promoted_by_regrouping",
        "test_literal_withholding_marker_is_preserved_and_refuses",
        "test_coordinate_conflict_preserves_identity_and_evidence_obligations",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/coordinate_claims.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/identity.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/primitives.py",
    ):
        assert any(
            _matches_workflow_path(pattern, changed) for pattern in _workflow_paths()
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_archive_owner_admission_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.recovery.test_archive_ownership"
    selected = "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/recovery/test_archive_ownership.py"
    names = (
        "test_public_master_requires_rectangular_project_owned_rows",
        "test_filename_owner_sets_refuse_conflicts_in_both_orders",
        "test_public_horse_builder_refuses_conflicting_archive_owners",
        "test_ncbi_fallback_remains_experiment_only_and_unverified",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/registry/archive_samples.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/archive.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/tables/horse_nature.py",
    ):
        assert any(
            _matches_workflow_path(pattern, changed) for pattern in _workflow_paths()
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_sead_retry_budget_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_retry_budget_transport"
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/sead/acquisition/full/test_retry_budget_transport.py"
    names = (
        "test_source_retry_budget_counts_actual_requests_and_backpressure",
        "test_source_retry_after_and_success_are_not_hidden",
        "test_full_acquisition_receipt_counts_actual_attempts",
        "test_certificate_fallback_requires_opt_in_and_uses_outer_budget",
        "test_public_collection_retries_only_the_declared_actual_requests",
        "test_full_acquisition_explicit_tls_exception_is_budgeted",
        "test_exact_range_eof_does_not_retry_http_refusal",
        "test_retry_after_cap_for_rate_limit_and_service_refusal",
        "test_one_shot_transport_rejects_invalid_attempt_budgets",
        "test_injected_callback_without_insecure_keyword_fails_closed",
        "test_context_transport_certificate_refusal_preserves_actual_receipt",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/http.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/client.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/transport.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/full/retrieval.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/context/workflow.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/context/transport.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/reporting.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/country_coverage.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/period_coverage.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/scenarios.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/surface.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/temporal.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/uncertainty.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/contract.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/ownership.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/validation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/countries.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/layers.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/posture.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/refusals.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/species.py",
    ):
        assert any(
            _matches_workflow_path(pattern, changed) for pattern in _workflow_paths()
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_neotoma_download_window_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.acquisition.client.test_download_scheduling"
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/acquisition/client/test_download_scheduling.py"
    names = (
        "test_successful_batch_preserves_sorted_exact_coverage",
        "test_serial_failure_does_not_submit_later_work",
        "test_inflight_requests_finish_without_starting_later_work",
        "test_inflight_failures_report_smallest_admitted_dataset",
        "test_coverage_refusal_stops_serial_batch",
        "test_finished_failure_stops_refill_before_other_completion_is_consumed",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/client.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/collection.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/reporting.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/country_coverage.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/period_coverage.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/scenarios.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/surface.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/temporal.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/scientific_review/uncertainty.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/contract.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/ownership.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/neotoma/validation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/countries.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/layers.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/posture.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/refusals.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/surfaces/species.py",
    ):
        assert any(
            _matches_workflow_path(pattern, changed) for pattern in _workflow_paths()
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_published_proxy_export_is_a_required_source_consumer() -> None:
    path = "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/land_use/test_retained_proxy_directions.py"
    name = "test_published_proxy_export_replays_pinned_source"
    owner = (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.land_use.test_retained_proxy_directions",
        name,
    )
    assert f"{path}::{name}" in gate.CONSUMER_ARGS
    assert owner in gate.REQUIRED_CONSUMER_TESTS
    assert all(owner not in checker.tests for checker in gate.CHECKERS)
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    functions = {
        node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)
    }
    assert any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_assert_published_proxy_export"
        for node in ast.walk(functions[name])
    )
    assert any(
        isinstance(node, ast.ImportFrom)
        and node.module
        == "bijux_pollenomics_dev.source_completion.swedish_vegetation_proxy_export"
        for node in ast.walk(functions["_assert_published_proxy_export"])
    )
    assert not any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "_assert_published_proxy_export"
        for node in ast.walk(
            functions["test_checked_retained_proxy_join_and_quality_counts"]
        )
    )


def test_workflow_routes_swedish_vegetation_certificate_sources() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/vegetation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/synthesis.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/outputs.py",
        "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/land_use/test_retained_proxy_directions.py",
        "packages/bijux-pollenomics/tests/support/repository.py",
        "docs/public/nordic-atlas/southern-sweden-land-use/index.md",
        "docs/public/nordic-atlas/southern-sweden-land-use/vegetation-proxy-values.csv",
        "docs/public/nordic-atlas/southern-sweden-land-use/vegetation-proxy-values.metadata.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_vegetation_proxy_export.py",
        "docs/report/countries/sweden/sweden_land_use_synthesis_v66.json",
        "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)


def test_workflow_routes_filesystem_dependencies_of_real_lra_consumers() -> None:
    paths = _workflow_paths()
    assert _matches_workflow_path("one/*/three.py", "one/two/three.py")
    assert not _matches_workflow_path("one/*/three.py", "one/two/deep/three.py")
    assert _matches_workflow_path("one/**", "one/two/deep/three.py")
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/regular_inputs.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/anchors.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/owned_tree.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_workflow_routes_each_selected_consumer_and_dependency() -> None:
    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    assert set(workflow["on"]["pull_request"]) == {"paths"}
    paths = _workflow_paths()
    assert (
        "packages/bijux-pollenomics-lra/tests/unit/provenance/test_extended_scalar_identity.py"
        in gate.CONSUMER_ARGS
    )
    assert (
        "packages.bijux-pollenomics-lra.tests.unit.provenance.test_extended_scalar_identity",
        "test_hosted_linux_wide_longdouble_identity",
    ) in gate.REQUIRED_CONSUMER_TESTS
    selected = {
        arg.split("::", 1)[0]
        for arg in gate.CONSUMER_ARGS
        if arg.startswith("packages/") and arg.split("::", 1)[0].endswith(".py")
    }
    # These are curated imports and pinned inputs used by selected consumers;
    # the list does not claim to model every transitive dependency.
    dependencies = {
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json",
        "docs/report/countries/sweden/observed-pollen-trajectory/pair-counting.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/literal_pair_trajectory/arithmetic.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/literal_pair_trajectory/lake_gap.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/literal_pair_trajectory/source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_age_support/abborrtjarnen_bacon/sampling_clock.py",
        "reports/science/chronology/abborrtjarnen-bacon/README.md",
        "reports/science/chronology/abborrtjarnen-bacon/protocol.json",
        "reports/science/chronology/abborrtjarnen-bacon/physical-rate-protocol.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/cereal_window_witness.py",
        "reports/science/pollen-reconstruction/native-cereal-window-witness/roster.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/depth_chronology.py",
        "docs/report/propagation/source-first-observed/report.json",
        "data/neotoma/relational/manifest.json",
        "data/neotoma/relational/surfaces/samples/part-00001.json",
        "data/neotoma/relational/surfaces/age_claims/part-00001.json",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/evaluation/observation_sources/reading.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/evaluation/observation_sources/product_validation.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/prediction_product/test_product.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/test_release.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/joint_propagation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/propagation_challenge.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_joint_propagation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/network/pairs.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/event_estimation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/chronology/relations.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/temporal_semantics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/normalization/chronology_policy.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/catalog/site_inventory/temporal.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/bp_time.py",
        "data/sead/normalized/chronology_claims.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/report_rebuild/artifact_paths.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/nordic_coupled/regional_source_support.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/nordic_coupled/native_panel_source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/nordic_coupled/native_panel_rows.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/nordic_coupled/native_panels.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/physical_forward/inputs.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/krageholm_denominator_sensitivity.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/hyde_scenario_support.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/hyde_trajectory_sensitivity.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/hyde_country_cropland.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/hyde_country_grid_conservation.py",
        "docs/report/regions/nordic/hyde-country-cropland/grid-conservation/report.json",
        "docs/report/regions/nordic/hyde-country-cropland/grid-conservation/grid-conservation.csv",
        "docs/report/regions/nordic/hyde-country-cropland/country-years.csv",
        "reports/science/pollen-reconstruction/krageholm-regional-source-support/README.md",
        "reports/science/pollen-reconstruction/krageholm-regional-source-support/protocol.json",
        "reports/science/pollen-reconstruction/krageholm-regional-coupled/protocol.json",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/pft_covariance/rounding_sensitivity.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/capture/resources/frozen.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/conftest.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/native_captures.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/reading/conftest.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/resource_catalogue/reading/catalogue_publication.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/pft_crosswalk.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/pft_uncertainty_bounds.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/aggregation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/classification.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/directional_change.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/directional_witness.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/inputs.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/source_correspondence.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/shared_ppe_direction.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json",
        "docs/report/pollen-reconstruction/author-lra-constrained/ring-support/report.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-panel-support/replay.py",
        "reports/science/pollen-reconstruction/abborrtjarnen-panel-support/heldout-predictions.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/request.json",
        "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
        "data/landclim/provenance/landclim-raw-predecessor.json",
        "data/landclim/raw/landclim_sources.json",
        "data/landclim/raw/landclim_ii_reveals_results.zip",
        "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx",
        "data/boundaries/normalized/nordic_country_boundaries.geojson",
        "data/boundaries/raw/source_manifest.json",
        "data/boundaries/raw/sweden.geojson",
        "packages/bijux-pollenomics/src/bijux_pollenomics/config.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/text.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/published_inventory/reading.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/contracts.py",
    }
    assert selected
    for changed in sorted(selected | dependencies):
        assert (ROOT / changed).is_file(), changed
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            f"A single-file change would not route the exact-input workflow: {changed}"
        )
    unrelated = "README.md"
    assert (ROOT / unrelated).is_file()
    assert not any(_matches_workflow_path(pattern, unrelated) for pattern in paths)


def test_workflow_routes_depth_chronology_sources() -> None:
    paths = _workflow_paths()
    sources = (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/depth_chronology.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_chronology.py",
        "docs/report/propagation/source-first-observed/report.json",
        "data/neotoma/relational/manifest.json",
        "data/neotoma/relational/surfaces/samples/part-00001.json",
        "data/neotoma/relational/surfaces/age_claims/part-00001.json",
    )
    for source in sources:
        assert (ROOT / source).is_file()
        assert any(_matches_workflow_path(pattern, source) for pattern in paths)


def test_necessity_checker_has_a_required_source_bound_consumer() -> None:
    module = "packages.bijux-pollenomics-dev.tests.lra_validation.chronology.test_band_necessity"
    name = "test_compiled_necessity_checker_binds_retained_sites_and_refuses_mutations"
    matches = [
        item for item in gate.CHECKERS if item.binary == "depth-necessity-checker"
    ]
    assert len(matches) == 1
    assert matches[0].tests == ((module, name),)
    assert (module, name) in gate.REQUIRED_CONSUMER_TESTS
    assert any(
        audit.path == "Tests/Time/DepthNecessityAudit.lean"
        and audit.theorem == "Pollenomics.bandNecessityCheck_sound"
        for audit in gate.AUDITS
    )
    for source in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/chronology/band_necessity.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_band_necessity.py",
        "docs/report/propagation/source-first-observed/report.json",
    ):
        assert (ROOT / source).is_file()
        assert any(
            _matches_workflow_path(pattern, source) for pattern in _workflow_paths()
        )


def test_workflow_routes_selected_consumer_ancestor_fixtures() -> None:
    paths = _workflow_paths()
    selected = [
        arg.split("::", 1)[0]
        for arg in gate.CONSUMER_ARGS
        if arg.startswith("packages/")
    ]
    selected.append(Path(__file__).relative_to(ROOT).as_posix())
    assert selected
    fixtures: set[str] = set()
    for name in selected:
        test = ROOT / name
        assert test.is_file(), name
        for parent in (test.parent, *test.parent.parents):
            if not parent.is_relative_to(ROOT):
                break
            fixture = parent / "conftest.py"
            if fixture.is_file():
                fixtures.add(fixture.relative_to(ROOT).as_posix())
    assert fixtures
    for fixture_name in sorted(fixtures):
        assert any(
            _matches_workflow_path(pattern, fixture_name) for pattern in paths
        ), fixture_name


def test_every_lake_checker_has_a_consumer_binding() -> None:
    import tomllib

    lake = tomllib.loads((ROOT / "formal/lakefile.toml").read_text())
    assert {item["name"] for item in lake["lean_exe"]} == set(gate.CHECKER_ENV.values())


def test_consumer_stage_refuses_missing_checker(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *args: None)
    with pytest.raises(ValueError, match="Missing executable checker"):
        gate.run_consumers(tmp_path)


def test_changed_compiled_checker_invalidates_build_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    binary = tmp_path / ".lake/build/bin/pairing-checker"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"checked checker")
    monkeypatch.setattr(gate, "toolchain_identity", lambda _build: {"lean": "test"})
    gate.record_build_receipt(ROOT / "formal", tmp_path)
    gate.validate_build_receipt(ROOT / "formal", tmp_path)
    binary.write_bytes(b"substituted checker")
    with pytest.raises(ValueError, match="build receipt"):
        gate.validate_build_receipt(ROOT / "formal", tmp_path)


def test_consumer_stage_uses_its_own_python_and_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *args: None)
    monkeypatch.setenv("UV_PROJECT_ENVIRONMENT", "/foreign/python")
    monkeypatch.setenv("UV_CACHE_DIR", "/foreign/cache")
    monkeypatch.setenv("PYTEST_ADDOPTS", "-k only_one_test")
    monkeypatch.setenv("PYTEST_PLUGINS", "foreign_plugin")
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    for name in gate.CHECKER_ENV.values():
        checker = tmp_path / ".lake/build/bin" / name
        checker.parent.mkdir(parents=True, exist_ok=True)
        checker.write_text("checker")
        checker.chmod(0o755)
    seen: list[dict[str, str]] = []
    commands: list[list[str]] = []

    def fake_run(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        env = kwargs["env"]
        assert isinstance(env, dict)
        seen.append(env)
        command = args[0]
        assert isinstance(command, list)
        commands.append(command)
        for item in command:
            if isinstance(item, str) and item.startswith("--junitxml="):
                report = Path(item.split("=", 1)[1])
                cases = "".join(
                    f'<testcase classname="{module}" name="{name}"/>'
                    for module, name in gate.REQUIRED_CONSUMER_TESTS
                )
                report.write_text(
                    f"<testsuites><testsuite>{cases}</testsuite></testsuites>"
                )
        return subprocess.CompletedProcess(["fake"], 0, "", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    gate.run_consumers(tmp_path)
    assert len(seen) == 3
    pytest_command = commands[-1]
    assert "--durations=20" in pytest_command
    assert all(item in pytest_command for item in gate.CONSUMER_ARGS)
    assert all(
        env["UV_PROJECT_ENVIRONMENT"] == str(tmp_path / "python") for env in seen
    )
    assert all(env["UV_CACHE_DIR"] == str(tmp_path / "uv-cache") for env in seen)
    assert all(env["BIJUX_LRA_REQUIRE_HOSTED_WIDE"] == "1" for env in seen)
    assert all(
        "PYTEST_ADDOPTS" not in env and "PYTEST_PLUGINS" not in env for env in seen
    )


def test_consumer_stage_requires_a_passed_audit_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    with pytest.raises(ValueError, match="audit receipt"):
        gate.validate_audit_receipt(ROOT / "formal", tmp_path)


@pytest.mark.parametrize("name", ["python", "uv-cache"])
def test_recovery_rejects_symlinked_python_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    monkeypatch.setattr(gate, "validate_audit_receipt", lambda *args: None)
    external = tmp_path / "external"
    external.mkdir()
    build = tmp_path / "build"
    build.mkdir()
    (build / name).symlink_to(external, target_is_directory=True)
    for name in gate.CHECKER_ENV.values():
        checker = build / ".lake/build/bin" / name
        checker.parent.mkdir(parents=True, exist_ok=True)
        checker.write_text("checker")
        checker.chmod(0o755)

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("consumer command ran with a linked environment")

    monkeypatch.setattr(subprocess, "run", unexpected)
    with pytest.raises(ValueError, match="environment"):
        gate.run_consumers(build)
    assert not list(external.iterdir())


def test_build_receipt_rejects_linked_lake_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    (outside / "build/bin").mkdir(parents=True)
    (outside / "build/bin/pairing-checker").write_text("checker")
    (tmp_path / ".lake").symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(gate, "toolchain_identity", lambda _build: {"lean": "test"})
    with pytest.raises(ValueError, match="link"):
        gate.record_build_receipt(ROOT / "formal", tmp_path)


def test_failed_rebuild_invalidates_previous_receipts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    (tmp_path / ".lake/build").mkdir(parents=True)
    monkeypatch.setattr(gate, "toolchain_identity", lambda _build: {"lean": "test"})
    gate.record_build_receipt(ROOT / "formal", tmp_path)

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(1, ["fake"])

    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        gate.run_build(tmp_path)
    with pytest.raises(ValueError, match="build receipt"):
        gate.validate_build_receipt(ROOT / "formal", tmp_path)


def test_full_gate_rejects_linked_artifacts_before_creating_scratch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import sys

    repository = tmp_path / "repository"
    repository.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    (repository / "artifacts").symlink_to(outside, target_is_directory=True)
    monkeypatch.setattr(gate, "ROOT", repository)
    monkeypatch.setattr(sys, "argv", ["gate", "check"])
    with pytest.raises(ValueError, match="artifact"):
        gate.main()
    assert not list(outside.iterdir())


def test_audit_stage_refuses_linked_receipt_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    outside = tmp_path.parent / f"{tmp_path.name}-receipt"
    outside.write_text("preserve")
    (tmp_path / ".formal-gate-audits.json").symlink_to(outside)
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    with pytest.raises(ValueError, match="receipt"):
        gate.run_audits(ROOT / "formal", tmp_path)
    assert outside.read_text() == "preserve"


def test_build_rejects_linked_lake_descendant_before_launch(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    outside = tmp_path.parent / f"{tmp_path.name}-lake"
    outside.mkdir()
    (tmp_path / ".lake").mkdir()
    (tmp_path / ".lake/build").symlink_to(outside, target_is_directory=True)

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("Lake was started with a linked build subtree")

    monkeypatch.setattr(subprocess, "run", unexpected)
    with pytest.raises(ValueError, match="link"):
        gate.run_build(tmp_path)
    assert not list(outside.iterdir())


def test_failed_validator_selftest_invalidates_previous_audit_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_text('{"status":"passed","build_receipt":"old"}')

    def fail(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise subprocess.CalledProcessError(1, ["fake"])

    monkeypatch.setattr(gate, "run_lint", lambda *args: None)
    monkeypatch.setattr(subprocess, "run", fail)
    with pytest.raises(subprocess.CalledProcessError):
        gate.run_audit_stage(tmp_path)
    assert '"running"' in receipt.read_text()


@pytest.mark.parametrize(
    "name", [".formal-gate-build.json", ".formal-gate-audits.json"]
)
def test_build_refuses_hardlinked_receipt_before_writing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, name: str
) -> None:
    import os

    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    outside = tmp_path.parent / f"{tmp_path.name}-outside"
    outside.write_text("preserve")
    os.link(outside, tmp_path / name)

    def unexpected(*args: object, **kwargs: object) -> None:
        pytest.fail("build started with a hard-linked receipt")

    monkeypatch.setattr(subprocess, "run", unexpected)
    with pytest.raises(ValueError, match="receipt"):
        gate.run_build(tmp_path)
    assert outside.read_text() == "preserve"


def test_build_source_validation_excludes_consumer_scratch_but_not_proofs(
    tmp_path: Path,
) -> None:
    shutil.copytree(
        ROOT / "formal",
        tmp_path,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    scratch = tmp_path / "consumer-tests-example/Pollenomics/Injected.lean"
    scratch.parent.mkdir(parents=True)
    scratch.write_text("test fixture")
    gate.validate_build_sources(ROOT / "formal", tmp_path)
    injected = tmp_path / "Pollenomics/Injected.lean"
    injected.write_text("unexpected proof")
    with pytest.raises(ValueError, match="source"):
        gate.validate_build_sources(ROOT / "formal", tmp_path)


def test_required_checker_results_reject_skipped_missing_or_wrong_owner(
    tmp_path: Path,
) -> None:
    report = tmp_path / "junit.xml"
    for case in (
        '<testcase classname="expected" name="one"><skipped/></testcase>',
        '<testcase classname="expected" name="other"/>',
        '<testcase classname="other" name="one"/>',
    ):
        report.write_text(f"<testsuites><testsuite>{case}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (("expected", "one"),))
    report.write_text(
        '<testsuites><testsuite><testcase classname="expected" name="one"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (("expected", "one"),))


def test_workflow_routes_spatial_refinement_boundary() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward/radial_refinement.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_radial_refinement.py",
    ):
        assert path in paths


def test_workflow_routes_deepest_pollen_boundary() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/deepest_pollen.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_pollen.py",
        "docs/report/propagation/source-first-observed/report.json",
        "data/neotoma/relational/manifest.json",
        "data/neotoma/relational/surfaces/samples/part-00001.json",
        "data/neotoma/relational/surfaces/observations/**",
    ):
        assert path in paths


def test_workflow_routes_joint_cover_source() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic_joint_cover.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/test_nordic_joint_cover.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/metric_families.py",
        "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)


def test_workflow_routes_sead_from_support_inputs() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/temporal_support.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/sead/site_support.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_temporal_support.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_site_support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/review/interval_sets.py",
        "data/sead/normalized/nordic_temporal_evidence.geojson",
        "data/sead/normalized/nordic_environmental_sites.geojson",
        "docs/report/source-relations/sead/interval-sets/report.json",
        "docs/report/source-relations/sead/interval-sets/sites.csv",
        "docs/report/source-relations/sead/chronology-claim-review/claims.csv",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)


def test_cross_core_order_routes_source_and_requires_checker() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/chronology/cross_core_order.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_cross_core_order.py",
        "docs/report/source-relations/neotoma/legacyage-chronology/sample-depth-join.csv",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)
    required = (
        "packages.bijux-pollenomics-dev.tests.lra_validation.chronology.test_cross_core_order",
        "test_compiled_order_checker_binds_retained_witness_and_rejects_mutations",
    )
    assert required in gate.REQUIRED_CHECKER_TESTS
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert (
        "packages/bijux-pollenomics-dev/tests/lra_validation/chronology/test_cross_core_order.py"
        in gate.CONSUMER_ARGS
    )


def test_sead_site_reader_checks_are_required(tmp_path: Path) -> None:
    path = "packages/bijux-pollenomics-dev/tests/source_completion/sead/test_site_support.py"
    module = (
        "packages.bijux-pollenomics-dev.tests.source_completion.sead.test_site_support"
    )
    names = (
        "test_retained_site_gap_and_claim_credit",
        "test_claim_identity_is_preserved_for_conditional_screens",
        "test_equal_size_site_inventory_cannot_hide_a_substituted_owner",
    )
    assert path in gate.CONSUMER_ARGS
    assert all((module, name) in gate.REQUIRED_CONSUMER_TESTS for name in names)
    report = tmp_path / "junit.xml"
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{module}" '
        f'name="{names[0]}"><skipped/></testcase></testsuite></testsuites>'
    )
    with pytest.raises(ValueError, match="checker"):
        gate.validate_checker_results(report, ((module, names[0]),))


def test_workflow_routes_optional_neotoma_age_inputs() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_optional_age_extrema.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/chronology/site_spans.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/text.py",
        "data/neotoma/raw/neotoma_pollen_sites.json",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)


def test_workflow_routes_deepest_cardinality_inputs() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/deepest_pollen.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_deepest_cardinality.py",
        "docs/report/propagation/source-first-observed/report.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_workflow_routes_landclim_window_age_inputs() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/study_inventory/window_age_support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/study_inventory/window_evidence.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/landclim/test_window_age_support.py",
        "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        "data/landclim/provenance/landclim-raw-predecessor.json",
        "data/landclim/normalized/nordic_pollen_site_sequences.geojson",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_workflow_routes_reveals_represented_direction_inputs() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/reveals_direction.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/krageholm_denominator_sensitivity.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_reveals_direction_resolution.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_checked_krageholm_sensitivity.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_workflow_routes_aadr_finite_moment_inputs() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/materialization/moment_compatibility.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/materialization/moment_projection.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/materialization/reconciliation.py",
        "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_moment_projection.py",
        "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_moment_compatibility.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_required_reveals_rounding_tie_rejects_skip_or_absence(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_reveals_direction_resolution",
        "test_guard_refuses_unrounded_extreme_ratio_tie",
    )
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_reveals_direction_resolution.py"
        in gate.CONSUMER_ARGS
    )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" '
        f'name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_workflow_routes_depth_slope_interval_inputs() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/depth_slope_interval.py",
        "packages/bijux-pollenomics-dev/tests/lra_validation/test_depth_slope_interval.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/depth_chronology.py",
        "docs/report/propagation/source-first-observed/report.json",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)


def test_source_bound_locality_observation_is_required_and_routed(
    tmp_path: Path,
) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.adna.workflow.adna_normalization.test_source_bound_locality_view",
        "test_real_sample_builder_and_locality_consumer_share_source_policy",
    )
    test_path = "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_source_bound_locality_view.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert test_path in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        test_path,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/chronology_epoch.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/source_bound.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/samples.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/localities.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/evidence/chronology/rows.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/service.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/registry/samples.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" '
        f'name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_workflow_routes_angular_mask_certificate_inputs() -> None:
    paths = _workflow_paths()
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_capacity.py"
        in gate.CONSUMER_ARGS
    )
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_mask.py"
        in gate.CONSUMER_ARGS
    )
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward/angular_mask.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward/angular_mass.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/spatial_field_forward/angular_capacity.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_capacity.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_checked_angular_mask.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/spatial_field_forward/test_angular_mask.py",
        "reports/science/pollen-reconstruction/spatial-field-forward/result.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_aadr_json_observation_is_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.collection.sources.aadr.test_json_identity",
        "test_required_json_admission_refuses_ambiguous_and_nonfinite",
    )
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/aadr/test_json_identity.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/aadr/decoding.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/aadr/resolution.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/aadr/materialization/inputs.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/aadr/publication.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/aadr/access_evidence.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/release_manifest.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/materialization/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/http.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/aadr/publication/support.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/aadr/materialization/accountability/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/geospatial/geojson.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/filesystem/anchors.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" '
        f'name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_ena_selector_observation_is_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.adna.sources.archive.ena.test_selector_ownership",
        "test_required_native_selector_ownership_and_extra_override",
    )
    test_path = "packages/bijux-pollenomics/tests/unit/adna/sources/archive/ena/test_selector_ownership.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert test_path in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        test_path,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/sources/archive/ena/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/sources/archive/ena/filereport.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" '
        f'name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_ena_fastq_observation_is_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.adna.sources.archive.ena.test_fastq_inventory_positions",
        "test_required_fastq_inventory_keeps_positions_and_missingness",
    )
    test_path = "packages/bijux-pollenomics/tests/unit/adna/sources/archive/ena/test_fastq_inventory_positions.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert test_path in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        test_path,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/sources/archive/ena/models.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/sources/archive/ena/filereport.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" '
        f'name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_archive_accession_evidence_is_required_and_routed(tmp_path: Path) -> None:
    test_path = "packages/bijux-pollenomics/tests/unit/adna/sources/test_archive_accession_families.py"
    module = "packages.bijux-pollenomics.tests.unit.adna.sources.test_archive_accession_families"
    required = tuple(
        (module, name)
        for name in (
            "test_retained_experiments_and_runs_preserve_archive_family",
            "test_reserved_archive_tokens_do_not_become_genbank_ranges",
        )
    )
    assert test_path in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        test_path,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/sources/accessions.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/api.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/__init__.py",
        "data/adna/governance/source_library/projects/SRP073444/sample_locality_evidence.csv",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{required[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    cases = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for _, name in required
    )
    report.write_text(f"<testsuites><testsuite>{cases}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_source_coordinate_controls_are_required_and_routed(tmp_path: Path) -> None:
    cases = (
        (
            "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.tables.test_horse_coordinate_axis",
            "test_retained_ginnerup_exception_binds_source_row_and_literal",
        ),
        (
            "packages.bijux-pollenomics.tests.unit.collection.sources.landclim.data.test_coordinate_normalization",
            "test_retained_marquer_longitude_refuses_mutated_minutes",
        ),
    )
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/tables/test_horse_coordinate_axis.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/landclim/data/test_coordinate_normalization.py",
        "packages/bijux-pollenomics/tests/support/workbooks.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/identity.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/tables/horse_nature.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/sites.py",
        "data/adna/governance/source_library/papers/10.1038-s41586-021-04018-9/supplementary/41586_2021_4018_MOESM5_ESM.xlsx",
        "data/landclim/raw/marquer_2017_reveals_taxa_grid_cells.xlsx",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    for module, name in cases:
        assert (module, name) in gate.REQUIRED_CONSUMER_TESTS
        assert module.replace(".", "/") + ".py" in gate.CONSUMER_ARGS
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{cases[0][0]}" name="{cases[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, cases)
    entries = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in cases
    )
    report.write_text(f"<testsuites><testsuite>{entries}</testsuite></testsuites>")
    gate.validate_checker_results(report, cases)


def test_geographic_geometry_observations_are_required_and_routed(
    tmp_path: Path,
) -> None:
    roots = (
        "packages/bijux-pollenomics/tests/unit/collection/spatial/test_representative_geometry_admission.py",
        "packages/bijux-pollenomics/tests/unit/collection/spatial/country_classification/test_topology_ownership.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/country/test_site_geometry.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/raa/test_density_accounting.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/svar/test_capture.py",
    )
    changed = (
        *roots,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/spatial/representative_points.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/spatial/country_classification/topology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/country/site_geometry.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/raa/density_membership.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/svar/replay.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/geospatial/geojson.py",
    )
    paths = _workflow_paths()
    assert all(path in gate.CONSUMER_ARGS for path in roots)
    assert all(
        any(_matches_workflow_path(pattern, path) for pattern in paths)
        for path in changed
    )
    modules = tuple(path.removesuffix(".py").replace("/", ".") for path in roots)
    required = tuple(
        case for case in gate.REQUIRED_CONSUMER_TESTS if case[0] in modules
    )
    assert len(required) == 9
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0][0]}" name="{required[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    entries = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in required
    )
    report.write_text(f"<testsuites><testsuite>{entries}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_reveals_column_identity_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics-lra.tests.unit.reconstruction.test_reveals_column_identity"
    test_path = "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_reveals_column_identity.py"
    required = (
        (module, "test_generated_output_collision_refuses_before_reveals[A.mean]"),
        (
            module,
            "test_valid_coordinate_survives_public_write_without_duplicate_columns",
        ),
    )
    assert test_path in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        test_path,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/regional.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/results.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{required[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    entries = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for _, name in required
    )
    report.write_text(f"<testsuites><testsuite>{entries}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_aadr_column_identity_is_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.adna.species.homo_sapiens.materialization.test_header_identity",
        "test_selected_columns_are_unambiguous_in_both_consumers",
    )
    selected = "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/materialization/test_header_identity.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens_schema.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/records.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/materialization/source_rows.py",
        "packages/bijux-pollenomics/tests/support/aadr.py",
        "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/conftest.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_forward_annulus_observations_are_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics-lra.tests.unit.workflows.test_forward"
    test_file = "packages/bijux-pollenomics-lra/tests/unit/workflows/test_forward.py"
    names = (
        "test_forward_validates_thin_annulus_relative_to_physical_area",
        "test_forward_refuses_shore_offset_rounded_to_boundary",
    )
    required = tuple((module, name) for name in names)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert all(f"{test_file}::{name}" in gate.CONSUMER_ARGS for name in names)
    paths = _workflow_paths()
    for changed in (
        test_file,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/forward.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/ring_geometry.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_gpm_disk_observations_are_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics-lra.tests.unit.dispersal.test_receiver_annulus"
    selected = (
        "packages/bijux-pollenomics-lra/tests/unit/dispersal/test_receiver_annulus.py"
    )
    names = (
        "test_disk_direct_coefficient_respects_radial_bounds",
        "test_disk_refuses_unresolved_coefficient_scaling",
    )
    required = tuple((module, name) for name in names)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/receiver_annulus.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/two_anchor_receiver.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_spatial_separation_observations_are_required_and_routed(
    tmp_path: Path,
) -> None:
    cases = (
        (
            "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/test_spatial/test_support.py",
            "test_separation_encloses_represented_residual_in_both_orders",
        ),
        (
            "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/test_scoring.py",
            "test_evaluator_refuses_buffer_above_represented_separation",
        ),
    )
    required = tuple((path[:-3].replace("/", "."), name) for path, name in cases)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert all(f"{path}::{name}" in gate.CONSUMER_ARGS for path, name in cases)
    paths = _workflow_paths()
    for changed in (
        cases[0][0],
        cases[1][0],
        "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/geospatial/distance.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0][0]}" name="{required[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in required
    )
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_aadr_location_conflicts_are_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.adna.species.homo_sapiens.test_location_conflicts",
        "test_public_release_refuses_conflicting_locations_before_country_filter",
    )
    selected = "packages/bijux-pollenomics/tests/unit/adna/species/homo_sapiens/test_location_conflicts.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/loading.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/coordinates.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/map_snapshot.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/runtime.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/models/samples.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/release.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/homo_sapiens/text.py",
        "packages/bijux-pollenomics/tests/support/aadr.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_locality_identity_and_chronology_confidence_are_required_and_routed() -> None:
    ranking = "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/test_ranking_sensitivity.py"
    chronology = "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_chronology_assignment_confidence.py"
    assert ranking in gate.CONSUMER_ARGS
    assert chronology in gate.CONSUMER_ARGS
    for module, test in (
        (
            "analysis.fieldwork.test_ranking_sensitivity",
            "test_namespaced_tokens_stay_distinct_in_every_profile",
        ),
        (
            "analysis.fieldwork.test_ranking_sensitivity",
            "test_shared_anchor_refuses_incompatible_coordinates",
        ),
        (
            "analysis.fieldwork.test_ranking_sensitivity",
            "test_shared_anchor_uses_a_complete_source_coordinate_pair",
        ),
        (
            "analysis.fieldwork.test_ranking_sensitivity",
            "test_partial_coordinate_rows_do_not_invent_a_complete_anchor",
        ),
        (
            "analysis.fieldwork.test_ranking_sensitivity",
            "test_tokenless_fallback_anchors_remain_distinct_in_sensitivity",
        ),
        (
            "reporting.adna.public_outputs.test_chronology_assignment_confidence",
            "test_comparison_confidence_is_independent_of_locality_order",
        ),
    ):
        assert (
            f"packages.bijux-pollenomics.tests.unit.{module}",
            test,
        ) in gate.REQUIRED_CONSUMER_TESTS
    paths = _workflow_paths()
    for changed in (
        ranking,
        chronology,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/locality.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/ranking.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/candidates/scoring.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/review/fieldwork/candidate_site_packets.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/public_outputs/chronology_comparisons.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/country_outputs/projection/species.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_chronology_playback_consumers_are_required_and_routed() -> None:
    selections = (
        "packages/bijux-pollenomics/tests/unit/reporting/map_playback/test_source_chronology.py",
        "packages/bijux-pollenomics/tests/unit/reporting/source_chronology/test_validation.py",
        "packages/bijux-pollenomics/tests/unit/reporting/source_chronology/test_charcoal.py",
        "packages/bijux-pollenomics/tests/unit/reporting/map_document/browser_semantics/chronology/test_generic_temporal_identity.py",
    )
    assert set(selections).issubset(gate.CONSUMER_ARGS)
    required_names = (
        "test_duplicate_source_level_refused_before_selecting_build[True]",
        "test_duplicate_source_level_refused_before_selecting_build[False]",
        "test_exact_taxon_feature_identity_must_match_selector[source_taxon_id]",
        "test_exact_taxa_can_share_literal_names_when_ids_differ",
        "test_density_refuses_a_missing_interior_feature_contribution[0]",
        "test_density_refuses_a_missing_interior_feature_contribution[1]",
        "test_density_refuses_a_missing_interior_feature_contribution[2]",
        "test_density_preserves_closed_edges_and_temporal_gaps[100-100-2]",
        "test_density_preserves_closed_edges_and_temporal_gaps[40-160-0]",
        "test_projection_rejects_derived_receipt_tampering[eligible_observation_denominator]",
        "test_refusal_only_projection_has_a_valid_receipt",
        "test_charcoal_selected_model_must_match_retained_native_reference[payload0-True]",
        "test_charcoal_selected_model_must_match_retained_native_reference[payload2-False]",
        "test_browser_refuses_flat_dates_that_contradict_declared_support[matching-interval]",
        "test_browser_refuses_flat_dates_that_contradict_declared_support[contradictory-interval]",
        "test_browser_refuses_flat_dates_that_contradict_declared_support[contradictory-point]",
    )
    assert set(required_names).issubset(
        {name for _, name in gate.REQUIRED_CONSUMER_TESTS}
    )
    paths = _workflow_paths()
    for changed in (
        *selections,
        "packages/bijux-pollenomics/tests/unit/reporting/map_playback/support.py",
        "packages/bijux-pollenomics/tests/unit/reporting/source_chronology/support.py",
        "packages/bijux-pollenomics/tests/unit/reporting/map_document/browser_semantics/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/source_chronology/charcoal.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/source_chronology/validation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_playback/feature_reconciliation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_playback/source_chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/assets/document.html",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/map_document/temporal_admission.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_fieldwork_human_sample_accounting_is_required_and_routed(
    tmp_path: Path,
) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.evidence_richness.test_human_sample_accounting",
        "test_human_locality_sample_accounting_in_public_report",
    )
    selected = "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/evidence_richness/test_human_sample_accounting.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/evidence_richness/temporal.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/evidence_richness/scoring.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/evidence_richness/service/orchestration.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/locality.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/models/localities.py",
        "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/ranking_examples.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_workflow_routes_swedish_training_leverage_sources() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_direct_pollen.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_training_leverage.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/test_swedish_training_leverage.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/model.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/configuration.py",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/config.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-19913.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-54001.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/test_swedish_training_leverage.py"
        in gate.CONSUMER_ARGS
    )
    for name in (
        "test_retained_three_folds_replay_actual_fits",
        "test_symmetric_midpoint_and_signed_extrapolation",
    ):
        assert (
            "packages.bijux-pollenomics-dev.tests.source_completion.test_swedish_training_leverage",
            name,
        ) in gate.REQUIRED_CONSUMER_TESTS


def test_positional_series_stage_seeds_are_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics-lra.tests.unit.workflows.test_series_coordinate_seed"
    selected = "packages/bijux-pollenomics-lra/tests/unit/workflows/test_series_coordinate_seed.py"
    names = (
        "test_positional_final_stage_collision_refuses_before_any_child",
        "test_positional_collision_free_seed_replays_without_changing_historical_streams",
    )
    required = tuple((module, name) for name in names)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert all(f"{selected}::{name}" in gate.CONSUMER_ARGS for name in names)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/series.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/paired.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/models/configuration.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_fieldwork_distance_precision_is_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.analysis.fieldwork.land_use.test_distance_precision",
        "test_fieldwork_context_uses_unrounded_coordinates_at_radius_boundary",
    )
    selected = "packages/bijux-pollenomics/tests/unit/analysis/fieldwork/land_use/test_distance_precision.py"
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/context.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/spatial.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/fieldwork/land_use/synthesis.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/geospatial/distance.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/spatial/country_classification/validation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/locality.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/models/localities.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_native_point_age_membership_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.analysis.lra.inputs.test_point_age_request"
    name = "test_native_point_window_uses_exact_decimal_membership"
    selected = "packages/bijux-pollenomics/tests/unit/analysis/lra/inputs/test_point_age_request.py"
    required = (module, name)
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert f"{selected}::{name}" in gate.CONSUMER_ARGS
    upper = "test_native_decimal_upper_edge_and_unrepresentable_values_refuse_safely"
    assert (module, upper) in gate.REQUIRED_CONSUMER_TESTS
    assert f"{selected}::{upper}" in gate.CONSUMER_ARGS
    for extra in (
        "test_native_point_membership_uses_canonical_decimal_bin_boundary",
        "test_native_point_window_refuses_omitted_adjacent_owner",
        "test_native_point_reader_preserves_numeric_tokens_and_refuses_duplicate_keys",
        "test_native_point_reader_refuses_dataset_id_hidden_by_float_rounding",
        "test_native_point_reader_refuses_identity_collisions_and_extreme_exponents",
    ):
        assert (module, extra) in gate.REQUIRED_CONSUMER_TESTS
        assert f"{selected}::{extra}" in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/inputs/point_age_source.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/inputs/validation.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{name}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{module}" name="{name}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_scientific_peatland_survival_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics-lra.tests.unit.workflows.test_single_site_delta_publication"
    path = "packages/bijux-pollenomics-lra/tests/unit/workflows/test_single_site_delta_publication.py"
    names = (
        "test_narrow_peatland_uses_resolved_survival_difference",
        "test_ordinary_peatland_and_unresolved_scale",
    )
    paths = _workflow_paths()
    for changed in (
        path,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/publication.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/workflows/multisite.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    for name in names:
        assert (module, name) in gate.REQUIRED_CONSUMER_TESTS
        assert f"{path}::{name}" in gate.CONSUMER_ARGS
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(
                report, tuple((module, name) for name in names)
            )
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, tuple((module, name) for name in names))


def test_sead_compound_period_observations_are_required_and_routed(
    tmp_path: Path,
) -> None:
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory.test_compound_periods"
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/test_compound_periods.py"
    names = (
        "test_compound_period_claims_remain_single_and_unresolved_in_consumers",
        "test_retained_compound_period_records_remain_indivisible",
    )
    required = tuple((module, name) for name in names)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/catalog/site_inventory/temporal.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/catalog/site_inventory/refresh.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/normalization/site_temporal_semantics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/normalization/chronology_claims.py",
        "data/sead/raw/nordic_sites.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_cohort_review_access_chronology_is_required_and_routed(tmp_path: Path) -> None:
    required = (
        "packages.bijux-pollenomics.tests.unit.analysis.lra_validation.evaluation.observation_access.test_access",
        "test_review_calendar_day_must_not_follow_utc_access_start",
    )
    selected = (
        "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/"
        "observation_access/test_access.py::" + required[1]
    )
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert selected in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected.split("::")[0],
        "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/test_release.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra_validation/evaluation/prediction_product/test_product.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/evaluation/cohort.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/evaluation/observation_access/receipt.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0]}" name="{required[1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{required[0]}" name="{required[1]}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_worksheet_identity_observations_are_required_and_routed(
    tmp_path: Path,
) -> None:
    module = "packages.bijux-pollenomics.tests.unit.collection.intake.test_worksheet_identity"
    selected = "packages/bijux-pollenomics/tests/unit/collection/intake/test_worksheet_identity.py"
    names = (
        "test_absolute_and_relative_worksheet_targets_match_across_entry_points",
        "test_landclim_quality_refuses_duplicate_cell_in_either_order[False]",
        "test_landclim_quality_refuses_cell_address_from_another_row[False]",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/quality.py",
        "packages/bijux-pollenomics/tests/support/workbooks.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_propagation_identity_boundaries_are_required_and_routed(
    tmp_path: Path,
) -> None:
    cases = (
        (
            "packages.bijux-pollenomics.tests.unit.analysis.propagation.candidates.test_exact_lag_threshold",
            "test_represented_lag_compares_before_rounded_subtraction",
        ),
        (
            "packages.bijux-pollenomics.tests.unit.analysis.propagation.network.test_duplicate_numeric_identity",
            "test_equal_numeric_duplicate_representative_is_order_independent",
        ),
    )
    paths = _workflow_paths()
    for module, name in cases:
        path = module.replace(".", "/") + ".py"
        assert (module, name) in gate.REQUIRED_CONSUMER_TESTS
        assert path in gate.CONSUMER_ARGS
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)
    for path in (
        "packages/bijux-pollenomics/tests/unit/analysis/propagation/network/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/network/codec.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/candidates/rules.py",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{cases[0][0]}" name="{cases[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, cases)
    body = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in cases
    )
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, cases)


def test_neotoma_review_accounting_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.workflow.test_review_population_accounting"
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/workflow/test_review_population_accounting.py"
    names = (
        "test_review_population_is_exhaustive_and_counts_distinguish_unavailable",
        "test_review_renderer_retains_legacy_v4_and_v5_contracts",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/workflow/conftest.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/review.py",
        "data/neotoma/raw/neotoma_pollen_sites.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    entries = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for name in names
    )
    report.write_text(f"<testsuites><testsuite>{entries}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_audits_run_in_bounded_parallel_and_validate_all_results(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading

    audits = (
        gate.Audit("Tests/First.lean", "Example.first", "first.txt"),
        gate.Audit("Tests/Second.lean", "Example.second", "second.txt"),
        gate.Audit("Tests/Third.lean", "Example.third", "third.txt"),
        gate.Audit("Tests/Fourth.lean", "Example.fourth", "fourth.txt"),
    )
    monkeypatch.setattr(gate, "AUDITS", audits)
    monkeypatch.setattr(gate, "validate_audits", lambda *args: None)
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    barrier = threading.Barrier(2, timeout=5)
    calls: list[str] = []
    lock = threading.Lock()
    active = 0
    peak = 0

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        nonlocal active, peak
        path = command[-1]
        with lock:
            calls.append(path)
            active += 1
            peak = max(peak, active)
        barrier.wait()
        with lock:
            active -= 1
        theorem = next(item.theorem for item in audits if item.path == path)
        return subprocess.CompletedProcess(
            command, 0, f"'{theorem}' does not depend on any axioms\n", ""
        )

    for name in (
        "Pollenomics/Data/Pairing.lean",
        "Tests/Data/PairingAudit.lean",
        ".lake/build/bin/pairing-checker",
        ".formal-gate-build.json",
    ):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("fixture")
    monkeypatch.setattr(subprocess, "run", run)
    gate.run_audits(tmp_path, tmp_path)
    assert set(calls) == {item.path for item in audits}
    assert peak == 2
    assert '"status": "passed"' in (tmp_path / ".formal-gate-audits.json").read_text()
    logs = next(tmp_path.glob("axiom-audits-*"))
    assert {path.name for path in logs.iterdir()} == {item.log for item in audits}
    for item in audits:
        assert item.theorem in (logs / item.log).read_text()


def test_failed_parallel_audit_cannot_leave_a_passed_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    audits = (
        gate.Audit("Tests/First.lean", "Example.first", "first.txt"),
        gate.Audit("Tests/Second.lean", "Example.second", "second.txt"),
    )
    monkeypatch.setattr(gate, "AUDITS", audits)
    monkeypatch.setattr(gate, "validate_audits", lambda *args: None)
    monkeypatch.setattr(gate, "validate_build_receipt", lambda *args: None)
    receipt = tmp_path / ".formal-gate-audits.json"
    receipt.write_text('{"status":"passed"}')

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        if command[-1] == audits[0].path:
            raise subprocess.CalledProcessError(1, command)
        return subprocess.CompletedProcess(command, 0, "unused", "")

    monkeypatch.setattr(subprocess, "run", run)
    with pytest.raises(subprocess.CalledProcessError):
        gate.run_audits(tmp_path, tmp_path)
    assert '"running"' in receipt.read_text()


def test_parallel_lean_batch_associates_results_with_source_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import threading

    second_finished = threading.Event()
    consumed: list[tuple[str, str]] = []

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        source = command[-1]
        if source == "first.lean":
            assert second_finished.wait(timeout=5)
        else:
            second_finished.set()
        return subprocess.CompletedProcess(command, 0, source, "")

    monkeypatch.setattr(subprocess, "run", run)
    gate._run_lean_batch(
        tmp_path,
        ("first.lean", "second.lean"),
        (),
        lambda source, result: consumed.append((source, result.stdout)),
    )
    assert consumed == [("first.lean", "first.lean"), ("second.lean", "second.lean")]


@pytest.mark.parametrize("interrupted", [False, True])
def test_later_lean_failure_stops_new_work_and_waits_for_running_process(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, interrupted: bool
) -> None:
    import threading

    first_started = threading.Event()
    release_first = threading.Event()
    second_failed = threading.Event()
    finished = threading.Event()
    calls: list[str] = []
    errors: list[BaseException] = []

    def run(command: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
        source = command[-1]
        calls.append(source)
        if source == "first.lean":
            first_started.set()
            assert release_first.wait(timeout=5)
            return subprocess.CompletedProcess(command, 0, "", "")
        if source == "second.lean":
            assert first_started.wait(timeout=5)
            second_failed.set()
            if interrupted:
                raise KeyboardInterrupt()
            raise subprocess.CalledProcessError(1, command)
        pytest.fail("a later window must not start after a failure")

    def execute() -> None:
        try:
            gate._run_lean_batch(
                tmp_path,
                ("first.lean", "second.lean", "third.lean"),
                (),
                lambda _source, _result: None,
            )
        except BaseException as error:
            errors.append(error)
        finally:
            finished.set()

    monkeypatch.setattr(subprocess, "run", run)
    thread = threading.Thread(target=execute)
    thread.start()
    try:
        assert second_failed.wait(timeout=5)
        assert not finished.is_set()
        assert set(calls) == {"first.lean", "second.lean"}
    finally:
        release_first.set()
        thread.join(timeout=5)
    assert finished.is_set()
    expected = KeyboardInterrupt if interrupted else subprocess.CalledProcessError
    assert len(errors) == 1 and isinstance(errors[0], expected)
    assert set(calls) == {"first.lean", "second.lean"}


def test_partial_sead_period_evidence_is_required_and_routed(tmp_path: Path) -> None:
    base = "packages/bijux-pollenomics/tests/unit/collection/sources/sead/catalog/site_inventory/"
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.sead.catalog.site_inventory."
    cases = (
        (
            module + "test_open_relative_period",
            "test_partial_calendar_bounds_survive_public_source_population",
        ),
        (
            module + "test_partial_relative_period",
            "test_only_source_supported_or_consistent_encoded_intervals_survive",
        ),
        (
            module + "test_partial_relative_period",
            "test_source_free_cache_preserves_legacy_point_and_keeps_encoded_label",
        ),
        (
            module + "test_partial_relative_period",
            "test_source_free_single_cached_bound_is_not_copied",
        ),
        (
            module + "test_partial_relative_period_retained",
            "test_retained_partial_periods_keep_site_and_claim_ownership",
        ),
        (
            "packages.bijux-pollenomics.tests.unit.reporting.map_document.browser_semantics.chronology.test_generic_temporal_identity",
            "test_partial_sead_period_stays_contextual_in_display_and_time_filter",
        ),
    )
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in cases)
    assert base + "test_partial_relative_period.py" in gate.CONSUMER_ARGS
    assert base + "test_partial_relative_period_retained.py" in gate.CONSUMER_ARGS
    assert (
        base
        + "test_open_relative_period.py::test_partial_calendar_bounds_survive_public_source_population"
        in gate.CONSUMER_ARGS
    )
    paths = _workflow_paths()
    source = "data/sead/raw/acquisitions/sead-live-d1fd2058913372eda1c12e526e0eb7c8a6cec415e9f9e9b5b92b8896597b35ac/payloads/"
    for changed in (
        base + "test_partial_relative_period.py",
        base + "test_partial_relative_period_retained.py",
        base + "test_open_relative_period.py",
        "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/test_native_rows.py",
        "packages/bijux-pollenomics/tests/unit/reporting/map_document/browser_semantics/chronology/test_generic_temporal_identity.py",
        "data/sead/raw/nordic_sites.json",
        *(
            source + "tbl_" + name + ".json"
            for name in (
                "relative_ages",
                "relative_dates",
                "analysis_entities",
                "physical_samples",
                "sample_groups",
            )
        ),
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{cases[0][0]}" name="{cases[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, cases)
    body = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in cases
    )
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, cases)


def test_source_case_coverage_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.analysis.lra.source_cases.test_cover_contract"
    names = (
        "test_public_source_case_regional_coverage_regression",
        "test_retained_v1_rehashed_regional_and_coverage_refusals",
    )
    selected = "packages/bijux-pollenomics/tests/unit/analysis/lra/source_cases/test_cover_contract.py"
    required = tuple((module, name) for name in names)
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert all(f"{selected}::{name}" in gate.CONSUMER_ARGS for name in names)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/tests/unit/analysis/lra/source_cases/support.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/source_cases/reading.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra/source_cases/results.py",
        "reports/science/pollen-reconstruction/bokesjon-pilot/parameter-sensitivity/result/source-cases/manifest.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for missing in names:
        for skipped in (False, True):
            body = "".join(
                f'<testcase classname="{module}" name="{name}">'
                f"{'<skipped/>' if name == missing and skipped else ''}</testcase>"
                for name in names
                if name != missing or skipped
            )
            report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
            with pytest.raises(ValueError, match="checker"):
                gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_animal_readiness_is_required_and_routed(tmp_path: Path) -> None:
    source = "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/foundation_outputs/recovery.py"
    test = "packages/bijux-pollenomics/tests/unit/reporting/adna/test_animal_foundation_outputs/test_readiness_boundaries.py"
    name = "test_readiness_uses_exact_coverage_and_applicable_blockers"
    module = "packages.bijux-pollenomics.tests.unit.reporting.adna.test_animal_foundation_outputs.test_readiness_boundaries"
    required = ((module, name),)
    assert f"{test}::{name}" in gate.CONSUMER_ARGS
    assert required[0] in gate.REQUIRED_CONSUMER_TESTS
    paths = _workflow_paths()
    for changed in (source, test):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{name}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{module}" name="{name}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, required)


def test_animal_normalization_counts_are_required_and_routed(tmp_path: Path) -> None:
    prefix = "packages.bijux-pollenomics.tests.unit.adna.workflow.adna_normalization"
    root = "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization"
    cases = (
        (
            "test_normalized_evidence",
            "test_normalized_animal_samples_are_final_non_pollen_evidence",
        ),
        (
            "test_species_bundle_contract",
            "test_species_normalization_bundle_builds_project_and_study_summaries_for_horse",
        ),
    )
    required = tuple(
        (f"{prefix}.{file}.AdnaNormalizationUnitTests", name) for file, name in cases
    )
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert all(
        f"{root}/{file}.py::AdnaNormalizationUnitTests::{name}" in gate.CONSUMER_ARGS
        for file, name in cases
    )
    paths = _workflow_paths()
    for changed in (
        f"{root}/test_normalized_evidence.py",
        f"{root}/test_species_bundle_contract.py",
        f"{root}/support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/chronology.py",
        "data/adna/species/equus_caballus/normalized/sample_records.csv",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[0][0]}" name="{required[0][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in required
    )
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_complete_animal_chronology_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.chronology.test_elapsed_age_evidence"
    name = "test_complete_date_tokens_and_censored_claims_preserve_evidence"
    selected = "packages/bijux-pollenomics/tests/unit/adna/projects/evidence/chronology/test_elapsed_age_evidence.py"
    required = (module, name)
    assert required in gate.REQUIRED_CONSUMER_TESTS
    assert f"{selected}::{name}" in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/tests/unit/adna/workflow/adna_normalization/test_signed_calendar.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/evidence/chronology/resolution.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{name}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, (required,))
    report.write_text(
        f'<testsuites><testsuite><testcase classname="{module}" name="{name}"/></testsuite></testsuites>'
    )
    gate.validate_checker_results(report, (required,))


def test_workflow_routes_retained_english_distance_order() -> None:
    paths = _workflow_paths()
    for path in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/english_distance_order.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_english_distance_order.py",
        "docs/report/pollen-reconstruction/author-lra-constrained/circular-receiver-domain/report.json",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths)
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_english_distance_order.py"
        in gate.CONSUMER_ARGS
    )
    for name in (
        "test_retained_receiver_order",
        "test_rehashed_gap_in_retained_geometry_is_refused",
    ):
        assert (
            "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.test_english_distance_order",
            name,
        ) in gate.REQUIRED_CONSUMER_TESTS


def test_sead_reconciliation_is_required_and_source_routed(tmp_path: Path) -> None:
    base = "packages/bijux-pollenomics/tests/unit/collection/sources/sead/evidence/"
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.sead.evidence."
    cases = (
        (
            module + "test_partial_period_reconciliation",
            "test_partial_period_changes_only_derived_values_without_mutation",
        ),
        (
            module + "test_partial_period_reconciliation",
            "test_public_builder_refuses_unadmitted_source",
        ),
        (
            module + "test_partial_period_reconciliation",
            "test_public_builder_binds_lineage_cache_admission_and_source_tables",
        ),
        (
            module + "test_partial_period_reconciliation_retained",
            "test_retained_source_reconciliation_preserves_eleven_sole_label_sites",
        ),
    )
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in cases)
    assert base + "test_partial_period_reconciliation.py" in gate.CONSUMER_ARGS
    assert (
        base + "test_partial_period_reconciliation_retained.py::" + cases[3][1]
        in gate.CONSUMER_ARGS
    )
    paths = _workflow_paths()
    source = "data/sead/raw/acquisitions/sead-live-d1fd2058913372eda1c12e526e0eb7c8a6cec415e9f9e9b5b92b8896597b35ac/payloads/"
    for changed in (
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/evidence/partial_period_reconciliation.py",
        base + "test_partial_period_reconciliation.py",
        base + "test_partial_period_reconciliation_retained.py",
        "data/sead/raw/nordic_sites.json",
        "data/sead/normalized/chronology_claims.json",
        "data/sead/normalized/nordic_environmental_sites.geojson",
        "data/sead/normalized/source_lineage.json",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/repository.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/evidence/sources/sead.py",
        *(
            source + "tbl_" + name + ".json"
            for name in (
                "sites",
                "relative_ages",
                "relative_dates",
                "analysis_entities",
                "physical_samples",
                "sample_groups",
            )
        ),
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{cases[3][0]}" name="{cases[3][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, cases)
    body = "".join(
        f'<testcase classname="{module}" name="{name}"/>' for module, name in cases
    )
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, cases)


def test_neotoma_chronology_ownership_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.neotoma.chronology.test_quality"
    selected = "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/chronology/test_quality.py"
    names = (
        "test_owned_reversal_survives_foreign_dataset_claim",
        "test_owned_competing_claims_withhold_point_order",
        "test_missing_source_point_withholds_order_instead_of_skipping_sample",
        "test_control_conflict_without_alternative_withholds_envelope",
        "test_malformed_control_conflict_detail_withholds_envelope",
    )
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/tests/unit/collection/sources/neotoma/chronology/quality_source.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/chronology.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/identifiers.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/diagnostics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/chronology/quality.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/chronology/source_support.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_animal_scope_and_chronology_consumers_are_required_and_routed() -> None:
    selections = (
        "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_country_scope_counts.py",
        "packages/bijux-pollenomics/tests/unit/reporting/adna/public_outputs/test_chronology_interval_boundaries.py",
    )
    assert set(selections).issubset(gate.CONSUMER_ARGS)
    names = {
        "test_sample_counts_do_not_cross_species_scope_or_country",
        "test_one_scope_keeps_its_sample_total",
        "test_unmatched_sample_and_duplicate_species_scopes_are_refused",
        "test_country_payload_supplies_missing_row_country",
        "test_missing_evidence_is_not_counted_and_invalid_identity_is_refused",
        "test_public_comparisons_require_endpoints_and_include_contact[mean-only]",
        "test_public_comparisons_require_endpoints_and_include_contact[partial]",
        "test_public_comparisons_require_endpoints_and_include_contact[explicit-point]",
        "test_public_comparisons_require_endpoints_and_include_contact[endpoint-contact]",
        "test_first_signal_accounts_for_reversed_and_undated_rows",
    }
    assert names.issubset({name for _, name in gate.REQUIRED_CONSUMER_TESTS})
    paths = _workflow_paths()
    for changed in (
        *selections,
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/public_outputs/country_coverage.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/public_outputs/chronology_comparisons.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/public_outputs/first_appearance.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_palmyra_calendar_is_required_and_routed(tmp_path: Path) -> None:
    module = "packages.bijux-pollenomics.tests.unit.adna.projects.evidence.test_palmyra_calendar"
    names = (
        "test_palmyra_article_dates_use_both_calendar_endpoints",
        "test_palmyra_bridge_retains_two_treatments_and_source_calendar",
        "test_palmyra_article_wording_matches_retained_blob",
        "test_palmyra_provenance_distinguishes_calendar_and_context",
        "test_normalized_camel_samples_preserve_source_calendar_without_widening_roster",
    )
    selected = "packages/bijux-pollenomics/tests/unit/adna/projects/evidence/test_palmyra_calendar.py"
    required = tuple((module, name) for name in names)
    assert selected in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/evidence/article_samples.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/evidence/chronology/source_wording.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/projects/sample_master/tables/camel_samples.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/normalization/samples.py",
        "data/adna/governance/source_library/projects/SRP073444/paper_table_s1_sample_bridge.csv",
        "data/adna/governance/source_library/projects/SRP073444/paper_table_s1_sample_bridge.csv.metadata.json",
        "data/adna/governance/source_library/papers/10.1111-1755-0998.12551/article.html.gz",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for missing in names:
        for skipped in (False, True):
            body = "".join(
                f'<testcase classname="{module}" name="{name}">'
                f"{'<skipped/>' if name == missing and skipped else ''}</testcase>"
                for name in names
                if name != missing or skipped
            )
            report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
            with pytest.raises(ValueError, match="checker"):
                gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_sead_source_json_admission_is_required_and_routed(tmp_path: Path) -> None:
    path = "packages/bijux-pollenomics/tests/unit/collection/sources/sead/acquisition/full/test_source_json_admission.py"
    module = "packages.bijux-pollenomics.tests.unit.collection.sources.sead.acquisition.full.test_source_json_admission"
    names = (
        "test_initial_source_bytes_refuse_ambiguous_or_nonfinite_json",
        "test_linked_source_bytes_refuse_ambiguous_owner_before_join",
        "test_valid_source_bytes_preserve_rows_and_page_completion",
        "test_later_ambiguous_page_retains_partial_failure_and_request_context",
        "test_valid_linked_source_page_reaches_inventory_without_new_identity",
        "test_injected_decoded_nonfinite_source_cannot_complete_a_receipt",
        "test_injected_decoded_nonfinite_linked_value_cannot_join",
    )
    required = tuple((module, name) for name in names)
    assert path in gate.CONSUMER_ARGS
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    paths = _workflow_paths()
    for changed in (
        path,
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/decoding.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/transport.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/context/transport.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/acquisition/full/retrieval.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/collection/__init__.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/sead/collection/validation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/http.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/errors/cleanup.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{module}" name="{names[0]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(f'<testcase classname="{module}" name="{name}"/>' for name in names)
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_animal_identity_obligations_are_required_and_routed(tmp_path: Path) -> None:
    base = "packages/bijux-pollenomics/tests/unit/adna/projects/sample_master/"
    module = "packages.bijux-pollenomics.tests.unit.adna.projects.sample_master.test_identity_resolution"
    names = (
        "test_exact_duplicate_preserves_source_identity_and_admission[ambiguous]",
        "test_exact_duplicate_preserves_source_identity_and_admission[provisional]",
        "test_exact_duplicate_preserves_source_identity_and_admission[final]",
        "test_unresolved_identity_survives_final_row_permutation_and_regrouping",
        "test_provisional_obligation_survives_compatible_final_row",
        "test_compatible_final_sources_remain_final_and_conflicts_refuse",
        "test_unknown_identity_status_remains_unadmitted_and_notes_are_preserved",
        "test_mixed_admission_evidence_cannot_be_promoted_by_source_order",
        "test_distinct_recovered_evidence_can_remain_final_in_either_order",
        "test_sample_merger_and_normalizer_share_recovered_evidence_policy",
        "test_distinct_ambiguity_notes_survive_permutations_and_regrouping",
        "test_literal_note_delimiters_are_preserved_as_source_text",
    )
    required = tuple((module, name) for name in names) + (
        (
            module + "_retained",
            "test_retained_ambiguous_rows_do_not_gain_normalized_admission",
        ),
    )
    assert all(item in gate.REQUIRED_CONSUMER_TESTS for item in required)
    assert base + "test_identity_resolution.py" in gate.CONSUMER_ARGS
    assert base + "test_identity_resolution_retained.py" in gate.CONSUMER_ARGS
    paths = _workflow_paths()
    prefix = "packages/bijux-pollenomics/src/bijux_pollenomics/"
    for changed in (
        base + "test_identity_resolution.py",
        base + "test_identity_resolution_retained.py",
        prefix + "adna/domain/sample_evidence.py",
        prefix + "adna/projects/sample_master/identity.py",
        prefix + "adna/workflow/normalization/samples.py",
        prefix + "adna/projects/registry/samples.py",
        prefix + "adna/projects/registry/localities.py",
        prefix + "adna/projects/evidence/sites.py",
        prefix + "adna/projects/evidence/coordinates.py",
        prefix + "core/repository.py",
        *(
            prefix + path
            for path in (
                "__init__.py",
                "core/__init__.py",
                "core/chronology/__init__.py",
                "core/chronology/source_metadata.py",
                "core/errors/__init__.py",
                "core/errors/cleanup.py",
                "core/files.py",
                "core/geospatial/__init__.py",
                "core/tabular.py",
                "core/xml_security.py",
            )
        ),
        "data/adna/governance/source_library/projects/PRJEB90141/native_sample_context.json",
        "data/adna/governance/source_library/projects/SRP073444/paper_table_s1_sample_bridge.csv",
        "data/adna/governance/source_library/papers/10.1093-gbe-evaf181/supplementary/GBE_Supplementary_Tables_S1-18_Goat_imputation.xlsx",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    report = tmp_path / "junit.xml"
    for body in (
        "",
        f'<testcase classname="{required[-1][0]}" name="{required[-1][1]}"><skipped/></testcase>',
    ):
        report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
        with pytest.raises(ValueError, match="checker"):
            gate.validate_checker_results(report, required)
    body = "".join(
        f'<testcase classname="{name}" name="{case}"/>' for name, case in required
    )
    report.write_text(f"<testsuites><testsuite>{body}</testsuite></testsuites>")
    gate.validate_checker_results(report, required)


def test_consumer_selectors_do_not_repeat_explicit_nodes() -> None:
    """A whole-file selector already includes each of its test nodes."""
    whole_files = {selector for selector in gate.CONSUMER_ARGS if "::" not in selector}
    redundant = [
        selector
        for selector in gate.CONSUMER_ARGS
        if "::" in selector and selector.split("::", 1)[0] in whole_files
    ]
    assert not redundant


def test_point_coincidence_sources_trigger_the_exact_input_workflow() -> None:
    paths = _workflow_paths()
    for changed in (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/landclim_point_coincidence.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_site_identity.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_landclim_point_coincidence.py",
        "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        "data/landclim/raw/landclim_sources.json",
        "data/neotoma/relational/surfaces/sites/part-00001.json",
        "docs/report/source-relations/neotoma/lra-prerequisites/projection.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_native_measure_disposition_sources_trigger_the_exact_input_workflow() -> None:
    """Keep the represented Nordic source and its checker in the gate route."""
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Data/NativeMeasureDisposition.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/direct_pollen_measure_strata.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/neotoma/test_native_measure_dispositions.py",
        "docs/report/regions/nordic/direct-pollen/manifest.json",
        "docs/report/regions/nordic/direct-pollen/source-measures/report.json",
        "docs/report/source-relations/neotoma/pollen-screen/report.json",
        "data/neotoma/relational/surfaces/observations/part-00001.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_landclim_window_sample_support_sources_trigger_formal_workflow() -> None:
    """Keep the source-bound window sample consumer in the formal route."""
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Time/DepthOrder.lean",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/study_inventory/window_sample_support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/landclim/study_inventory/window_evidence.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/landclim/test_window_sample_support.py",
        "data/landclim/raw/landclim_ii_site_metadata.xlsx",
        "data/landclim/provenance/landclim-raw-predecessor.json",
        "data/landclim/normalized/nordic_pollen_site_sequences.geojson",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_english_radial_order_sources_trigger_formal_workflow() -> None:
    """Route the pinned finite ring account and checker consumers."""
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Statistics/RadialOrder.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/english_distance_order.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_english_radial_order_certificate.py",
        "docs/report/pollen-reconstruction/author-lra-constrained/circular-receiver-domain/report.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_paired_outcome_sources_trigger_formal_workflow() -> None:
    """Keep the paired categorical consumer and its owner on the formal route."""
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Statistics/PairedOutcome.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/paired_gain_audit.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_paired_gain_audit.py",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_swedish_persistence_admission_routes_to_formal_consumer() -> None:
    """Keep present-bin admission controls in the maintained hosted gate."""
    paths = _workflow_paths()
    source = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/swedish_persistence.py"
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/nordic/test_swedish_persistence_support.py"
    for changed in (source, selected):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    assert selected in gate.CONSUMER_ARGS


def test_hellinger_panel_owner_triggers_formal_workflow() -> None:
    """Run the panel witness when its checker, host or scientific owner changes."""
    from fnmatch import fnmatchcase

    import yaml

    workflow = yaml.load(
        (ROOT / ".github/workflows/lra-exact-inputs.yml").read_text(),
        Loader=yaml.BaseLoader,
    )
    paths = workflow["on"]["pull_request"]["paths"]
    for path in (
        "formal/Pollenomics/Statistics/HellingerPanel.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/hellinger_panel.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_hellinger_panel_reweighting.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/spatial/hellinger.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/metrics.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/contracts.py",
    ):
        assert any(fnmatchcase(path, pattern) for pattern in paths), path


def test_ordered_love_support_runs_with_its_source_inputs() -> None:
    """Route the real consumers and their source-backed geometry controls."""
    selected = (
        "packages/bijux-pollenomics-lra/tests/unit/workflows/test_analytical_partitioned_deposition.py",
        "packages/bijux-pollenomics-lra/tests/unit/workflows/test_optimized_partitioned_deposition.py",
        "packages/bijux-pollenomics/tests/unit/analysis/lra/execution/test_radial_support.py",
    )
    inputs = (
        "reports/science/pollen-reconstruction/bokesjon-pilot/parameter-sensitivity/result/report.json",
        "data/neotoma/raw/bokesjon-core-sources/basin-sources.json",
    )
    paths = _workflow_paths()
    for path in (*selected, *inputs):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert all(path in gate.CONSUMER_ARGS for path in selected)


def test_weighted_cancellation_consumers_remain_selected() -> None:
    """Require both the compiled witness and independent common-scale control."""
    module = "packages.bijux-pollenomics-dev.tests.landscape_history.landclim.test_cancellation_attribution"
    path = module.replace(".", "/") + ".py"
    assert path in gate.CONSUMER_ARGS
    checker_test = (module, "test_retained_matched_cancellation_with_compiled_checker")
    scale_test = (module, "test_retained_cohort_has_one_exact_weight_and_taxon_scale")
    assert checker_test in gate.REQUIRED_CHECKER_TESTS
    assert scale_test in gate.REQUIRED_CONSUMER_TESTS


def test_common_chronology_sources_trigger_formal_workflow() -> None:
    """Route the represented atlas roster, checker bridge and scored owner."""
    paths = _workflow_paths()
    for changed in (
        "formal/Pollenomics/Time/SeadCommonSupport.lean",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/candidates/common_support.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/candidates/scoring.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/domain/locality.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/adna/atlas_evidence_rows/localities.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/governance/atlas_candidates/point_inputs.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/species/definitions.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/adna/workflow/paths.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/core/temporal_semantics.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/adna/common_chronology_support.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/adna/test_common_chronology_support.py",
        "data/adna/species/bos_taurus/normalized/locality_summaries.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    assert (
        "packages/bijux-pollenomics-dev/tests/source_completion/adna/test_common_chronology_support.py::test_checked_maintained_common_support"
        in gate.CONSUMER_ARGS
    )


def test_synthetic_onset_lags_are_selected_and_routed() -> None:
    """Changes to the source-owned synthetic roster trigger its checker."""
    selected = "packages/bijux-pollenomics-dev/tests/lra_validation/test_synthetic_onset_lags.py"
    assert selected in gate.CONSUMER_ARGS
    assert any(
        checker.binary == "onset-lag-checker"
        and checker.tests
        == (
            (
                "packages.bijux-pollenomics-dev.tests.lra_validation.test_synthetic_onset_lags",
                "test_compiled_onset_lags_match_synthetic_consumers",
            ),
        )
        for checker in gate.CHECKERS
    )
    paths = _workflow_paths()
    for changed in (
        selected,
        "formal/Pollenomics/Propagation/OnsetLag.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/propagation/onset_lags.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/propagation_challenge.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/change_time_challenge.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/event_estimation.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/propagation/network/__init__.py",
        "docs/report/synthetic-validation/propagation/report.json",
        "docs/report/synthetic-validation/change-time/report.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_source_owner_deletion_is_selected_and_routed() -> None:
    """Source samples, the owner consumer and the checker share a gate."""
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_deletion.py"
    assert selected in gate.CONSUMER_ARGS
    assert any(
        checker.binary == "owner-deletion-checker"
        and checker.tests
        == (
            (
                "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.bokesjon_pilot.test_owner_deletion",
                "test_source_owner_deletion_runs_actual_consumer_and_checker",
            ),
        )
        for checker in gate.CHECKERS
    )
    paths = _workflow_paths()
    for changed in (
        selected,
        "docs/development/bokesjon-owner-deletion.md",
        "formal/Pollenomics/Methods/REVEALS/OwnerDeletion.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/owner_deletion.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/sample_weighting.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/sample_contributions.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json",
        "reports/science/pollen-reconstruction/bokesjon-pilot/protocol.json",
        "reports/science/pollen-reconstruction/bokesjon-pilot/regional-point-reveals/request.json",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )


def test_swedish_denominator_support_routes_owned_inputs() -> None:
    """Run the certificate when its source, checker or input owners change."""
    test = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_denominator_support.py"
    paths = _workflow_paths()
    for path in (
        test,
        "formal/Pollenomics/Statistics/DenominatorEnvelope.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_denominator_support/source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_denominator_support/solver.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_direct_pollen.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_lake_trajectory.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/__init__.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json",
        "docs/report/countries/sweden/observed-pollen-trajectory/report.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-54001.json",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert test in gate.CONSUMER_ARGS


def test_conditional_moment_inputs_and_checker_are_routed() -> None:
    paths = _workflow_paths()
    inputs = (
        "formal/Pollenomics/Statistics/ConditionalMoment.lean",
        "formal/Pollenomics/Commands/Statistics/ConditionalMoment.lean",
        "formal/Tests/Statistics/ConditionalMomentTailAudit.lean",
        "formal/Tests/Statistics/ConditionalMomentFloorAudit.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/uncertainty_screens.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/test_uncertainty_screens.py",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/result.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/contrasts.csv",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/protocol.json",
    )
    for changed in inputs:
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    test_file = inputs[5]
    assert test_file in gate.CONSUMER_ARGS
    checker = next(
        item for item in gate.CHECKERS if item.binary == "conditional-moment-checker"
    )
    assert checker.env == "BIJUX_LRA_CONDITIONAL_MOMENT_CHECKER"
    assert {test[1] for test in checker.tests} >= {
        "test_checked_retained_screens_and_adversarial_flags",
        "test_inclusive_tail_witness_and_strict_floor_checker",
    }


def test_owner_incidence_routes_retained_source_and_checker() -> None:
    """Keep the conditional owner-union witness bound to its retained inputs."""
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_owner_union_incidence.py"
    paths = _workflow_paths()
    for path in (
        selected,
        "formal/Pollenomics/Data/ConditionalOwnerIncidence.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/owner_union_incidence.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/sample_contributions.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/taxa/native.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-005.json",
        "data/neotoma/raw/bokesjon-core-sources/taxon-definitions/taxon-33953.json",
        "reports/science/pollen-reconstruction/bokesjon-pilot/protocol.json",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert selected in gate.CONSUMER_ARGS


def test_grouped_attenuation_sources_and_checker_are_routed() -> None:
    paths = _workflow_paths()
    inputs = (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/grouped/attenuation.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/abborrtjarnen_age_ppe/grouped/test_attenuation.py",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/result.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/contrasts.csv",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/protocol.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/grouped/source-result.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/grouped/report.json",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/grouped/contrasts.csv",
        "reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/grouped/manifest.json",
    )
    for changed in inputs:
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    assert inputs[1] in gate.CONSUMER_ARGS
    checker = next(
        item
        for item in gate.CHECKERS
        if item.binary == "directional-cancellation-checker"
    )
    assert (
        "packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.grouped.test_attenuation",
        "test_retained_directional_checker_and_identity",
    ) in checker.tests


def test_swedish_pollen_phase_routes_native_roster_and_checker() -> None:
    """Keep the common-phase certificate bound to the maintained source owners."""
    selected = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_swedish_pollen_phase.py"
    paths = _workflow_paths()
    for path in (
        selected,
        "formal/Pollenomics/Data/SwedishPollenPhase.lean",
        "formal/Pollenomics/Commands/Data/SwedishPollenPhase.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_pollen_phase.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/swedish_denominator_support/source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_direct_pollen.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/swedish_lake_trajectory.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/sources/neotoma/relational/chronology.py",
        "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json",
        "docs/report/countries/sweden/observed-pollen-trajectory/report.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json",
        "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-54001.json",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert selected in gate.CONSUMER_ARGS


def test_swedish_figure_sources_and_checker_are_routed() -> None:
    """Keep the bounded figure consumer and its source identities in the gate."""
    paths = _workflow_paths()
    inputs = (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/swedish_axis_bounds.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/essd_reproduction/published_figure_comparison.py",
        "packages/bijux-pollenomics-dev/tests/essd_reproduction/test_swedish_axis_bounds.py",
        "reports/science/vegetation-reference/southern-sweden-figure/printed-labels.csv",
        "reports/science/vegetation-reference/southern-sweden-figure/report.json",
        "docs/development/swedish-figure-composition-bounds.md",
        "formal/Pollenomics/Statistics/SwedishFigureBounds.lean",
    )
    for changed in inputs:
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    assert inputs[2] in gate.CONSUMER_ARGS
    checker = next(
        item for item in gate.CHECKERS if item.binary == "swedish-figure-bounds-checker"
    )
    assert checker.env == "BIJUX_LRA_SWEDISH_FIGURE_CHECKER"
    assert (
        "packages.bijux-pollenomics-dev.tests.essd_reproduction.test_swedish_axis_bounds",
        "test_source_constants_and_weight_bound_with_compiled_checker",
    ) in checker.tests


def test_cereal_screen_routes_modeled_sources_and_checker() -> None:
    """Select the modeled map, native controls and checker in formal CI."""
    paths = _workflow_paths()
    inputs = (
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_cereal_screen/source.py",
        "packages/bijux-pollenomics-dev/tests/source_completion/landclim_cereal_screen/test_source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/landclim_modeled_panels.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/context/polygons/external.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/reporting/modeled_context/publication_projection.py",
        "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py",
        "data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson",
        "data/landclim/raw/landclim_ii_reveals_results.zip",
        "data/landclim/raw/landclim_ii_grid_cell_quality.xlsx",
        "data/landclim/raw/landclim_ii_taxa_pft_ppe_fsp_values.csv",
        "formal/Pollenomics/Data/CerealScreen.lean",
    )
    for path in inputs:
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert inputs[1] in gate.CONSUMER_ARGS
    checker = next(
        item for item in gate.CHECKERS if item.binary == "cereal-screen-checker"
    )
    assert checker.env == "BIJUX_LRA_CEREAL_SCREEN_CHECKER"
    assert (
        "packages.bijux-pollenomics-dev.tests.source_completion.landclim_cereal_screen.test_source",
        "test_native_map_and_archive_with_compiled_cereal_checker",
    ) in checker.tests


def test_paired_love_radius_sources_and_checker_are_routed() -> None:
    """Keep the paired consumer and its represented-input checker together."""
    selected = (
        "packages/bijux-pollenomics-lra/tests/unit/reconstruction/test_paired_radius.py"
    )
    paths = _workflow_paths()
    for changed in (
        selected,
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/paired_radius.py",
        "formal/Pollenomics/Methods/LOVE/PairedRadius.lean",
        "formal/Tests/Methods/LOVE/PairedRadiusContrastAudit.lean",
        "formal/Tests/Methods/LOVE/PairedRadiusSelectionAudit.lean",
        "docs/development/love-paired-radius-covariance.md",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths)
    assert selected in gate.CONSUMER_ARGS
    checker = next(
        item
        for item in gate.CHECKERS
        if item.binary == "love-finite-covariance-checker"
    )
    assert (
        "packages.bijux-pollenomics-lra.tests.unit.reconstruction.test_paired_radius",
        "test_actual_shared_love_result_and_real_gram_checker",
    ) in checker.tests


def test_shared_productivity_sources_and_checkers_are_routed() -> None:
    """Route the panel source, synthetic transport and their two checkers."""
    paths = _workflow_paths()
    directory = "packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/shared_productivity"
    for changed in (
        f"{directory}/test_certificate.py",
        f"{directory}/test_transport.py",
        f"{directory}/test_qualified_source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/shared_productivity/source.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/source_observed_panels/account.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/reconstruction_challenge.py",
        "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py",
        "data/landclim/raw/landclim_ii_reveals_results.zip",
        "docs/report/pollen-reconstruction/swedish-observed-common-panel/report.json",
        "docs/report/pollen-reconstruction/swedish-observed-lake-panels/report.json",
        "docs/report/synthetic-validation/reconstruction/report.json",
        "configs/ci/qualified-report-sources/swedish-observed-common-panel.json",
        "configs/ci/qualified-report-sources/swedish-observed-lake-panels.json",
        "docs/development/shared-productivity-reconciliation.md",
        "formal/Pollenomics/Statistics/SharedProductivity.lean",
        "formal/Pollenomics/Statistics/SharedTransport.lean",
    ):
        assert any(_matches_workflow_path(pattern, changed) for pattern in paths), (
            changed
        )
    for name, filename, test in (
        (
            "shared-productivity-checker",
            "test_certificate",
            "test_retained_source_rosters_and_compiled_certificates",
        ),
        (
            "shared-transport-checker",
            "test_transport",
            "test_synthetic_transport_source_and_compiled_obstruction",
        ),
    ):
        selected = f"{directory}/{filename}.py"
        assert selected in gate.CONSUMER_ARGS
        checker = next(item for item in gate.CHECKERS if item.binary == name)
        assert (
            f"packages.bijux-pollenomics-dev.tests.source_completion.pollen_reconstruction.shared_productivity.{filename}",
            test,
        ) in checker.tests


def test_nordic_spatial_separation_routes_source_and_checker() -> None:
    """Keep the source roster and both represented fold designs in the gate."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        PINS,
    )

    selected = "packages/bijux-pollenomics-dev/tests/source_completion/nordic_spatial_separation/test_certificate.py"
    paths = _workflow_paths()
    for path in (
        *PINS,
        selected,
        "formal/Pollenomics/Statistics/SpatialSeparation.lean",
        "formal/Pollenomics/Commands/Statistics/SpatialSeparation.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/spatial_separation.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/nordic/spatial_selection_account.py",
        "docs/development/nordic-spatial-separation.md",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert selected in gate.CONSUMER_ARGS
    checker = next(
        item for item in gate.CHECKERS if item.binary == "spatial-separation-checker"
    )
    assert (
        "packages.bijux-pollenomics-dev.tests.source_completion.nordic_spatial_separation.test_certificate",
        "test_retained_source_with_compiled_checker",
    ) in checker.tests


def test_joint_age_scenarios_route_synthetic_sources_and_checker() -> None:
    """Keep the finite shared-age consumer and its source roster in the gate."""
    from bijux_pollenomics_dev.ci.formal.historical_joint_age import CHECKER_TESTS
    from bijux_pollenomics_dev.lra_validation.joint_age_scenarios import PINS

    selected = "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_source.py"
    current = "packages/bijux-pollenomics-dev/tests/lra_validation/joint_age_scenarios/test_geodesic_epoch.py"
    paths = _workflow_paths()
    for path in (
        *PINS,
        selected,
        current,
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/formal/historical_checker_plugin.py",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/formal/historical_joint_age.py",
        "formal/Pollenomics/Propagation/JointAgeScenarios.lean",
        "formal/Pollenomics/Commands/Propagation/JointAgeScenarios.lean",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/joint_age_scenarios.py",
        "docs/development/synthetic-joint-age-scenarios.md",
    ):
        assert any(_matches_workflow_path(pattern, path) for pattern in paths), path
    assert selected in gate.CONSUMER_ARGS
    assert current in gate.CONSUMER_ARGS
    assert (
        frozenset(
            {
                "test_finite_checker_boundaries_and_unshared_middle",
                "test_synthetic_source_joint_scenarios_with_compiled_checker",
            }
        )
        == CHECKER_TESTS
    )
    historical_module = "packages.bijux-pollenomics-dev.tests.lra_validation.joint_age_scenarios.test_source"
    for name in CHECKER_TESTS:
        assert (historical_module, name) in gate.REQUIRED_CONSUMER_TESTS
    checker = next(
        item for item in gate.CHECKERS if item.binary == "joint-age-scenario-checker"
    )
    assert (
        "packages.bijux-pollenomics-dev.tests.lra_validation.joint_age_scenarios.test_geodesic_epoch",
        "test_geodesic_epoch_uses_the_audited_joint_age_checker",
    ) in checker.tests
