"""Read typed release evidence and identify the bytes each assessment consumed."""

from __future__ import annotations

from collections import Counter
from collections.abc import Collection
from dataclasses import dataclass, field
from hashlib import sha256
import json
from pathlib import Path
from typing import Literal, cast

_Status = Literal["supported", "refused", "unavailable", "invalid"]


@dataclass(frozen=True)
class EvidenceOutcome:
    """A dimension's disposition and explanation from the evidence consumed."""

    status: _Status
    finding: str

    @property
    def supported(self) -> bool:
        """Return true only for positive evidence within the assessment scope."""
        return self.status == "supported"


@dataclass
class EvidenceFiles:
    """Read each named artifact at most once and identify its consumed bytes."""

    root: Path
    input_sha256: dict[str, str] = field(default_factory=dict, init=False)
    _documents: dict[str, bytes | None] = field(default_factory=dict, init=False)

    def read(self, name: str) -> bytes:
        """Read a relative assessment input and retain its exact digest."""
        if name not in self._documents:
            path = self.root / name
            if not path.is_file():
                self._documents[name] = None
            else:
                try:
                    captured = path.read_bytes()
                except OSError as exc:
                    raise ValueError(f"{name} could not be read") from exc
                self._documents[name] = captured
                self.input_sha256[name] = sha256(captured).hexdigest()
        content = self._documents[name]
        if content is None:
            raise FileNotFoundError(name)
        return content

    def document(self, name: str, schema: str) -> dict[str, object]:
        """Require a non-ambiguous JSON object with the expected schema."""
        try:
            value = json.loads(self.read(name), object_pairs_hook=_unique_members)
        except (UnicodeError, ValueError) as exc:
            raise ValueError(f"{name} has invalid JSON") from exc
        if not isinstance(value, dict) or value.get("schema_version") != schema:
            raise ValueError(f"{name} does not declare {schema}")
        return cast(dict[str, object], value)


def _unique_members(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields: dict[str, object] = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError("Duplicate JSON member")
        fields[key] = value
    return fields


def _fields(value: object) -> dict[str, object]:
    if not isinstance(value, dict) or any(not isinstance(key, str) for key in value):
        raise ValueError("A structured evidence object is missing or malformed")
    return cast(dict[str, object], value)


def _strings(value: object) -> list[str]:
    if not isinstance(value, list) or any(
        not isinstance(item, str) or not item.strip() for item in value
    ):
        raise ValueError("An evidence roster must contain non-empty text")
    return cast(list[str], value)


def _count(value: object) -> int:
    if type(value) is not int or value < 0:
        raise ValueError("Evidence counts must be nonnegative integers")
    return value


def _reconcile_counts(
    value: object, expected: int, vocabulary: Collection[str] | None = None
) -> dict[str, int]:
    counts = {key: _count(count) for key, count in _fields(value).items()}
    if sum(counts.values()) != expected:
        raise ValueError("Evidence counts do not reconcile to the declared population")
    if vocabulary is not None and counts.keys() - set(vocabulary):
        raise ValueError("Evidence histogram uses an unsupported category")
    return counts


def _reconcile_category_rows(
    values: list[object], histogram: object, vocabulary: Collection[str]
) -> None:
    counts = _reconcile_counts(histogram, len(values), vocabulary)
    if +Counter(counts) != Counter(_strings(values)):
        raise ValueError("Evidence rows disagree with the declared category histogram")


def _review_rows(document: dict[str, object], key: str) -> list[dict[str, object]]:
    value = document.get(key)
    if not isinstance(value, list) or _count(document.get("row_count")) != len(value):
        raise ValueError("Evidence rows do not match the declared population")
    return [_fields(row) for row in value]


def _keyed_rows(value: object, key: str) -> dict[str, dict[str, object]]:
    if not isinstance(value, list):
        raise ValueError("The evidence roster must contain structured rows")
    rows: dict[str, dict[str, object]] = {}
    for item in value:
        row = _fields(item)
        identity = row.get(key)
        if not isinstance(identity, str) or not identity or identity in rows:
            raise ValueError("An evidence row has missing or duplicated identity")
        rows[identity] = row
    return rows


def _missing(exc: FileNotFoundError) -> EvidenceOutcome:
    return EvidenceOutcome("unavailable", f"Required evidence is missing: {exc}.")


def _invalid(exc: ValueError) -> EvidenceOutcome:
    return EvidenceOutcome("invalid", str(exc))


def _outcome(ready: bool, supported: str, refused: str) -> EvidenceOutcome:
    return (
        EvidenceOutcome("supported", supported)
        if ready
        else EvidenceOutcome("refused", refused)
    )
