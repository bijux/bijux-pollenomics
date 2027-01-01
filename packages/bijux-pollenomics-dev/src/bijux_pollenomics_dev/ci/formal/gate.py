"""Execute the same Lean build, audits and scientific consumers locally and in CI."""

from __future__ import annotations

import argparse
from collections.abc import Callable, Mapping
from concurrent.futures import FIRST_EXCEPTION, ThreadPoolExecutor, wait
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import tomllib
from xml.etree import ElementTree

from bijux_pollenomics_dev.ci.formal import dependency_graph, registry
from bijux_pollenomics_dev.ci.formal.axioms import check
from bijux_pollenomics_dev.ci.formal.consumer_shards import MAX_EXPERIMENTAL_WORKERS
from bijux_pollenomics_dev.ci.formal.registry import (
    AUDITS as AUDITS,
)
from bijux_pollenomics_dev.ci.formal.registry import (
    CHECKER_ENV as CHECKER_ENV,
)
from bijux_pollenomics_dev.ci.formal.registry import (
    CHECKERS as CHECKERS,
)
from bijux_pollenomics_dev.ci.formal.registry import (
    CONSUMER_ARGS as CONSUMER_ARGS,
)
from bijux_pollenomics_dev.ci.formal.registry import (
    REQUIRED_CHECKER_TESTS as REQUIRED_CHECKER_TESTS,
)
from bijux_pollenomics_dev.ci.formal.registry import (
    REQUIRED_CONSUMER_TESTS as REQUIRED_CONSUMER_TESTS,
)
from bijux_pollenomics_dev.ci.formal.registry import Audit as Audit
from bijux_pollenomics_dev.ci.formal.registry import Checker as Checker
from bijux_pollenomics_dev.ci.formal.registry import (
    validate_audits as validate_audits,
)
from bijux_pollenomics_dev.ci.formal.registry import (
    validate_checker_ownership as validate_checker_ownership,
)

ROOT = Path(__file__).resolve().parents[6]
PIN = "leanprover/lean4:v4.28.0"
LEAN_STRICT_FLAGS = ("-DwarningAsError=true", "-Dlinter.unusedVariables=true")
LEAN_BATCH_WORKERS = 2
_REGISTRY_MODULES = {
    "__init__.py": registry,
    "audits.py": registry.audits,
    "checkers.py": registry.checkers,
    "consumers.py": registry.consumers,
}
_REGISTRY_DIRECTORY = Path(__file__).with_name("registry")
_LOADED_REGISTRY_SHA256 = {
    name: hashlib.sha256((_REGISTRY_DIRECTORY / name).read_bytes()).hexdigest()
    for name in _REGISTRY_MODULES
}


def validate_build_sources(formal: Path, build: Path) -> None:
    """Reject stale, missing or extra proof source files in the build root."""

    def sources(root: Path) -> dict[str, bytes]:
        domains = (root / "Pollenomics", root / "Tests")
        if any(p.is_symlink() or not p.is_dir() for p in domains):
            raise ValueError("Formal source contains a missing or linked domain")
        paths = list(root.glob("*.lean"))
        for domain in domains:
            paths.extend(domain.rglob("*.lean"))
        paths.extend(
            root / name
            for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json")
        )
        if any(not p.is_file() or p.is_symlink() for p in paths):
            raise ValueError("Formal source contains a missing or linked file")
        return {p.relative_to(root).as_posix(): p.read_bytes() for p in paths}

    if sources(formal) != sources(build):
        raise ValueError("Formal build source differs from current source")


def validate_module_reachability(build: Path) -> None:
    """Require each authored library module to belong to a default build root."""
    lake = tomllib.loads((build / "lakefile.toml").read_text())
    defaults = lake["defaultTargets"]
    if "Pollenomics" not in defaults:
        raise ValueError("Formal library must be a default build target")
    executables = lake["lean_exe"]
    if any(item["name"] not in defaults for item in executables):
        raise ValueError("Formal checker must be a default build target")
    expected = {Path("Pollenomics.lean")}
    expected.update(
        path.relative_to(build) for path in (build / "Pollenomics").rglob("*.lean")
    )
    pending = [Path("Pollenomics.lean")]
    pending.extend(
        Path(item["root"].replace(".", "/") + ".lean") for item in executables
    )
    reached: set[Path] = set()
    lib = (build / ".lake/build/lib/lean").resolve()
    while pending:
        source = pending.pop()
        if source in reached:
            continue
        if source not in expected:
            raise ValueError(f"Formal build root has no owned source: {source}")
        if not (lib / source.with_suffix(".olean")).is_file():
            raise ValueError(f"Formal module object is missing: {source}")
        reached.add(source)
        result = subprocess.run(
            ["lake", "env", "lean", "--deps", source.as_posix()],
            cwd=build,
            check=True,
            capture_output=True,
            text=True,
        )
        for line in result.stdout.splitlines():
            dependency = Path(line)
            if not dependency.is_absolute():
                raise ValueError("Invalid Lean dependency output")
            dependency = dependency.resolve()
            if dependency.is_relative_to(lib) and dependency.suffix == ".olean":
                if not dependency.is_file():
                    raise ValueError(
                        f"Formal dependency object is missing: {dependency}"
                    )
                relative = dependency.relative_to(lib).with_suffix(".lean")
                if relative.parts[0] == "Pollenomics" or relative == Path(
                    "Pollenomics.lean"
                ):
                    if relative not in expected:
                        raise ValueError(
                            f"Formal import has no owned source: {relative}"
                        )
                    pending.append(relative)
    if expected != reached:
        missing = ", ".join(sorted(path.as_posix() for path in expected - reached))
        raise ValueError(f"Formal modules are outside default build roots: {missing}")


def _digest_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _tree_digest(root: Path) -> str:
    if not root.is_dir() or root.is_symlink():
        raise ValueError("Formal build receipt requires a real build tree")
    digest = hashlib.sha256()
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Formal build tree contains a link")
        if path.is_file():
            name = path.relative_to(root).as_posix().encode()
            digest.update(len(name).to_bytes(8, "big"))
            digest.update(name)
            digest.update(bytes.fromhex(_digest_file(path)))
    return digest.hexdigest()


def _shared_runtime_name() -> str:
    name = {"linux": "libleanshared.so", "darwin": "libleanshared.dylib"}.get(
        sys.platform
    )
    if name is None:
        raise ValueError("Formal checker runtime is unsupported on this platform")
    return name


def toolchain_identity(build: Path) -> dict[str, object]:
    """Identify the tools Lake selects in the pinned workspace, including proxies."""
    if (build / "lean-toolchain").read_text().strip() != PIN:
        raise ValueError("Lean toolchain pin differs")
    probe = (
        "import json, os, shutil; "
        "print(json.dumps({'sysroot': os.environ.get('LEAN_SYSROOT'), "
        "'executables': {n: shutil.which(n) for n in "
        "('lean', 'lake', 'leanchecker')}}))"
    )
    selected = json.loads(
        subprocess.run(
            ["lake", "env", sys.executable, "-c", probe],
            cwd=build,
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    )
    root = Path(selected["sysroot"]).resolve()
    executables = {}
    for name, value in selected["executables"].items():
        if value is None:
            raise FileNotFoundError(f"Missing toolchain executable: {name}")
        executable = Path(value).resolve()
        if executable != root / "bin" / name or not executable.is_file():
            raise ValueError(f"Unexpected toolchain executable: {name}")
        executables[name] = {
            "path": str(executable),
            "sha256": _digest_file(executable),
        }
    version = subprocess.run(
        ["lake", "env", "lean", "--version"],
        cwd=build,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    if not version.startswith("Lean (version 4.28.0,"):
        raise ValueError("Lean executable does not match the pinned version")
    runtime = root / "lib/lean" / _shared_runtime_name()
    if runtime.is_symlink() or not runtime.is_file() or runtime.stat().st_nlink != 1:
        raise ValueError("Lean shared runtime is missing or linked")
    return {
        "version": version,
        "executables": executables,
        "shared_runtime": {"path": str(runtime), "sha256": _digest_file(runtime)},
    }


def _install_shared_runtime(build: Path, toolchain: dict[str, object]) -> None:
    """Copy the selected runtime into the receipt-bound checker workspace."""
    selected = toolchain.get("shared_runtime")
    if type(selected) is not dict or set(selected) != {"path", "sha256"}:
        raise ValueError("Lean shared runtime identity is invalid")
    source = Path(selected["path"])
    if (
        source.is_symlink()
        or not source.is_file()
        or source.stat().st_nlink != 1
        or _digest_file(source) != selected["sha256"]
    ):
        raise ValueError("Lean shared runtime changed before installation")
    _validate_lake_tree(build)
    destination = build / ".lake/build/lib/lean" / _shared_runtime_name()
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    if _digest_file(destination) != selected["sha256"]:
        raise ValueError("Lean shared runtime copy differs from the toolchain")


def restore_transferred_runtime(
    formal: Path, build: Path, audit_manifest: Path | None = None
) -> None:
    """Reconstruct the omitted runtime, then validate the complete transfer."""
    receipt = _receipt_path(build, ".formal-gate-build.json")
    try:
        original = json.loads(receipt.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Transferred build receipt is missing or invalid") from error
    selected = toolchain_identity(build)
    if type(original) is not dict or original.get("toolchain") != selected:
        raise ValueError(
            "Transferred build toolchain differs from the selected toolchain"
        )
    _validate_lake_tree(build)
    runtime = build / ".lake/build/lib/lean" / _shared_runtime_name()
    if runtime.is_symlink() or runtime.exists():
        raise ValueError("Transferred bundle must omit the shared runtime")
    _install_shared_runtime(build, selected)
    if audit_manifest is None:
        validate_build_receipt(formal, build)
    else:
        from .audit_bundle import _run_identity, validate_subset

        if audit_manifest.is_symlink() or not audit_manifest.is_file():
            raise ValueError("Transferred audit manifest must be a regular file")
        manifest = audit_manifest.read_bytes()
        head, run = _run_identity()
        validate_subset(formal, build, manifest, head=head, run=run)
        if audit_manifest.read_bytes() != manifest:
            raise ValueError("Transferred audit manifest changed")


def _validate_lake_tree(build: Path) -> None:
    """Refuse linked or special Lake-owned paths before invoking Lake."""
    lake = build / ".lake"
    if lake.is_symlink() or (lake.exists() and not lake.is_dir()):
        raise ValueError("Formal Lake tree contains a link or invalid entry")
    if not lake.exists():
        return
    for item in lake.rglob("*"):
        if item.is_symlink() or not (item.is_file() or item.is_dir()):
            raise ValueError("Formal Lake tree contains a link or invalid entry")
        if item.is_file() and item.stat().st_nlink != 1:
            raise ValueError("Formal Lake tree contains a hard link")


def _receipt(formal: Path, build: Path) -> dict[str, object]:
    validate_build_sources(formal, build)
    _validate_lake_tree(build)
    if _REGISTRY_DIRECTORY.is_symlink() or {
        path.relative_to(_REGISTRY_DIRECTORY).as_posix()
        for path in _REGISTRY_DIRECTORY.rglob("*.py")
    } != set(_REGISTRY_MODULES):
        raise ValueError("Formal registry source inventory differs")
    registry_digests = {}
    for name, module in _REGISTRY_MODULES.items():
        path = _REGISTRY_DIRECTORY / name
        source = getattr(module, "__file__", None)
        if (
            path.is_symlink()
            or not isinstance(source, str)
            or Path(source).resolve() != path.resolve()
        ):
            raise ValueError("Formal registry is loaded from another checkout")
        digest = _digest_file(path)
        if digest != _LOADED_REGISTRY_SHA256[name]:
            raise ValueError("Formal registry changed after it was loaded")
        registry_digests[name] = digest
    return {
        "source": _tree_digest(formal / "Pollenomics"),
        "audits": _tree_digest(formal / "Tests"),
        "build": _tree_digest(build / ".lake/build"),
        "toolchain": toolchain_identity(build),
        "runner": _digest_file(Path(__file__)),
        "registry_policy": registry_digests,
        "axiom_policy": _digest_file(Path(__file__).with_name("axioms.py")),
        "dependency_policy": _digest_file(
            Path(__file__).with_name("dependency_graph.py")
        ),
        "validator_test": _digest_file(
            ROOT / "packages/bijux-pollenomics-dev/tests/ci/formal/test_axioms.py"
        ),
        "lakefile": _digest_file(formal / "lakefile.toml"),
        "manifest": _digest_file(formal / "lake-manifest.json"),
        "pin": _digest_file(formal / "lean-toolchain"),
        "entry": _digest_file(formal / "Pollenomics.lean"),
    }


def _receipt_path(build: Path, name: str) -> Path:
    receipt = build / name
    if receipt.is_symlink() or (
        receipt.exists() and (not receipt.is_file() or receipt.stat().st_nlink != 1)
    ):
        raise ValueError("Formal gate receipt cannot be linked or invalid")
    return receipt


def invalidate_audit_receipt(build: Path) -> None:
    """Mark the audit as incomplete before executing it."""
    _receipt_path(build, ".formal-gate-audits.json").write_text(
        '{"status":"running"}', encoding="utf-8"
    )


def run_audit_stage(
    build: Path, *, receipt_validator: Callable[[Path, Path], None] | None = None
) -> None:
    """Invalidate earlier success, test the validator, then run all audits."""
    invalidate_audit_receipt(build)
    if receipt_validator is None:
        run_lint(ROOT / "formal", build, False)
    else:
        run_lint(ROOT / "formal", build, False, receipt_validator=receipt_validator)
    run_axiom_stage(build, receipt_validator=receipt_validator)


def run_axiom_stage(
    build: Path,
    *,
    receipt_validator: Callable[[Path, Path], None] | None = None,
    candidate: bool = False,
    shard: int | None = None,
) -> None:
    """Check the validator and named axioms before recording their result."""
    invalidate_audit_receipt(build)
    if shard is not None and not candidate:
        raise ValueError("A partial axiom audit cannot publish a complete receipt")
    if candidate:
        _receipt_path(build, ".formal-gate-axioms.json").write_text(
            '{"status":"running"}', encoding="utf-8"
        )
    subprocess.run(
        [
            sys.executable,
            str(ROOT / "packages/bijux-pollenomics-dev/tests/ci/formal/test_axioms.py"),
        ],
        check=True,
    )
    if candidate:
        run_audits(
            ROOT / "formal",
            build,
            receipt_validator=receipt_validator,
            candidate=True,
            shard=shard,
        )
    elif receipt_validator is None:
        run_audits(ROOT / "formal", build)
    else:
        run_audits(ROOT / "formal", build, receipt_validator=receipt_validator)


def validate_lean_style(sources: tuple[Path, ...]) -> None:
    """Reject whitespace that obscures the governed Lean sources."""
    for source in sources:
        content = source.read_bytes()
        if (
            not content.endswith(b"\n")
            or b"\r" in content
            or any(
                b"\t" in line[: len(line) - len(line.lstrip(b" \t"))]
                or line.rstrip(b" \t") != line
                for line in content.splitlines()
            )
        ):
            raise ValueError(f"Lean source whitespace is invalid: {source}")


def _run_lean_batch(
    build: Path,
    sources: tuple[str, ...],
    flags: tuple[str, ...],
    consume: Callable[[str, subprocess.CompletedProcess[str]], None],
) -> None:
    """Run independent read-only Lean commands with a bounded process count."""

    def elaborate(source: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            ["lake", "env", "lean", *flags, source],
            cwd=build,
            capture_output=True,
            text=True,
            check=True,
        )

    # Keep only one bounded window in flight. A failed later command must not
    # permit additional work to start while an earlier command is still running.
    # Running subprocesses are allowed to finish before the executor exits.
    with ThreadPoolExecutor(max_workers=LEAN_BATCH_WORKERS) as executor:
        for offset in range(0, len(sources), LEAN_BATCH_WORKERS):
            selected = sources[offset : offset + LEAN_BATCH_WORKERS]
            futures = [executor.submit(elaborate, source) for source in selected]
            try:
                done, _pending = wait(futures, return_when=FIRST_EXCEPTION)
                for future in futures:
                    if future in done and future.exception() is not None:
                        future.result()
                for source, future in zip(selected, futures, strict=True):
                    consume(source, future.result())
            except BaseException as error:
                for future in futures:
                    future.cancel()
                if isinstance(error, subprocess.CalledProcessError):
                    if error.stdout:
                        print(error.stdout, end="", flush=True)
                    if error.stderr:
                        print(error.stderr, file=sys.stderr, end="", flush=True)
                raise


def validate_proof_imports(build: Path, sources: tuple[Path, ...]) -> None:
    """Reject transitive owned proof dependencies on command entry points."""
    selected = tuple(
        source.relative_to(build).as_posix()
        for source in sources
        if source.relative_to(build).parts[0] != "Tests"
        and not dependency_graph.is_command_source(source.relative_to(build).as_posix())
    )
    proof_sources = set(selected)
    graph: dict[str, list[str]] = {}

    def collect(source: str, result: subprocess.CompletedProcess[str]) -> None:
        graph[source] = dependency_graph.owned_dependencies(
            build, proof_sources, source, result.stdout
        )

    _run_lean_batch(build, selected, ("--deps",), collect)
    dependency_graph.validate_proof_graph(graph)


def run_lint(
    formal: Path,
    build: Path,
    include_audits: bool = True,
    *,
    receipt_validator: Callable[[Path, Path], None] | None = None,
    shard: int | None = None,
) -> None:
    """Strictly elaborate authored sources against the verified build."""
    validator = receipt_validator or validate_build_receipt
    validator(formal, build)
    sources = tuple(sorted(build.glob("*.lean"))) + tuple(
        sorted(
            path
            for domain in ("Pollenomics", "Tests")
            for path in (build / domain).rglob("*.lean")
        )
    )
    validate_lean_style(sources)
    validate_proof_imports(build, sources)
    with tempfile.TemporaryDirectory(prefix="lean-lint-control-", dir=build) as name:
        fixture = Path(name) / "unused-variable.lean"
        fixture.write_text("def ignored (unused : Nat) : Nat := 0\n")
        control = subprocess.run(
            ["lake", "env", "lean", *LEAN_STRICT_FLAGS, str(fixture)],
            cwd=build,
            capture_output=True,
            text=True,
            check=False,
        )
        if control.returncode == 0 or "unused variable" not in (
            control.stdout + control.stderr
        ):
            raise ValueError("Lean warning-as-error control did not fail as expected")
    audit_paths = {item.path for item in AUDITS}
    selected = tuple(
        source.relative_to(build).as_posix()
        for source in sources
        if include_audits or source.relative_to(build).as_posix() not in audit_paths
    )

    if shard is not None:
        if include_audits:
            raise ValueError(
                "Sharded source lint requires the named audits to be separate"
            )
        from .audit_shards import SHARD_COUNT, partition

        selected = partition(selected, shard, SHARD_COUNT)

    def emit(_source: str, result: subprocess.CompletedProcess[str]) -> None:
        print(result.stdout, end="", flush=True)
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="", flush=True)

    _run_lean_batch(build, selected, LEAN_STRICT_FLAGS, emit)
    validator(formal, build)


def record_build_receipt(
    formal: Path, build: Path, *, expected_toolchain: dict[str, object] | None = None
) -> None:
    """Record the exact local build immediately after kernel rechecking."""
    receipt = _receipt_path(build, ".formal-gate-build.json")
    details = _receipt(formal, build)
    if expected_toolchain is not None and details["toolchain"] != expected_toolchain:
        raise ValueError("Lean toolchain changed before the build receipt")
    receipt.write_text(json.dumps(details, sort_keys=True), encoding="utf-8")


def validate_build_receipt(formal: Path, build: Path) -> None:
    """Require the current proof build to match its verified receipt."""
    receipt = _receipt_path(build, ".formal-gate-build.json")
    try:
        previous = json.loads(receipt.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Formal build receipt is missing or invalid") from error
    if previous != _receipt(formal, build):
        raise ValueError("Formal build receipt differs from current build")


def validate_audit_receipt(formal: Path, build: Path) -> None:
    """Require successful audits for the current verified build."""
    validate_build_receipt(formal, build)
    receipt = _receipt_path(build, ".formal-gate-audits.json")
    try:
        audit = json.loads(receipt.read_text())
    except (OSError, ValueError) as error:
        raise ValueError("Formal audit receipt is missing or invalid") from error
    if audit != {
        "build_receipt": _digest_file(build / ".formal-gate-build.json"),
        "status": "passed",
    }:
        raise ValueError("Formal audit receipt does not match the verified build")


def _owned_root(candidate: Path) -> Path:
    artifacts = ROOT / "artifacts"
    if artifacts.is_symlink() or candidate.is_symlink():
        raise ValueError("Formal gate root cannot be a symlink")
    root = candidate.resolve()
    if root.parent != artifacts.resolve() or not root.is_dir():
        raise ValueError("Formal gate root must be a direct artifact directory")
    marker = root / ".formal-gate-owned"
    if marker.is_symlink() or not marker.is_file() or marker.read_text() != str(ROOT):
        raise ValueError("Formal gate root lacks its ownership marker")
    return root


def _prepare(candidate: Path, *, exists: bool = False) -> Path:
    artifacts = ROOT / "artifacts"
    artifacts.mkdir(exist_ok=True)
    if (
        artifacts.is_symlink()
        or candidate.is_symlink()
        or candidate.resolve().parent != artifacts.resolve()
    ):
        raise ValueError("Formal gate root must be a direct artifact directory")
    if not exists:
        candidate.mkdir()
    elif any(candidate.iterdir()):
        raise ValueError("Formal gate root must start empty")
    shutil.copytree(
        ROOT / "formal",
        candidate,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".lake"),
    )
    (candidate / ".formal-gate-owned").write_text(str(ROOT), encoding="utf-8")
    return _owned_root(candidate)


def run_build(build: Path) -> None:
    """Build and independently check the exact pinned proof workspace."""
    validate_build_sources(ROOT / "formal", build)
    if (build / "lean-toolchain").read_text().strip() != PIN:
        raise ValueError("Lean toolchain pin differs")
    _validate_lake_tree(build)
    for name in (".formal-gate-build.json", ".formal-gate-audits.json"):
        _receipt_path(build, name).write_text('{"status":"running"}', encoding="utf-8")
    selected_toolchain = toolchain_identity(build)
    subprocess.run(["lake", "build"], cwd=build, check=True)
    # Both checks read the completed build. Neither can publish a receipt alone.
    with ThreadPoolExecutor(max_workers=2) as executor:
        reachability = executor.submit(validate_module_reachability, build)
        kernel = executor.submit(
            subprocess.run, ["lake", "env", "leanchecker"], cwd=build, check=True
        )
        reachability.result()
        kernel.result()
    if toolchain_identity(build) != selected_toolchain:
        raise ValueError("Lean toolchain changed during build")
    _install_shared_runtime(build, selected_toolchain)
    record_build_receipt(ROOT / "formal", build, expected_toolchain=selected_toolchain)


def run_audits(
    formal: Path,
    build: Path,
    *,
    receipt_validator: Callable[[Path, Path], None] | None = None,
    candidate: bool = False,
    shard: int | None = None,
) -> None:
    """Elaborate intended statements and reject unexpected axioms."""
    invalidate_audit_receipt(build)
    if candidate:
        _receipt_path(build, ".formal-gate-axioms.json").write_text(
            '{"status":"running"}', encoding="utf-8"
        )
    validator = receipt_validator or validate_build_receipt
    validator(formal, build)
    validate_audits(formal, AUDITS)
    validate_audits(build, AUDITS)
    logs = Path(tempfile.mkdtemp(prefix="axiom-audits-", dir=build))
    print(f"Formal audit logs: {logs}", flush=True)
    selected_audits: tuple[Audit, ...] = AUDITS
    if shard is not None:
        if not candidate:
            raise ValueError("A partial axiom audit cannot publish a complete receipt")
        from .audit_shards import SHARD_COUNT, axiom_keys, partition

        keys = axiom_keys(tuple((item.path, item.theorem, item.log) for item in AUDITS))
        chosen = set(partition(keys, shard, SHARD_COUNT))
        selected_audits = tuple(
            item for item, key in zip(AUDITS, keys, strict=True) if key in chosen
        )
    audits = {item.path: item for item in selected_audits}

    def validate(source: str, result: subprocess.CompletedProcess[str]) -> None:
        item = audits[source]
        print(result.stdout, end="", flush=True)
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="", flush=True)
        check(result.stdout, item.theorem)
        (logs / item.log).write_text(result.stdout, encoding="utf-8")

    _run_lean_batch(
        build, tuple(item.path for item in selected_audits), LEAN_STRICT_FLAGS, validate
    )
    for relative in (
        "Pollenomics/Data/Pairing.lean",
        "Tests/Data/PairingAudit.lean",
        ".lake/build/bin/pairing-checker",
    ):
        digest = hashlib.sha256()
        with (build / relative).open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(block)
        print(f"{digest.hexdigest()}  {relative}")
    validator(formal, build)
    receipt_name = (
        ".formal-gate-axioms.json" if candidate else ".formal-gate-audits.json"
    )
    if shard is None:
        _receipt_path(build, receipt_name).write_text(
            json.dumps(
                {
                    "build_receipt": _digest_file(build / ".formal-gate-build.json"),
                    "status": "passed",
                },
                sort_keys=True,
            ),
            encoding="utf-8",
        )
    else:
        from .audit_bundle import _run_identity
        from .audit_shards import SHARD_COUNT, axiom_keys
        from .audit_shards import candidate as shard_candidate

        head, run = _run_identity()
        keys = axiom_keys(tuple((item.path, item.theorem, item.log) for item in AUDITS))
        data = shard_candidate(
            (build / ".formal-gate-build.json").read_bytes(),
            keys,
            shard,
            SHARD_COUNT,
            kind="axioms",
            head=head,
            run=run,
        )
        _receipt_path(build, receipt_name).write_bytes(data)


def validate_checker_results(
    report: Path, required: tuple[tuple[str, str], ...]
) -> None:
    """Require every named compiled-checker test to have passed, not skipped."""
    try:
        cases = list(ElementTree.parse(report).iter("testcase"))
    except (OSError, ElementTree.ParseError) as error:
        raise ValueError("Formal checker test report is missing or invalid") from error
    for module, name in required:
        matches = [
            case
            for case in cases
            if case.get("classname") == module and case.get("name") == name
        ]
        if len(matches) != 1 or any(
            matches[0].find(kind) is not None
            for kind in ("skipped", "failure", "error")
        ):
            raise ValueError(f"Required checker test did not pass: {module}::{name}")


def validate_checker_loader_environment(
    build: Path, environment: Mapping[str, str]
) -> None:
    """Refuse loader overrides that could replace the receipt-bound runtime."""
    selected = "DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"
    if environment.get(selected) != str(build / ".lake/build/lib/lean") or any(
        key.startswith(("LD_", "DYLD_")) and key != selected for key in environment
    ):
        raise ValueError("Checker loader environment differs from the verified build")


def prepare_consumer_environment(
    build: Path, *, environment_root: Path | None = None
) -> dict[str, str]:
    """Validate the audited build and prepare the owned frozen consumer environment."""
    validate_checker_ownership(ROOT, CHECKERS, CONSUMER_ARGS)
    validate_audit_receipt(ROOT / "formal", build)
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("PYTEST_", "LD_", "DYLD_"))
    }
    runtime_path = str(build / ".lake/build/lib/lean")
    env["DYLD_LIBRARY_PATH" if sys.platform == "darwin" else "LD_LIBRARY_PATH"] = (
        runtime_path
    )
    validate_checker_loader_environment(build, env)
    env["BIJUX_BOKESJON_REPOSITORY"] = str(ROOT)
    env["BIJUX_LRA_REQUIRE_HOSTED_WIDE"] = (
        "1" if os.environ.get("GITHUB_ACTIONS") == "true" else "0"
    )
    env["PYTHONPATH"] = str(ROOT / "packages/bijux-pollenomics-dev/src")
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    for key, binary in CHECKER_ENV.items():
        executable = build / ".lake/build/bin" / binary
        if not executable.is_file() or not os.access(executable, os.X_OK):
            raise ValueError(f"Missing executable checker: {binary}")
        env[key] = str(executable)
    for key in (
        "BIJUX_LRA_REQUIRE_REGIONAL_CORRECTION",
        "BIJUX_LRA_REQUIRE_THREE_TAXON",
        "BIJUX_LRA_REQUIRE_PPE_BOX",
        "BIJUX_LRA_REQUIRE_RESAMPLING",
    ):
        env[key] = "1"
    environment = build if environment_root is None else environment_root
    if environment != build:
        if environment.is_symlink() or environment.parent != build:
            raise ValueError("Formal consumer environment must be owned by the build")
        environment.mkdir(exist_ok=True)
    for name in ("python", "uv-cache"):
        destination = environment / name
        if destination.is_symlink() or (
            destination.exists() and not destination.is_dir()
        ):
            raise ValueError(
                "Formal consumer environment or cache is linked or invalid"
            )
    env["UV_PROJECT_ENVIRONMENT"] = str(environment / "python")
    env["UV_CACHE_DIR"] = str(environment / "uv-cache")
    subprocess.run(
        [
            "uv",
            "sync",
            "--frozen",
            "--package",
            "bijux-pollenomics-lra",
            "--extra",
            "dev",
            "--no-default-groups",
            "--python",
            "3.11",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    subprocess.run(
        [
            "uv",
            "sync",
            "--frozen",
            "--package",
            "bijux-pollenomics-dev",
            "--no-default-groups",
            "--inexact",
            "--python",
            "3.11",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    return env


def run_consumers(build: Path) -> None:
    """Run the existing scientific consumer selection with same-build checkers."""
    env = prepare_consumer_environment(build)
    pytest_root = Path(tempfile.mkdtemp(prefix="consumer-tests-", dir=build))
    report = pytest_root / "checker-results.xml"
    subprocess.run(
        [
            "uv",
            "run",
            "--python",
            "3.11",
            "--no-sync",
            "python",
            "-m",
            "pytest",
            "--durations=20",
            *CONSUMER_ARGS,
            f"--rootdir={ROOT}",
            "packages/bijux-pollenomics-dev/tests/ci/formal/test_gate_owner.py",
            "packages/bijux-pollenomics-dev/tests/ci/formal/test_toolchain_identity.py",
            f"--basetemp={pytest_root / 'scratch'}",
            f"--junitxml={report}",
        ],
        cwd=ROOT,
        env=env,
        check=True,
    )
    validate_checker_results(report, REQUIRED_CONSUMER_TESTS)
    validate_audit_receipt(ROOT / "formal", build)


def main() -> None:
    """Run the requested formal verification stage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "stage",
        choices=(
            "prepare",
            "build",
            "lint",
            "audits",
            "audits-transferred",
            "lint-transferred",
            "axioms-transferred",
            "lint-shard-transferred",
            "axioms-shard-transferred",
            "restore-transferred-runtime",
            "consumers",
            "consumers-sharded",
            "consumer-distributed",
            "consumer-reference",
            "check",
        ),
    )
    parser.add_argument("--build-root", type=Path)
    parser.add_argument(
        "--workers", type=int, choices=range(2, MAX_EXPERIMENTAL_WORKERS + 1)
    )
    parser.add_argument("--shard", type=int)
    parser.add_argument("--shard-count", type=int)
    parser.add_argument("--audit-manifest", type=Path)
    args = parser.parse_args()
    if args.workers is not None and args.stage != "consumers-sharded":
        parser.error("--workers applies only to experimental sharded consumers")
    if args.stage == "consumer-distributed":
        if args.shard is None or args.shard_count is None:
            parser.error("consumer-distributed requires --shard and --shard-count")
    elif args.stage in ("lint-shard-transferred", "axioms-shard-transferred"):
        if args.shard is None or args.shard_count != 2 or not 0 <= args.shard < 2:
            parser.error(
                "formal audit shards require --shard 0 or 1 and --shard-count 2"
            )
    elif args.stage == "consumer-reference":
        if args.shard is not None or args.shard_count is None:
            parser.error("consumer-reference requires only --shard-count")
    elif args.shard is not None or args.shard_count is not None:
        parser.error(
            "shard arguments apply only to distributed consumers or their reference"
        )
    if (
        args.stage
        in (
            "audits-transferred",
            "lint-transferred",
            "axioms-transferred",
            "lint-shard-transferred",
            "axioms-shard-transferred",
        )
        and args.audit_manifest is None
    ):
        parser.error("transferred verification requires --audit-manifest")
    if args.audit_manifest is not None and args.stage not in (
        "audits-transferred",
        "lint-transferred",
        "axioms-transferred",
        "lint-shard-transferred",
        "axioms-shard-transferred",
        "restore-transferred-runtime",
    ):
        parser.error("--audit-manifest applies only to transferred audit inputs")
    if args.stage == "prepare":
        if args.build_root is None:
            raise ValueError("Prepare requires an explicit new build root")
        _prepare(args.build_root)
        return
    if args.stage == "check" and args.build_root is None:
        artifacts = ROOT / "artifacts"
        if artifacts.is_symlink():
            raise ValueError("Formal artifact root cannot be a link")
        artifacts.mkdir(exist_ok=True)
        build = _prepare(
            Path(tempfile.mkdtemp(prefix="formal-gate-", dir=artifacts)), exists=True
        )
    else:
        if args.build_root is None:
            raise ValueError("Stage requires an explicit build root")
        build = _owned_root(args.build_root)
    print(f"Formal gate build root: {build}", flush=True)
    lock = build / ".formal-gate.lock"
    if lock.is_symlink() or (
        lock.exists() and (not lock.is_file() or lock.stat().st_nlink != 1)
    ):
        raise ValueError("Formal gate lock cannot be linked or invalid")
    with lock.open("a") as lease:
        fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if args.stage in ("check", "build"):
            run_build(build)
        if args.stage == "lint":
            run_lint(ROOT / "formal", build)
        if args.stage in ("check", "audits"):
            run_audit_stage(build)
        if args.stage == "restore-transferred-runtime":
            restore_transferred_runtime(ROOT / "formal", build, args.audit_manifest)
        if args.stage in (
            "audits-transferred",
            "lint-transferred",
            "axioms-transferred",
            "lint-shard-transferred",
            "axioms-shard-transferred",
        ):
            from .audit_bundle import _run_identity, validate_subset

            if args.audit_manifest is None:
                raise ValueError("Transferred audit manifest is missing")
            manifest_path = args.audit_manifest
            if manifest_path.is_symlink() or not manifest_path.is_file():
                raise ValueError("Transferred audit manifest must be a regular file")
            manifest = manifest_path.read_bytes()
            head, run = _run_identity()

            def validate_transferred(formal: Path, candidate: Path) -> None:
                if manifest_path.read_bytes() != manifest:
                    raise ValueError("Transferred audit manifest changed")
                validate_subset(formal, candidate, manifest, head=head, run=run)

            if args.stage == "lint-transferred":
                invalidate_audit_receipt(build)
                run_lint(
                    ROOT / "formal",
                    build,
                    False,
                    receipt_validator=validate_transferred,
                )
            elif args.stage == "lint-shard-transferred":
                from .audit_shards import SHARD_COUNT, source_keys
                from .audit_shards import candidate as shard_candidate

                if args.shard is None:
                    raise ValueError("Source audit shard is missing")
                receipt = _receipt_path(build, ".formal-gate-lint.json")
                receipt.write_text('{"status":"running"}', encoding="utf-8")
                invalidate_audit_receipt(build)
                run_lint(
                    ROOT / "formal",
                    build,
                    False,
                    receipt_validator=validate_transferred,
                    shard=args.shard,
                )
                keys = source_keys(build, tuple(item.path for item in AUDITS))
                if _run_identity() != (head, run):
                    raise ValueError("Source audit checkout identity changed")
                receipt.write_bytes(
                    shard_candidate(
                        (build / ".formal-gate-build.json").read_bytes(),
                        keys,
                        args.shard,
                        SHARD_COUNT,
                        kind="sources",
                        head=head,
                        run=run,
                    )
                )
            elif args.stage in ("axioms-transferred", "axioms-shard-transferred"):
                run_axiom_stage(
                    build,
                    receipt_validator=validate_transferred,
                    candidate=True,
                    shard=args.shard
                    if args.stage == "axioms-shard-transferred"
                    else None,
                )
            else:
                run_audit_stage(build, receipt_validator=validate_transferred)
        if args.stage in ("check", "consumers"):
            run_consumers(build)
        if args.stage == "consumers-sharded":
            from .consumer_execution import run_sharded_consumers

            print("Running isolated formal consumer workers.", flush=True)
            if args.workers is None:
                run_sharded_consumers(build)
            else:
                run_sharded_consumers(build, worker_count=args.workers)
        if args.stage == "consumer-reference":
            from .consumer_execution import run_reference_plan

            if args.shard_count is None:
                raise ValueError("Reference shard count is missing")
            print("Collecting the audited full-checkout reference plan.", flush=True)
            run_reference_plan(build, count=args.shard_count)
        if args.stage == "consumer-distributed":
            from .consumer_execution import run_distributed_consumer

            if args.shard is None or args.shard_count is None:
                raise ValueError("Distributed shard identity is missing")
            print(
                "Running one audited consumer shard; aggregate validation is required.",
                flush=True,
            )
            run_distributed_consumer(build, shard=args.shard, count=args.shard_count)


if __name__ == "__main__":
    main()
