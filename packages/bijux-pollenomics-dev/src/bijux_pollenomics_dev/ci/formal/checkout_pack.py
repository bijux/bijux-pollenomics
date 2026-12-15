"""Transport a shallow checkout as a same-run Git object pack.

The receipt is a consistency check, not a signature. The caller must supply the
workflow's trusted checkout revision and run identity independently.
"""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess


def _git(repository: Path, *args: str, input_data: bytes | None = None) -> bytes:
    environment = os.environ.copy()
    environment.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    try:
        return subprocess.run(
            ["git", "-C", str(repository), *args],
            input=input_data,
            capture_output=True,
            check=True,
            env=environment,
            timeout=300,
        ).stdout
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
        raise ValueError(f"Git checkout verification failed: {args[0]}") from error


def _identity(repository: Path, head: str, run: str) -> None:
    if not re.fullmatch(r"[0-9a-f]{40}", head) or not re.fullmatch(
        r"[1-9][0-9]*:[1-9][0-9]*", run
    ):
        raise ValueError(
            "An exact commit, workflow run and attempt identity are required"
        )
    if _git(repository, "rev-parse", "HEAD").decode().strip() != head:
        raise ValueError("Checkout head differs from the workflow revision")
    if _git(repository, "status", "--porcelain"):
        raise ValueError("Checkout has tracked or untracked changes")
    git_dir = repository / ".git"
    if (
        not git_dir.is_dir()
        or git_dir.is_symlink()
        or (git_dir / "objects/info/alternates").exists()
    ):
        raise ValueError("Checkout requires an independent Git object store")
    if (git_dir / "shallow").read_text().splitlines() != [head]:
        raise ValueError("Checkout must be shallow at the exact workflow revision")


def _complete(repository: Path, head: str) -> None:
    objects = _git(
        repository,
        "rev-list",
        "--objects",
        "--no-object-names",
        "--missing=print",
        head,
    )
    if any(line.startswith(b"?") for line in objects.splitlines()):
        raise ValueError("Checkout is missing reachable Git objects")


def _digest(path: Path) -> str:
    checksum = sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
    return checksum.hexdigest()


def _sparse(repository: Path) -> bool:
    result = subprocess.run(
        ["git", "-C", str(repository), "config", "--bool", "core.sparseCheckout"],
        capture_output=True,
        check=False,
        timeout=30,
    )
    if result.returncode not in (0, 1):
        raise ValueError("Could not determine checkout sparsity")
    return result.stdout.strip() == b"true"


def _artifact_directory(repository: Path, directory: Path) -> None:
    artifacts = repository.resolve() / "artifacts"
    if (
        artifacts.is_symlink()
        or directory.is_symlink()
        or not directory.resolve().is_relative_to(artifacts)
    ):
        raise ValueError(
            "Checkout bundle must stay under the repository artifacts directory"
        )


def create(repository: Path, destination: Path, head: str, run: str) -> None:
    """Create a complete pack from the exact clean shallow checkout."""
    _identity(repository, head, run)
    _artifact_directory(repository, destination)
    if _sparse(repository):
        raise ValueError("Pack producer requires a full checkout")
    _complete(repository, head)
    destination.mkdir(parents=True, exist_ok=False)
    pack = destination / "checkout.pack"
    with pack.open("xb") as output:
        environment = os.environ.copy()
        environment.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
        subprocess.run(
            ["git", "-C", str(repository), "pack-objects", "--stdout", "--revs"],
            input=(head + "\n").encode(),
            stdout=output,
            stderr=subprocess.PIPE,
            check=True,
            env=environment,
            timeout=300,
        )
    _identity(repository, head, run)
    _complete(repository, head)
    (destination / "receipt.json").write_text(
        json.dumps({"head": head, "run": run, "sha256": _digest(pack)}, sort_keys=True)
        + "\n",
        encoding="utf-8",
    )


def restore(repository: Path, source: Path, head: str, run: str) -> None:
    """Import and verify a same-run pack before materializing the full tree."""
    _identity(repository, head, run)
    _artifact_directory(repository, source)
    if not _sparse(repository):
        raise ValueError("Pack restoration requires a sparse checkout")
    receipt_path, pack = source / "receipt.json", source / "checkout.pack"
    if any(path.is_symlink() or not path.is_file() for path in (receipt_path, pack)):
        raise ValueError("Checkout pack or receipt is missing")
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    if receipt != {"head": head, "run": run, "sha256": _digest(pack)}:
        raise ValueError("Checkout pack identity or digest differs")
    environment = os.environ.copy()
    environment.update(GIT_NO_LAZY_FETCH="1", GIT_TERMINAL_PROMPT="0")
    with pack.open("rb") as stream:
        try:
            subprocess.run(
                ["git", "-C", str(repository), "index-pack", "--stdin", "--strict"],
                stdin=stream,
                capture_output=True,
                check=True,
                env=environment,
                timeout=300,
            )
        except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as error:
            raise ValueError("Checkout pack could not be verified") from error
    if receipt["sha256"] != _digest(pack):
        raise ValueError("Checkout pack changed during verification")
    _complete(repository, head)
    _git(repository, "sparse-checkout", "disable")
    _git(repository, "fsck", "--full", "--strict", "--no-reflogs")
    _identity(repository, head, run)
    if _sparse(repository):
        raise ValueError("Checkout remained sparse after restoration")


def main() -> None:
    """Create or restore a checkout pack for the supplied workflow identity."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("create", "restore"))
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--run", required=True)
    args = parser.parse_args()
    (create if args.operation == "create" else restore)(
        args.repository, args.bundle, args.head, args.run
    )


if __name__ == "__main__":
    main()
