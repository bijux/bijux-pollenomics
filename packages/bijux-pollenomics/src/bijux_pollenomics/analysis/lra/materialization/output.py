"""Descriptor-owned streaming output for source admission audits."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path
import secrets

from ....core.filesystem import DirectoryAnchor, OwnedTreeWriter
from ....core.filesystem.owned_writes import _rename_noreplace

# Preserve streaming while setting an explicit finite upper limit for one audit.
_MAX_AUDIT_BYTES = 1 << 40
_MAX_AUDIT_FILES = 32


class AdmissionStage:
    """An isolated audit stage anchored away from its source directories."""

    def __init__(
        self,
        destination: Path,
        parent: DirectoryAnchor,
        sources: tuple[DirectoryAnchor, ...],
        writer: OwnedTreeWriter,
    ) -> None:
        self.destination = destination
        self.parent = parent
        self.sources = sources
        self.writer = writer
        self.artifacts: list[dict[str, object]] = []

    def write_rows(self, name: str, rows: Iterable[bytes]) -> None:
        """Stream one output and retain its authored digest and byte count."""
        digest, size = self.writer.write_chunks(name, rows)
        self.artifacts.append({"path": name, "sha256": digest, "size_bytes": size})

    def publish(self, manifest: bytes) -> None:
        """Attach the sealed stage without following a redirected parent."""
        self.writer.write_bytes("manifest.json", manifest)
        for source in self.sources:
            source.check()
        self.parent.check()
        self.writer.validate_closed_attachment(self.writer.root)
        _rename_noreplace(self.parent.fd, self.writer.root.name, self.destination.name)
        self.parent.check()
        for source in self.sources:
            source.check()
        self.writer.validate_closed_attachment(self.destination)


@contextmanager
def admission_stage(
    destination: Path, source_roots: tuple[Path, ...]
) -> Iterator[AdmissionStage]:
    """Hold source and output attachment capabilities through a complete audit."""
    with ExitStack() as stack:
        sources = tuple(
            stack.enter_context(DirectoryAnchor(root)) for root in source_roots
        )
        parent = stack.enter_context(
            DirectoryAnchor(destination.parent, create=True, excluded=sources)
        )
        stage = parent.path / f".{destination.name}.pending-{secrets.token_hex(16)}"
        writer = stack.enter_context(
            OwnedTreeWriter(
                stage,
                max_bytes=_MAX_AUDIT_BYTES,
                max_files=_MAX_AUDIT_FILES,
                expected_parent=(parent.identity[0], parent.identity[1]),
            )
        )
        yield AdmissionStage(destination, parent, sources, writer)
