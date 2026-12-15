"""Qualify exact shallow object-pack checkout transport."""

from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

import pytest

from bijux_pollenomics_dev.ci.formal import checkout_pack


def git(root: Path, *args: str, input_data: bytes | None = None) -> bytes:
    return subprocess.run(
        ["git", "-C", str(root), *args],
        input=input_data,
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout


def fixture(tmp_path: Path) -> tuple[Path, Path, str]:
    source = tmp_path / "source"
    source.mkdir()
    git(source, "init", "-q")
    git(source, "config", "user.name", "Bijux test")
    git(source, "config", "user.email", "test@bijux.invalid")
    (source / "included").mkdir()
    (source / "excluded").mkdir()
    (source / "included/one.txt").write_text("included\n")
    (source / "excluded/two.txt").write_text("excluded\n")
    (source / ".gitignore").write_text("artifacts/\n")
    git(source, "add", ".gitignore", "included/one.txt", "excluded/two.txt")
    git(source, "commit", "-qm", "test: create checkout fixture")
    head = git(source, "rev-parse", "HEAD").decode().strip()
    origin = tmp_path / "origin.git"
    git(tmp_path, "clone", "--bare", "-q", str(source), str(origin))
    git(origin, "config", "uploadpack.allowFilter", "true")
    full = tmp_path / "full"
    sparse = tmp_path / "sparse"
    git(tmp_path, "clone", "-q", "--depth=1", origin.as_uri(), str(full))
    git(
        tmp_path,
        "clone",
        "-q",
        "--no-checkout",
        "--depth=1",
        "--filter=blob:none",
        origin.as_uri(),
        str(sparse),
    )
    git(sparse, "sparse-checkout", "init", "--no-cone")
    (sparse / ".git/info/sparse-checkout").write_text("/.gitignore\n/included/\n")
    git(sparse, "checkout", "-q", "--detach", head)
    return full, sparse, head


def test_full_pack_restores_sparse_checkout_and_binds_run(tmp_path: Path) -> None:
    full, sparse, head = fixture(tmp_path)
    bundle = full / "artifacts/checkout"
    checkout_pack.create(full, bundle, head, "42:1")
    destination = sparse / "artifacts/checkout"
    destination.parent.mkdir()
    shutil.copytree(bundle, destination)
    assert not (sparse / "excluded/two.txt").exists()
    with pytest.raises(ValueError, match="identity or digest"):
        checkout_pack.restore(sparse, destination, head, "42:2")
    checkout_pack.restore(sparse, destination, head, "42:1")
    assert (sparse / "excluded/two.txt").read_text() == "excluded\n"
    assert git(sparse, "rev-parse", "HEAD").decode().strip() == head
    assert not checkout_pack._sparse(sparse)
    assert not git(sparse, "status", "--porcelain", "--untracked-files=no")


def test_corrupt_or_incomplete_pack_is_refused(tmp_path: Path) -> None:
    full, sparse, head = fixture(tmp_path)
    bundle = full / "artifacts/checkout"
    checkout_pack.create(full, bundle, head, "42:1")
    destination = sparse / "artifacts/checkout"
    destination.parent.mkdir()
    shutil.copytree(bundle, destination)
    pack = destination / "checkout.pack"
    original = pack.read_bytes()
    pack.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
    with pytest.raises(ValueError, match="identity or digest"):
        checkout_pack.restore(sparse, destination, head, "42:1")
    tree = git(full, "rev-parse", f"{head}^{{tree}}").decode().strip()
    incomplete = git(
        full, "pack-objects", "--stdout", input_data=f"{head}\n{tree}\n".encode()
    )
    pack.write_bytes(incomplete)
    (destination / "receipt.json").write_text(
        json.dumps(
            {"head": head, "run": "42:1", "sha256": sha256(incomplete).hexdigest()}
        )
    )
    git(sparse, "remote", "set-url", "origin", str(tmp_path / "unavailable"))
    with pytest.raises(ValueError, match="verified|missing reachable"):
        checkout_pack.restore(sparse, destination, head, "42:1")
    assert not (sparse / "excluded/two.txt").exists()


def test_producer_refuses_dirty_sparse_and_unbound_inputs(tmp_path: Path) -> None:
    full, sparse, head = fixture(tmp_path)
    with pytest.raises(ValueError, match="full checkout"):
        checkout_pack.create(sparse, sparse / "artifacts/checkout", head, "42:1")
    with pytest.raises(ValueError, match="revision"):
        checkout_pack.create(full, full / "artifacts/checkout", "0" * 40, "42:1")
    with pytest.raises(ValueError, match="attempt identity"):
        checkout_pack.create(full, full / "artifacts/checkout", head, "invalid")
    with pytest.raises(ValueError, match="artifacts directory"):
        checkout_pack.create(full, tmp_path / "outside", head, "42:1")
    (full / "included/one.txt").write_text("changed\n")
    with pytest.raises(ValueError, match="changes"):
        checkout_pack.create(full, full / "artifacts/checkout", head, "42:1")
    (full / "included/one.txt").write_text("included\n")
    (full / "untracked.txt").write_text("unexpected\n")
    with pytest.raises(ValueError, match="changes"):
        checkout_pack.create(full, full / "artifacts/checkout", head, "42:1")


def test_restore_refuses_a_linked_pack(tmp_path: Path) -> None:
    full, sparse, head = fixture(tmp_path)
    bundle = full / "artifacts/checkout"
    checkout_pack.create(full, bundle, head, "42:1")
    destination = sparse / "artifacts/checkout"
    destination.mkdir(parents=True)
    shutil.copy(bundle / "receipt.json", destination / "receipt.json")
    (destination / "checkout.pack").symlink_to(bundle / "checkout.pack")
    with pytest.raises(ValueError, match="missing"):
        checkout_pack.restore(sparse, destination, head, "42:1")
    assert checkout_pack._sparse(sparse)
