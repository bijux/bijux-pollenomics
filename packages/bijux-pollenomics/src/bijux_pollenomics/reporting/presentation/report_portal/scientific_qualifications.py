"""Bind individual scientific reader qualifications to their authored evidence."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from pathlib import Path, PurePosixPath
import re
from typing import Any

from .reference_grade_approvals import REVIEWED_REFERENCE_GRADE_CONTEXTS
from .reference_grade_vocabulary import contains_reference_grade

FIELDS = (
    ("supported_claim", "Supported claim"),
    ("unsupported_claim", "Unsupported claim"),
    ("actual_verification_performed", "Actual verification performed"),
    ("remaining_input_or_review", "Remaining input or review"),
    ("cause_category", "Cause category"),
    ("consequence", "Consequence"),
    ("precise_next_acceptance_route", "Precise next acceptance route"),
    ("negative_or_refused_result", "Negative or refused result"),
    ("matched_denominator", "Matched denominator"),
)
SHA256 = re.compile(r"[a-f0-9]{64}\Z")


@dataclass(frozen=True)
class Evidence:
    """Exact public retained result bytes supporting one reader's qualification."""

    path: str
    sha256: str | None


@dataclass(frozen=True)
class Qualification:
    """Explicit reader-specific facts, without inferring scientific admission.

    Reference-grade context kinds are reviewed declarations, not machine proofs
    of meaning. New or changed declarations require substantive scientific review.
    """

    fields: tuple[tuple[str, str], ...]
    evidence: tuple[Evidence, ...]
    reference_grade_contexts: tuple[tuple[str, str, str], ...] = ()


def _digest(value: object) -> str:
    if not isinstance(value, str) or SHA256.fullmatch(value) is None:
        raise ValueError("Scientific qualification requires an exact source digest")
    return value


def evidence_path(value: object) -> str:
    """Constrain qualification evidence to regular public report source paths."""
    if not isinstance(value, str):
        raise ValueError("Scientific evidence path must be text")
    path = PurePosixPath(value)
    if (
        path.is_absolute()
        or ".." in path.parts
        or path.as_posix() != value
        or "\\" in value
        or any(ord(c) < 32 for c in value)
        or path.parts[:2] not in {("docs", "report"), ("reports", "science")}
    ):
        raise ValueError("Scientific evidence path escapes its public report scope")
    return value


def is_maintained_reference(path: str) -> bool:
    """Use Git for readable first-party prose/code and byte pins for raw results."""
    return PurePosixPath(path).suffix in {".md", ".py", ".tex"}


def parse_qualification(
    value: Any, *, reader_path: str | None = None
) -> Qualification | None:
    """Refuse incomplete qualifications while keeping unreviewed routes distinct."""
    if value is None:
        return None
    if (
        not isinstance(value, dict)
        or not {"fields", "evidence_pins"} <= set(value)
        or set(value) - {"fields", "evidence_pins", "reference_grade_contexts"}
    ):
        raise ValueError("Scientific qualification record is malformed")
    fields = value["fields"]
    if not isinstance(fields, dict) or set(fields) != {key for key, _ in FIELDS}:
        raise ValueError("Scientific qualification must contain all nine exact fields")
    qualified: list[tuple[str, str]] = []
    for key, label in FIELDS:
        text = fields[key]
        if (
            not isinstance(text, str)
            or not text.strip()
            or text != text.strip()
            or any(ord(c) < 32 for c in text)
            or "<!--" in text
            or re.search(r"</?[A-Za-z][^>]*>", text)
        ):
            raise ValueError(f"Scientific qualification has invalid {label}")
        qualified.append((label, text))
    pins = value["evidence_pins"]
    if not isinstance(pins, list) or not pins:
        raise ValueError("Scientific qualification evidence must be a nonempty list")
    evidence: list[Evidence] = []
    for pin in pins:
        if not isinstance(pin, dict) or "path" not in pin:
            raise ValueError("Scientific qualification evidence is malformed")
        path = evidence_path(pin["path"])
        expected = {"path"} if is_maintained_reference(path) else {"path", "sha256"}
        if set(pin) != expected:
            raise ValueError("Scientific qualification evidence identity fields differ")
        if path in {record.path for record in evidence}:
            raise ValueError("Scientific qualification evidence is duplicated")
        evidence.append(
            Evidence(
                path, None if is_maintained_reference(path) else _digest(pin["sha256"])
            )
        )
    contexts = value.get("reference_grade_contexts", [])
    if not isinstance(contexts, list):
        raise ValueError("Reference-grade contexts must be a list")
    reviewed: list[tuple[str, str, str]] = []
    for context in contexts:
        if not isinstance(context, dict) or set(context) != {"field", "kind", "sha256"}:
            raise ValueError("Reference-grade context is malformed")
        field = context["field"]
        kind = context["kind"]
        if (
            not isinstance(field, str)
            or field not in fields
            or not isinstance(kind, str)
            or kind not in {"denial", "future_requirement", "quotation", "policy"}
        ):
            raise ValueError("Reference-grade context is not qualified")
        digest = _digest(context["sha256"])
        text = fields[field]
        if (
            not contains_reference_grade(text)
            or hashlib.sha256(text.encode()).hexdigest() != digest
        ):
            raise ValueError("Reference-grade context differs from reviewed field")
        if (reader_path, field, kind, digest) not in REVIEWED_REFERENCE_GRADE_CONTEXTS:
            raise ValueError(
                "Reference-grade context is not in the reviewed context registry"
            )
        label = dict(FIELDS)[field]
        if any(item[0] == label for item in reviewed):
            raise ValueError("Reference-grade context field is duplicated")
        reviewed.append((label, kind, text))
    return Qualification(tuple(qualified), tuple(evidence), tuple(reviewed))


def validate_evidence(
    root: Path, qualification: Qualification, *, portal: bool
) -> None:
    """Check exact evidence bytes; portal writers see their owned report subtree."""
    root = root.resolve(strict=True)
    for record in qualification.evidence:
        parts = PurePosixPath(record.path).parts
        if portal and parts[:2] != ("docs", "report"):
            # Root research accounts are checked by the repository-wide consumer.
            continue
        path = root.joinpath(*(parts[2:] if portal else parts))
        current = root
        for part in path.relative_to(root).parts:
            current /= part
            if current.is_symlink():
                raise ValueError("Scientific qualification evidence contains a symlink")
        if (
            not path.is_file()
            or not path.resolve().is_relative_to(root)
            or record.sha256 is not None
            and hashlib.sha256(path.read_bytes()).hexdigest() != record.sha256
        ):
            raise ValueError(
                f"Scientific qualification evidence changed: {record.path}"
            )
