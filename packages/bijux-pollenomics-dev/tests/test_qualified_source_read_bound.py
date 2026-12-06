"""Bound reads of qualified source members by their declared size."""

import hashlib
import io
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError
from bijux_pollenomics_dev.ci.report_rebuild.qualified_sources import _checked_file


def _spec(data: bytes) -> dict[str, object]:
    return {
        "path": "item",
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


@pytest.mark.parametrize(
    "data", [b"", b"test", b"a" * (1024 * 1024)], ids=["empty", "short", "chunk"]
)
def test_exact_size_and_digest_are_accepted(tmp_path: Path, data: bytes) -> None:
    (tmp_path / "item").write_bytes(data)
    assert _checked_file(tmp_path, _spec(data)) == tmp_path / "item"


def test_size_and_digest_mismatches_remain_refusals(tmp_path: Path) -> None:
    (tmp_path / "item").write_bytes(b"three")
    for data in (b"four", b"three!", b"other"):
        with pytest.raises(ReportRebuildError, match="qualified source bytes differ"):
            _checked_file(tmp_path, _spec(data))


def test_growing_stream_is_refused_after_one_overflow_byte(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "item"
    path.write_bytes(b"placeholder")

    class GrowingStream(io.BytesIO):
        def __init__(self) -> None:
            super().__init__()
            self.consumed = 0

        def read(self, size: int | None = -1) -> bytes:
            assert size is not None
            assert 0 < size <= 5 - self.consumed, (
                "read exceeded declared length plus one"
            )
            self.consumed += size
            return b"x" * size

    stream = GrowingStream()
    original = Path.open

    def open_file(self: Path, *args: Any, **kwargs: Any) -> Any:
        if self == path:
            return stream
        return original(self, *args, **kwargs)

    monkeypatch.setattr(Path, "open", open_file)
    with pytest.raises(ReportRebuildError, match="qualified source bytes differ"):
        _checked_file(tmp_path, _spec(b"xxxx"))
    assert stream.consumed == 5
