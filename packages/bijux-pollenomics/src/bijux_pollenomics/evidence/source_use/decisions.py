"""Bind source-use decisions to native identity, revision, use and review lineage."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
import re

DATA_CLASSES = frozenset(
    {
        "metadata",
        "counts",
        "chronology",
        "derived_cover",
        "maps",
        "coordinates",
        "exports",
    }
)
USES = frozenset({"analysis", "internal", "derivative", "public", "coordinate"})
STATES = frozenset({"allow", "deny", "pending"})
REVIEWER_ROLES = frozenset({"source_custodian", "independent_reviewer"})
_SHA256 = re.compile(r"^[0-9a-f]{64}$")


def _identity(value: object) -> bool:
    return isinstance(value, str) and bool(value) and value == value.strip()


def _digest(value: object) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


@dataclass(frozen=True)
class SourceIdentity:
    """A native source key and exact source/model evidence identities."""

    native_key: str
    source_revision_sha256: str
    evidence_sha256: str

    def __post_init__(self) -> None:
        if (
            not _identity(self.native_key)
            or not _digest(self.source_revision_sha256)
            or not _digest(self.evidence_sha256)
        ):
            raise ValueError(
                "Source use requires a native key and exact SHA-256 identities"
            )


@dataclass(frozen=True)
class UseRequest:
    """One named use of one source data class."""

    source: SourceIdentity
    data_class: str
    use: str
    purpose: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.source, SourceIdentity)
            or not isinstance(self.data_class, str)
            or self.data_class not in DATA_CLASSES
            or not isinstance(self.use, str)
            or self.use not in USES
            or not _identity(self.purpose)
        ):
            raise ValueError("Source-use request scope is invalid")

    @property
    def series(self) -> tuple[str, str, str, str]:
        """Stable decision scope; revisions are evaluated separately."""
        return self.source.native_key, self.data_class, self.use, self.purpose


@dataclass(frozen=True)
class DecisionRecord:
    """Declared decision; the record alone does not authenticate its reviewer."""

    decision_id: str
    request: UseRequest
    state: str
    preparer_id: str
    reviewer_id: str
    reviewer_role: str
    evidence_reference: str
    conditions: tuple[tuple[str, str], ...] = ()
    supersedes: str | None = None

    def __post_init__(self) -> None:
        if (
            not _identity(self.decision_id)
            or not isinstance(self.request, UseRequest)
            or not isinstance(self.state, str)
            or self.state not in STATES
            or not _identity(self.preparer_id)
            or not _identity(self.reviewer_id)
            or not isinstance(self.reviewer_role, str)
            or self.reviewer_role not in REVIEWER_ROLES
            or not _identity(self.evidence_reference)
            or self.preparer_id == self.reviewer_id
            or (
                self.supersedes is not None
                and (
                    not _identity(self.supersedes)
                    or self.supersedes == self.decision_id
                )
            )
            or not isinstance(self.conditions, tuple)
            or any(
                not isinstance(pair, tuple)
                or len(pair) != 2
                or any(not _identity(v) for v in pair)
                for pair in self.conditions
            )
            or len({key for key, _ in self.conditions}) != len(self.conditions)
            or tuple(sorted(self.conditions)) != self.conditions
        ):
            raise ValueError(
                "Source-use decision or independent review lineage is invalid"
            )


@dataclass(frozen=True)
class UseOutcome:
    """A bounded permission result, not an authentication of source rights."""

    allowed: bool
    reason: str
    decision_id: str | None


DecisionVerifier = Callable[[DecisionRecord], bool]


def assess_use(
    request: UseRequest,
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    verify: DecisionVerifier | None = None,
) -> UseOutcome:
    """Refuse unknown, stale, disputed or unverified declarations by default.

    The caller's verifier is the trust boundary for reviewer authority and any
    signature; this module does not authenticate an identity by a text label.
    Conditions must match independently supplied use context. A decision from a
    different source or evidence revision is stale even if it was signed.
    """
    if (
        not isinstance(request, UseRequest)
        or not isinstance(context, Mapping)
        or any(not _identity(k) or not _identity(v) for k, v in context.items())
    ):
        raise ValueError("Source-use context is invalid")
    all_records: dict[str, DecisionRecord] = {}
    for record in records:
        if not isinstance(record, DecisionRecord) or record.decision_id in all_records:
            raise ValueError("Decision identities must be unique")
        all_records[record.decision_id] = record
    successors: dict[str, str] = {}
    for record in records:
        if record.supersedes is None:
            continue
        prior = all_records.get(record.supersedes)
        if prior is None or prior.request.series != record.request.series:
            raise ValueError(
                "Decision supersession references a missing or foreign scope"
            )
        if record.supersedes in successors:
            raise ValueError("Decision supersession forks")
        successors[record.supersedes] = record.decision_id
    for identity in all_records:
        seen: set[str] = set()
        current = identity
        while current in successors:
            if current in seen:
                raise ValueError("Decision supersession contains a cycle")
            seen.add(current)
            current = successors[current]
    relevant = [r for r in records if r.request.series == request.series]
    if not relevant:
        return UseOutcome(False, "no_decision", None)
    heads = [r for r in relevant if r.decision_id not in successors]
    if len(heads) != 1:
        return UseOutcome(False, "ambiguous_decision_history", None)
    chosen = heads[0]
    if chosen.request.source != request.source:
        return UseOutcome(False, "stale_source_or_evidence", chosen.decision_id)
    if chosen.state != "allow":
        return UseOutcome(False, "decision_" + chosen.state, chosen.decision_id)
    if any(context.get(key) != value for key, value in chosen.conditions):
        return UseOutcome(False, "conditions_not_satisfied", chosen.decision_id)
    if verify is None or verify(chosen) is not True:
        return UseOutcome(False, "review_authority_unverified", chosen.decision_id)
    return UseOutcome(True, "verified_declaration", chosen.decision_id)
