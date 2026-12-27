"""Small immutable attempt receipts built on host no-replace publication."""

from __future__ import annotations

from dataclasses import asdict
import errno
from pathlib import Path
import secrets

from ....core.filesystem import DirectoryAnchor, OwnedTreeWriter
from ....core.filesystem.owned_writes import _rename_directory as _rename_directory
from ..engine.errors import LRARefusal
from .models import (
    LRABatchItem,
    LRABatchItemResult,
    LRABatchLimits,
    LRABatchResult,
    canonical_json,
)


def _publish(path: Path, payload: object, source: DirectoryAnchor) -> None:
    data = (canonical_json(payload) + "\n").encode("utf-8")
    source.check()
    with DirectoryAnchor(path.parent, create=True, excluded=(source,)) as parent:
        stage = parent.path / f".{path.name}.pending-{secrets.token_hex(16)}"
        with OwnedTreeWriter(
            stage,
            max_bytes=max(len(data), 1),
            max_files=1,
            expected_parent=(parent.identity[0], parent.identity[1]),
        ) as writer:
            writer.write_bytes("receipt.json", data)
            writer.validate_attachment()
            source.check()
            parent.check()
            try:
                _rename_directory(parent.fd, stage.name, path.name)
            except FileExistsError as exc:
                raise LRARefusal("lra_output_exists", str(path)) from exc
            except OSError as exc:
                if exc.errno == errno.ENOTSUP:
                    raise LRARefusal(
                        "atomic_publication_unavailable", str(path)
                    ) from exc
                raise
            parent.check()
            source.check()
            writer.validate_publication_attachment(path)


def begin_attempt(
    report_root: Path,
    items: tuple[LRABatchItem, ...],
    batch_sha256: str,
    limits: LRABatchLimits,
    input_root: Path,
    cache_root: Path,
    source: DirectoryAnchor,
) -> None:
    """Claim a fresh attempt without replacing an older attempt's evidence."""
    _publish(
        report_root,
        {
            "schema_version": "lra-batch-attempt.v1",
            "event": "attempt_started",
            "completion_receipt": "summary/receipt.json",
            "batch_sha256": batch_sha256,
            "limits": asdict(limits),
            "numerical_threads_per_worker": 1,
            "input_root": str(input_root),
            "cache_root": str(cache_root),
            "items": [
                {
                    "item_id": item.item_id,
                    "request_sha256": item.request_sha256,
                    "request": item.payload(),
                }
                for item in items
            ],
            "resume_authority": "verified_cache_products_only_not_attempt_receipts",
        },
        source,
    )


def record_item(
    report_root: Path, result: LRABatchItemResult, source: DirectoryAnchor
) -> None:
    path = report_root / "items" / f"{result.index:06d}"
    expected = canonical_json(result.as_dict()) + "\n"
    # A KeyboardInterrupt may arrive just after an atomic rename. Re-observing
    # that same future can retain the identical receipt without overwriting it.
    if path.exists():
        if (
            path.is_symlink()
            or (path / "receipt.json").is_symlink()
            or (path / "receipt.json").read_text(encoding="utf-8") != expected
        ):
            raise LRARefusal("lra_batch_receipt_conflict", str(path))
        return
    _publish(path, result.as_dict(), source)


def finish_attempt(result: LRABatchResult, source: DirectoryAnchor) -> None:
    _publish(result.report_root / "summary", result.as_dict(), source)
