"""Source evidence rows, canonical JSON and custody checks."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any, cast


@dataclass(frozen=True)
class SourceRow:
    """Exact declared part/row locator with an immutable serialized source row."""

    surface: str
    path: str
    row_index: int
    canonical_json: bytes

    def payload(self) -> dict[str, Any]:
        return cast(dict[str, Any], json.loads(self.canonical_json))

    def locator(self) -> dict[str, object]:
        return {
            "authority": "normalized",
            "surface": self.surface,
            "path": self.path,
            "row_index": self.row_index,
            "row_sha256": hashlib.sha256(self.canonical_json).hexdigest(),
        }


def canonical_bytes(value: object) -> bytes:
    """Serialize audit values without coercing source scalars or missing values."""
    return (
        json.dumps(
            value,
            ensure_ascii=False,
            allow_nan=False,
            sort_keys=True,
            separators=(",", ":"),
        )
        + "\n"
    ).encode("utf-8")


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def _invalid_constant(value: str) -> None:
    raise ValueError(f"Nonfinite JSON constant: {value}")


def json_object(content: bytes) -> dict[str, Any]:
    """Reject ambiguous objects before attributing any source observations."""
    value = json.loads(
        content, object_pairs_hook=_unique_object, parse_constant=_invalid_constant
    )
    if not isinstance(value, dict):
        raise ValueError("Source document must be an object")
    canonical_bytes(value)
    return cast(dict[str, Any], value)


def checked_directory(path: Path) -> Path:
    """Reject symlink traversal before resolving lexical dot segments."""
    absolute = path.absolute()
    if any(part.is_symlink() for part in (absolute, *absolute.parents)):
        raise ValueError("Source directory must not traverse symlinks")
    root = absolute.resolve(strict=True)
    if not root.is_dir():
        raise ValueError("Source authority must be a directory")
    return root


def evidence_inventory(root: Path) -> tuple[tuple[str, str], ...]:
    """Bind every regular file under an already checked source directory."""
    records = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise ValueError("Source authority must not contain symlinks")
        if path.is_file():
            with path.open("rb") as stream:
                records.append(
                    (
                        path.relative_to(root).as_posix(),
                        hashlib.file_digest(stream, "sha256").hexdigest(),
                    )
                )
        elif not path.is_dir():
            raise ValueError("Source authority contains a nonregular member")
    return tuple(records)
