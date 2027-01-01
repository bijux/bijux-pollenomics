from __future__ import annotations

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from types import ModuleType

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation.reference_replay import (
    compare_vectors,
    comparison_outcome,
    normalize_r_numbers,
    replay,
)


def test_r_literal_equivalence_preserves_strings_and_binary64_values() -> None:
    assert normalize_r_numbers('c(0.1,1.0,"taxon1.0")') == normalize_r_numbers(
        'c(0x1.999999999999ap-4,0x1.0000000000000p+0,"taxon1.0")'
    )
    assert normalize_r_numbers('c(0.1,"1.0")') != normalize_r_numbers(
        'c(0.10000000000000002,"1.0")'
    )
    assert normalize_r_numbers('c(1L,"1.0")') != normalize_r_numbers('c(1,"1.0")')


def test_comparison_preserves_nonfinite_positions_and_exact_coordinates() -> None:
    values = np.array([1.0, np.nan, np.inf, -np.inf])
    assert compare_vectors(values, values, rtol=1e-10, atol=1e-10, exact_indices=(0,))[
        "nan_positions"
    ] == [1]
    changed = values.copy()
    changed[0] += 1e-12
    assert (
        comparison_outcome(changed, values, rtol=1e-10, atol=1e-10, exact_indices=(0,))[
            "status"
        ]
        == "failed"
    )
    changed[0], changed[1] = 1.0, 0.0
    assert (
        comparison_outcome(changed, values, rtol=1e-10, atol=1e-10)["status"]
        == "failed"
    )


def test_shapes_strings_and_out_of_range_exact_coordinates_refuse() -> None:
    with pytest.raises(AssertionError, match="dimensions"):
        compare_vectors(np.array([1]), np.array([1, 2]), rtol=0, atol=0)
    with pytest.raises(AssertionError, match="outside"):
        compare_vectors(
            np.array([1]), np.array([1]), rtol=0, atol=0, exact_indices=(1,)
        )
    assert (
        comparison_outcome(np.array(["absent"]), np.array(["present"]), rtol=0, atol=0)[
            "status"
        ]
        == "failed"
    )


def test_certificate_tampering_refuses_before_output(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "certificate.json").write_text("{}\n")
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="certificate differs"):
        replay(tmp_path, bundle, output)
    assert not output.exists()


def test_utf8_certificate_is_read_under_an_ascii_locale(tmp_path: Path) -> None:
    bundle = tmp_path / "pollen-å"
    bundle.mkdir()
    certificate = bundle / "certificate.json"
    certificate.write_bytes('{"taxon":"råg"}'.encode())
    environment = dict(os.environ)
    environment.update(LC_ALL="C", LANG="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
    code = """
import hashlib
from pathlib import Path
import sys
from bijux_pollenomics_dev.lra_validation import reference_replay
bundle = Path(sys.argv[1])
reference_replay.CERTIFICATE_SHA256 = hashlib.sha256((bundle / 'certificate.json').read_bytes()).hexdigest()
def reached(_repository):
    raise RuntimeError('certificate decoded')
reference_replay._replay_source_hashes = reached
try:
    reference_replay.replay(bundle, bundle, bundle / 'result')
except RuntimeError as exc:
    assert str(exc) == 'certificate decoded'
else:
    raise AssertionError('source identity was not reached')
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(bundle)],
        env=environment,
        capture_output=True,
        check=False,
        timeout=30,
    )
    assert completed.returncode == 0, completed.stderr
    assert not (bundle / "result").exists()


def test_replay_report_qualifies_runtime_source_identity(tmp_path: Path) -> None:
    repository = Path(__file__).resolve().parents[4]
    environment = dict(os.environ)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment.update(LC_ALL="C", LANG="C", PYTHONUTF8="0", PYTHONCOERCECLOCALE="0")
    environment["PYTHONPATH"] = os.pathsep.join(
        str(repository / path)
        for path in (
            "packages/bijux-pollenomics-dev/src",
            "packages/bijux-pollenomics-lra/src",
            "packages/bijux-pollenomics/src",
        )
    )
    output = tmp_path / "report"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.lra_validation.reference_replay",
            "--repository",
            str(repository),
            "--bundle",
            str(
                repository
                / "docs/report/method-certification/original-r-reference/reference-bundle"
            ),
            "--output",
            str(output),
        ],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    report = json.loads((output / "report.json").read_text())
    assert report["runtime_source_identity_scope"] == (
        "before-and-after on-disk source and engine/oracle module path checks; "
        "loaded code and bytecode caches are not attested; capture is not atomic"
    )


def _installed_replay(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path]:
    import shutil

    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    source = Path(module.__file__).resolve()
    original_repository = source.parents[5]
    repository = tmp_path / "repository"
    for relative in (
        "packages/bijux-pollenomics-lra/src",
        "packages/bijux-pollenomics-lra/tests/reference/lra_oracle",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/lra_reference",
    ):
        shutil.copytree(
            original_repository / relative,
            repository / relative,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    canonical = (
        repository
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/reference_replay.py"
    )
    canonical.parent.mkdir(parents=True)
    shutil.copyfile(source, canonical)
    namespace = tmp_path / "site-packages/bijux_pollenomics_dev"
    installed = namespace / "lra_validation/reference_replay.py"
    installed.parent.mkdir(parents=True)
    shutil.copyfile(source, installed)
    shutil.copytree(
        source.parent.parent / "ci/lra_reference", namespace / "ci/lra_reference"
    )
    monkeypatch.setattr(module, "__file__", str(installed))
    return repository, namespace


def test_noneditable_replay_records_only_the_original_repository_source_closure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, installed = _installed_replay(tmp_path, monkeypatch)
    development = (
        repository / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev"
    )
    lra = repository / "packages/bijux-pollenomics-lra/src"
    oracle = repository / "packages/bijux-pollenomics-lra/tests/reference/lra_oracle"
    original = {
        path.relative_to(repository).as_posix()
        for path in (
            set(lra.rglob("*.py"))
            | set(oracle.rglob("*"))
            | set(lra.rglob("*.npz"))
            | set(lra.rglob("*.json"))
            | set((development / "ci/lra_reference").rglob("*.py"))
            | {development / "lra_validation/reference_replay.py"}
        )
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert not installed.is_relative_to(repository)
    assert set(module._replay_source_hashes(repository)) == original
    assert all(not name.startswith("/") for name in original)


@pytest.mark.parametrize(
    "relative",
    ["dispersal/loess.py", "resources/data/lsm_models.npz"],
)
def test_replay_refuses_repository_engine_different_from_imported_engine(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative: str
) -> None:
    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, _ = _installed_replay(tmp_path, monkeypatch)
    source = (
        repository
        / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra"
        / relative
    )
    source.write_bytes(source.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="engine source differs"):
        module._replay_source_hashes(repository)


@pytest.mark.parametrize(
    "changed", [None, "dispersal/loess.py", "resources/data/lsm_models.npz"]
)
def test_noneditable_engine_matches_repository_or_refuses_foreign_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str | None
) -> None:
    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    development_source = Path(module.__file__).resolve().parents[2]
    repository, _ = _installed_replay(tmp_path, monkeypatch)
    source = repository / "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra"
    site = tmp_path / "engine-site"
    engine = site / "bijux_pollenomics_lra"
    shutil.copytree(source, engine)
    (engine / "_build_version.py").write_text("# generated wheel version\n")
    if changed:
        target = engine / changed
        target.write_bytes(target.read_bytes() + b"\n")
    environment = dict(os.environ)
    environment["PYTHONDONTWRITEBYTECODE"] = "1"
    environment["PYTHONPATH"] = os.pathsep.join((str(site), str(development_source)))
    result = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "from pathlib import Path; import sys; "
                "from bijux_pollenomics_dev.lra_validation.reference_replay "
                "import _require_installed_engine_sources; "
                "_require_installed_engine_sources(Path(sys.argv[1]))"
            ),
            str(repository),
        ],
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    if changed is None:
        assert result.returncode == 0, result.stderr
    else:
        assert result.returncode != 0
        assert "engine source differs" in result.stderr


def test_replay_refuses_loaded_engine_module_from_another_package(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, _ = _installed_replay(tmp_path, monkeypatch)
    foreign = ModuleType("bijux_pollenomics_lra.foreign")
    foreign.__file__ = str(tmp_path / "foreign.py")
    monkeypatch.setitem(sys.modules, foreign.__name__, foreign)
    with pytest.raises(ValueError, match="outside package"):
        module._replay_source_hashes(repository)


def test_replay_refuses_cached_oracle_from_another_repository(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, _ = _installed_replay(tmp_path, monkeypatch)
    foreign = ModuleType("lra_oracle.foreign")
    foreign.__file__ = str(tmp_path / "foreign.py")
    monkeypatch.setitem(sys.modules, foreign.__name__, foreign)
    with pytest.raises(ValueError, match="oracle module is outside"):
        module._replay_source_hashes(repository)


@pytest.mark.parametrize(
    "changed", ["replay", "validator", "missing", "extra", "symlink"]
)
def test_noneditable_replay_source_mismatch_refuses_before_bundle_validation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, changed: str
) -> None:
    import hashlib
    import json

    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, installed = _installed_replay(tmp_path, monkeypatch)
    leaf = installed / "ci/lra_reference/evidence.py"
    if changed == "replay":
        (installed / "lra_validation/reference_replay.py").write_text(
            "# different replay\n"
        )
    elif changed == "validator":
        leaf.write_text("# different validator\n")
    elif changed == "missing":
        leaf.unlink()
    elif changed == "extra":
        (leaf.parent / "unexpected.py").write_text("# unexpected validator\n")
    else:
        leaf.unlink()
        leaf.symlink_to(
            repository
            / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/ci/lra_reference/evidence.py"
        )
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    certificate = json.dumps({"source_commit": "fixture", "lock_sha256": "fixture"})
    (bundle / "certificate.json").write_text(certificate)
    monkeypatch.setattr(
        module, "CERTIFICATE_SHA256", hashlib.sha256(certificate.encode()).hexdigest()
    )

    def forbidden_validation(*args: object, **kwargs: object) -> None:
        raise AssertionError("Changed replay sources reached bundle validation")

    monkeypatch.setattr(module, "validate_bundle", forbidden_validation)
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="Installed|symlink refused"):
        module.replay(repository, bundle, output)
    assert not output.exists()


def test_generated_bytecode_does_not_expand_replay_source_identity(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, installed = _installed_replay(tmp_path, monkeypatch)
    original = module._replay_source_hashes(repository)
    cache = installed / "ci/lra_reference/__pycache__"
    cache.mkdir(exist_ok=True)
    (cache / "runtime.py").write_text("# runtime-only cache\n")
    assert module._replay_source_hashes(repository) == original


def test_installed_validator_drift_during_replay_refuses_report_publication(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import importlib
    import json
    from types import ModuleType

    from bijux_pollenomics_dev.lra_validation import reference_replay as module

    repository, installed = _installed_replay(tmp_path, monkeypatch)
    bundle = tmp_path / "bundle"
    for directory in ("oracle", "source-domains"):
        (bundle / directory).mkdir(parents=True)
        (bundle / directory / "case_manifest.json").write_text("[]\n")
    (bundle / "oracle/oracle.R").write_text("")
    certificate = json.dumps({"source_commit": "fixture", "lock_sha256": "fixture"})
    (bundle / "certificate.json").write_text(certificate)
    monkeypatch.setattr(
        module, "CERTIFICATE_SHA256", hashlib.sha256(certificate.encode()).hexdigest()
    )
    monkeypatch.setattr(module, "validate_bundle", lambda *args, **kwargs: None)
    core = ModuleType("fixture_core")
    domains = ModuleType("fixture_domains")

    def changed_setup(output: Path) -> tuple[list[str], list[object]]:
        (installed / "ci/lra_reference/evidence.py").write_text(
            "# changed during replay\n"
        )
        return [], []

    monkeypatch.setattr(core, "build_cases", changed_setup, raising=False)
    monkeypatch.setattr(domains, "cases", list, raising=False)
    original_import = importlib.import_module

    def fixture_import(name: str, package: str | None = None) -> ModuleType:
        if name == "lra_oracle.cases":
            return core
        if name == "lra_oracle.run_source_domains":
            return domains
        return original_import(name, package)

    monkeypatch.setattr(importlib, "import_module", fixture_import)
    output = tmp_path / "output"
    with pytest.raises(ValueError, match="Installed R validator source differs"):
        module.replay(repository, bundle, output)
    assert not (output / "report.json").exists()
