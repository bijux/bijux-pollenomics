"""Issue and verify a bounded Bökesjön point-age dependency receipt."""

from __future__ import annotations

import argparse
import hashlib
import inspect
import json
import os
from pathlib import Path
import subprocess
import sys
from typing import Any

from . import gate

PREFIX = Path("packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev")
PILOT = PREFIX / "source_completion/pollen_reconstruction/bokesjon_pilot"
SOURCE = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json")
PROTOCOL = Path("reports/science/pollen-reconstruction/bokesjon-pilot/protocol.json")
ENTRY = Path("Pollenomics/Commands/Time/AgeWindow.lean")
TRUST = (
    "The Python and Lean toolchains, standard libraries, operating system, "
    "dynamic libraries, decoding and source provenance remain trusted. "
    "Other Python modules, third-party packages, environment variables and "
    "unlisted filesystem or network dependencies are not captured. "
    "This receipt is a bounded change detector, not proof of authenticity, "
    "atomic capture, compiler correctness or ecological validity."
)


def _file(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(
            f"Required certificate dependency is missing or linked: {path}"
        )
    return gate._digest_file(path)


def _proof_closure(formal: Path, build: Path) -> dict[str, str]:
    """Use Lean's direct dependency output recursively for owned modules."""
    lib = (build / ".lake/build/lib/lean").resolve()
    pending = [ENTRY]
    found: dict[str, str] = {}
    while pending:
        relative = pending.pop()
        if relative.as_posix() in found:
            continue
        source = formal / relative
        build_source = build / relative
        digest = _file(source)
        if _file(build_source) != digest:
            raise ValueError(f"Proof source differs from build: {relative}")
        obj = lib / relative.with_suffix(".olean")
        found[relative.as_posix()] = digest
        found[relative.with_suffix(".olean").as_posix()] = _file(obj)
        result = subprocess.run(
            ["lake", "env", "lean", "--deps", relative.as_posix()],
            cwd=build,
            capture_output=True,
            text=True,
            check=True,
        )
        lines = result.stdout.splitlines()
        if not lines:
            raise ValueError(f"Lean dependency output is empty: {relative}")
        for line in lines:
            dependency = Path(line)
            if not dependency.is_absolute():
                raise ValueError("Lean dependency is not absolute")
            dependency = dependency.resolve()
            if dependency.is_relative_to(lib) and dependency.suffix == ".olean":
                child = dependency.relative_to(lib).with_suffix(".lean")
                if child.parts[0] != "Pollenomics":
                    raise ValueError(f"Unowned local proof dependency: {child}")
                pending.append(child)
            else:
                # The selected toolchain and its transitive libraries are trusted;
                # retain direct external objects as change indicators only.
                found[f"external:{dependency}"] = _file(dependency)
    return dict(sorted(found.items()))


def _snapshot(repository: Path, build: Path) -> dict[str, Any]:
    repository = repository.resolve()
    build = build.resolve()
    formal = repository / "formal"
    from ...source_completion.pollen_reconstruction.bokesjon_pilot import (
        point_membership,
        sample_contributions,
    )

    if (
        Path(inspect.getfile(sample_contributions)).resolve()
        != (repository / PILOT / "sample_contributions.py").resolve()
        or Path(inspect.getfile(point_membership)).resolve()
        != (repository / PILOT / "point_membership.py").resolve()
    ):
        raise ValueError("Bokesjon consumer is loaded from another checkout")
    if (
        Path(inspect.getfile(gate)).resolve()
        != (repository / PREFIX / "ci/formal/gate.py").resolve()
    ):
        raise ValueError("Formal gate is loaded from another checkout")
    registry_dir = repository / PREFIX / "ci/formal/registry"
    if registry_dir.is_symlink() or {
        path.relative_to(registry_dir).as_posix() for path in registry_dir.rglob("*.py")
    } != set(gate._REGISTRY_MODULES):
        raise ValueError("Formal registry source inventory differs")
    for name, module in gate._REGISTRY_MODULES.items():
        path = registry_dir / name
        if (
            path.is_symlink()
            or Path(inspect.getfile(module)).resolve() != path.resolve()
        ):
            raise ValueError("Formal registry is loaded from another checkout")
    pilot = repository / PILOT
    if (
        not pilot.is_dir()
        or pilot.is_symlink()
        or any(path.is_symlink() for path in pilot.rglob("*"))
    ):
        raise ValueError("Bokesjon consumer tree is missing or linked")
    host = sorted(path for path in pilot.rglob("*.py") if path.is_file())
    if not host:
        raise ValueError("Bokesjon consumer source is missing")
    files = {
        path.relative_to(repository).as_posix(): _file(path)
        for path in (repository / SOURCE, repository / PROTOCOL, *host)
    }
    for relative in (
        Path("formal/lean-toolchain"),
        Path("formal/lakefile.toml"),
        Path("formal/lake-manifest.json"),
        Path("formal/Tests/Time/AgeWindowAudit.lean"),
        PREFIX / "ci/formal/bokesjon_certificate.py",
        PREFIX / "ci/formal/gate.py",
        *(PREFIX / "ci/formal/registry" / name for name in gate._REGISTRY_MODULES),
        PREFIX / "ci/formal/axioms.py",
        PREFIX / "ci/__init__.py",
        PREFIX / "ci/formal/__init__.py",
    ):
        files[relative.as_posix()] = _file(repository / relative)
    for name in ("lean-toolchain", "lakefile.toml", "lake-manifest.json"):
        if _file(build / name) != files[f"formal/{name}"]:
            raise ValueError(f"Formal build configuration differs: {name}")
    for directory in (
        PREFIX,
        *[
            PREFIX / Path(*PILOT.relative_to(PREFIX).parts[:i])
            for i in range(1, len(PILOT.relative_to(PREFIX).parts))
        ],
    ):
        init = directory / "__init__.py"
        files[init.as_posix()] = _file(repository / init)
    checker = build / ".lake/build/bin/age-window-checker"
    return {
        "files": dict(sorted(files.items())),
        "proof_closure": _proof_closure(formal, build),
        "checker_sha256": _file(checker),
        "toolchain": gate.toolchain_identity(build),
        "python": {
            "version": sys.version,
            "executable_sha256": _file(Path(sys.executable).resolve()),
        },
    }


def issue(repository: Path, build: Path) -> dict[str, Any]:
    """Run the actual source consumer only against a currently audited build."""
    from ...source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
        read_contributions,
    )

    repository, build = repository.resolve(), build.resolve()
    gate.validate_checker_loader_environment(build, os.environ)
    gate.validate_audit_receipt(repository / "formal", build)
    before = _snapshot(repository, build)
    result = read_contributions(
        repository,
        sites=("BOKE",),
        point_age_checker=build / ".lake/build/bin/age-window-checker",
    )
    if before != _snapshot(repository, build):
        raise ValueError("Bokesjon certificate dependencies changed during check")
    gate.validate_checker_loader_environment(build, os.environ)
    gate.validate_audit_receipt(repository / "formal", build)
    return {
        "schema_version": "bokesjon-point-age-dependencies.v1",
        "dependencies": before,
        "audit_receipt_sha256": _file(build / ".formal-gate-audits.json"),
        "build_receipt_sha256": _file(build / ".formal-gate-build.json"),
        "result_sha256": hashlib.sha256(
            json.dumps(result, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "trust": TRUST,
    }


def verify(repository: Path, build: Path, raw: bytes, expected_sha256: str) -> None:
    """Reject stale dependencies using a separately retained receipt digest."""
    if hashlib.sha256(raw).hexdigest() != expected_sha256:
        raise ValueError("Bokesjon certificate identity differs")
    receipt = json.loads(raw)
    if receipt.get("schema_version") != "bokesjon-point-age-dependencies.v1":
        raise ValueError("Bokesjon certificate schema differs")
    if receipt.get("trust") != TRUST or receipt.get("dependencies") != _snapshot(
        repository, build
    ):
        raise ValueError("Bokesjon certificate dependencies differ")
    if receipt.get("audit_receipt_sha256") != _file(build / ".formal-gate-audits.json"):
        raise ValueError("Bokesjon certificate audit receipt differs")
    if receipt.get("build_receipt_sha256") != _file(build / ".formal-gate-build.json"):
        raise ValueError("Bokesjon certificate build receipt differs")


def main() -> None:
    """Issue or check a receipt; retain its digest separately."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "action", choices=("issue", "verify", "issue-panel", "verify-panel")
    )
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--build", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--expected-sha256")
    parser.add_argument("--product", type=Path)
    parser.add_argument("--product-sha256")
    args = parser.parse_args()
    if args.action in ("issue-panel", "verify-panel"):
        from . import bokesjon_panel_certificate

        if args.product is None or args.product_sha256 is None:
            parser.error("panel certification requires --product and --product-sha256")
        subjects = (args.repository, args.build, args.product, args.product_sha256)
        if args.action == "issue-panel":
            if args.expected_sha256 is not None:
                parser.error("--expected-sha256 is only valid for verification")
            content = bokesjon_panel_certificate.encode(
                bokesjon_panel_certificate.issue(*subjects)
            )
            with args.receipt.open("xb") as stream:
                stream.write(content)
            print(hashlib.sha256(content).hexdigest())
        else:
            if args.expected_sha256 is None:
                parser.error("panel verification requires --expected-sha256")
            bokesjon_panel_certificate.verify(
                *subjects, args.receipt.read_bytes(), args.expected_sha256
            )
            print("Governed Bokesjon panel matches the reopened scientific product.")
        return
    if args.product is not None or args.product_sha256 is not None:
        parser.error("product arguments require panel certification")
    if args.action == "issue":
        if args.expected_sha256 is not None:
            parser.error("--expected-sha256 is only valid for verification")
        content = (
            json.dumps(issue(args.repository, args.build), sort_keys=True, indent=2)
            + "\n"
        ).encode()
        with args.receipt.open("xb") as stream:
            stream.write(content)
        print(hashlib.sha256(content).hexdigest())
    else:
        if args.expected_sha256 is None:
            parser.error("verification requires --expected-sha256")
        verify(
            args.repository, args.build, args.receipt.read_bytes(), args.expected_sha256
        )
        print("Dependency receipt matches the current bounded inputs.")


if __name__ == "__main__":
    main()
