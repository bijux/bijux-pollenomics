from __future__ import annotations

from pathlib import Path
from typing import Any, BinaryIO

import pytest

from bijux_pollenomics.reporting.map_document.static_assets import (
    validate_static_atlas_assets,
    validation,
    write_static_atlas_assets,
)
from bijux_pollenomics.reporting.map_document.static_assets.budgets import (
    ATLAS_BOOTSTRAP_MAX_BYTES,
    ATLAS_CHUNK_MAX_BYTES,
)

from .fixtures.layers import build_point_layers


@pytest.mark.parametrize("target", ["manifest", "chunk"])
def test_oversized_input_is_read_only_through_budget_sentinel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, target: str
) -> None:
    assets = write_static_atlas_assets(
        tmp_path,
        slug="nordic",
        version="test",
        point_layers=build_point_layers(),
        polygon_layers=[],
    )
    path = assets.manifest_path if target == "manifest" else assets.asset_paths[0]
    limit = ATLAS_BOOTSTRAP_MAX_BYTES if target == "manifest" else ATLAS_CHUNK_MAX_BYTES
    with path.open("wb") as stream:
        stream.seek(limit * 2)
        stream.write(b"x")

    original = Path.open
    sizes: list[int] = []

    class ReadSpy:
        def __init__(self, stream: BinaryIO) -> None:
            self.stream = stream

        def __enter__(self) -> ReadSpy:
            return self

        def __exit__(self, *args: object) -> None:
            self.stream.close()

        def read(self, size: int = -1) -> bytes:
            sizes.append(size)
            return self.stream.read(size)

    def spy_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        stream = original(self, *args, **kwargs)
        if self == path and args and args[0] == "rb":
            return ReadSpy(stream)
        return stream

    monkeypatch.setattr(Path, "open", spy_open)
    expected = "bootstrap exceeds" if target == "manifest" else "chunk exceeds"
    with pytest.raises(ValueError, match=expected):
        validate_static_atlas_assets(assets)
    assert sizes == [limit + 1]


def test_exact_input_limits_preserve_validated_output(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assets = write_static_atlas_assets(
        tmp_path,
        slug="nordic",
        version="test",
        point_layers=build_point_layers(),
        polygon_layers=[],
    )
    baseline = validate_static_atlas_assets(assets)
    monkeypatch.setattr(
        validation, "ATLAS_BOOTSTRAP_MAX_BYTES", assets.manifest_path.stat().st_size
    )
    monkeypatch.setattr(
        validation,
        "ATLAS_CHUNK_MAX_BYTES",
        max(p.stat().st_size for p in assets.asset_paths),
    )
    assert validate_static_atlas_assets(assets) == baseline


def test_growth_after_open_is_still_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assets = write_static_atlas_assets(
        tmp_path,
        slug="nordic",
        version="test",
        point_layers=build_point_layers(),
        polygon_layers=[],
    )
    target = assets.asset_paths[0]
    original = Path.open

    def growing_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        stream = original(self, *args, **kwargs)
        if self == target and args and args[0] == "rb":
            with original(self, "ab") as out:
                out.write(b"changed")
        return stream

    monkeypatch.setattr(Path, "open", growing_open)
    with pytest.raises(ValueError, match="byte count changed|digest changed"):
        validate_static_atlas_assets(assets)


def test_growth_after_open_beyond_limit_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assets = write_static_atlas_assets(
        tmp_path,
        slug="nordic",
        version="test",
        point_layers=build_point_layers(),
        polygon_layers=[],
    )
    target = assets.asset_paths[0]
    limit = max(p.stat().st_size for p in assets.asset_paths)
    monkeypatch.setattr(validation, "ATLAS_CHUNK_MAX_BYTES", limit)
    original = Path.open
    sizes: list[tuple[int, int]] = []

    class ReadSpy:
        def __init__(self, stream: BinaryIO) -> None:
            self.stream = stream

        def __enter__(self) -> ReadSpy:
            return self

        def __exit__(self, *args: object) -> None:
            self.stream.close()

        def read(self, size: int = -1) -> bytes:
            body: bytes = self.stream.read(size)
            sizes.append((size, len(body)))
            return body

    def growing_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        stream = original(self, *args, **kwargs)
        if self == target and args and args[0] == "rb":
            with original(self, "ab") as out:
                out.truncate(limit + 1)
            return ReadSpy(stream)
        return stream

    monkeypatch.setattr(Path, "open", growing_open)
    with pytest.raises(ValueError, match="chunk exceeds its byte budget"):
        validate_static_atlas_assets(assets)
    assert sizes == [(limit + 1, limit + 1)]


def test_truncation_after_open_is_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    assets = write_static_atlas_assets(
        tmp_path,
        slug="nordic",
        version="test",
        point_layers=build_point_layers(),
        polygon_layers=[],
    )
    target = assets.asset_paths[0]
    original = Path.open

    def shrinking_open(self: Path, *args: Any, **kwargs: Any) -> Any:
        stream = original(self, *args, **kwargs)
        if self == target and args and args[0] == "rb":
            with original(self, "wb"):
                pass
        return stream

    monkeypatch.setattr(Path, "open", shrinking_open)
    with pytest.raises(ValueError, match="byte count changed"):
        validate_static_atlas_assets(assets)
