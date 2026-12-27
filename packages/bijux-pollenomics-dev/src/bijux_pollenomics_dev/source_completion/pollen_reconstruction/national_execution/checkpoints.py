"""Persist immutable private observation attempts with externally pinned receipts."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path

from bijux_pollenomics.core.filesystem import read_regular_file
from bijux_pollenomics.core.filesystem.namespaces import validate_regular_namespace
from bijux_pollenomics.core.filesystem.owned_writes import OwnedTreeWriter

from ...swedish_source_use.neotoma_json import decode_neotoma_source, native_json_text
from .observed_workers import ObservedJob, ObservedProduct


@dataclass(frozen=True, slots=True)
class Checkpoint:
    """A private site directory bound to an externally retained receipt digest."""

    directory: str
    receipt_sha256: str


def checkpoint_peers(job: ObservedJob, product: ObservedProduct) -> dict[str, bytes]:
    """Bind one completed attempt without duplicating its data in a second tree."""
    if (
        product.site_id != job.site_id
        or product.native_owner_sha256 != job.native_owner_sha256
    ):
        raise ValueError("Checkpoint product has a foreign native owner")
    peers = dict(product.peers)
    if (
        len(peers) != len(product.peers)
        or "status.json" in peers
        or "receipt.json" in peers
    ):
        raise ValueError("Checkpoint has repeated or reserved output names")
    peers["status.json"] = product.summary_bytes
    receipt = native_json_text(
        {
            "job_sha256": job.fingerprint,
            "site_id": product.site_id,
            "native_owner_sha256": product.native_owner_sha256,
            "product_sha256": product.identity,
            "peer_sha256": {
                name: sha256(content).hexdigest()
                for name, content in sorted(peers.items())
            },
            "scope": "private_attempt;not_a_source_use_grant_or_execution_attestation",
        }
    ).encode()
    peers["receipt.json"] = receipt
    return peers


def write_checkpoint(
    output: Path, job: ObservedJob, product: ObservedProduct
) -> Checkpoint:
    """Only a freshly assessed run may supply jobs; this writer grants no source use."""
    peers = checkpoint_peers(job, product)
    parent = output.parent.stat(follow_symlinks=False)
    with OwnedTreeWriter(
        output,
        max_bytes=sum(map(len, peers.values())),
        max_files=len(peers),
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        for name, content in sorted(peers.items()):
            writer.write_bytes(name, content)
        writer.validate_publication_attachment(output)
    return Checkpoint(str(output), sha256(peers["receipt.json"]).hexdigest())


def read_checkpoint(reference: Checkpoint, job: ObservedJob) -> ObservedProduct:
    """Read values only after current job identity matches the trusted receipt pin.

    The reference must come from a retained trusted attempt manifest, not a
    digest discovered from the same untrusted directory. Fresh source-use
    preparation is required even when all products are reusable.
    """
    root = Path(reference.directory)
    receipt_bytes = read_regular_file(root / "receipt.json", max_bytes=1024 * 1024)
    if sha256(receipt_bytes).hexdigest() != reference.receipt_sha256:
        raise ValueError("Checkpoint receipt differs from its trusted pin")
    receipt = decode_neotoma_source(receipt_bytes)
    if receipt["job_sha256"] != job.fingerprint:
        raise ValueError(
            "Checkpoint is stale for current source, code, configuration or rights"
        )
    if (
        type(receipt["site_id"]) is not int
        or receipt["site_id"] != job.site_id
        or receipt["native_owner_sha256"] != job.native_owner_sha256
    ):
        raise ValueError("Checkpoint receipt has a foreign native owner")
    pins = receipt["peer_sha256"]
    if (
        not isinstance(pins, dict)
        or "status.json" not in pins
        or "receipt.json" in pins
    ):
        raise ValueError("Checkpoint peer roster is invalid")
    validate_regular_namespace(
        root, set(pins) | {"receipt.json"}, max_files=32, max_bytes=512 * 1024 * 1024
    )
    files = {
        name: read_regular_file(root / name, max_bytes=512 * 1024 * 1024)
        for name in pins
    }
    if any(
        sha256(content).hexdigest() != pins[name] for name, content in files.items()
    ):
        raise ValueError("Checkpoint product bytes changed")
    product = ObservedProduct(
        job.site_id,
        job.native_owner_sha256,
        files.pop("status.json"),
        tuple(sorted(files.items())),
    )
    if product.identity != receipt["product_sha256"]:
        raise ValueError("Checkpoint product identity differs")
    if read_regular_file(root / "receipt.json", max_bytes=1024 * 1024) != receipt_bytes:
        raise ValueError("Checkpoint receipt changed during reading")
    return product
