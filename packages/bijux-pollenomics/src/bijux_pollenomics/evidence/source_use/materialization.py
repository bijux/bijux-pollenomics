"""Check declared source uses before invoking internal computation."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
import hashlib
from types import MappingProxyType
from typing import Any

from .decisions import (
    DATA_CLASSES,
    DecisionRecord,
    DecisionVerifier,
    SourceIdentity,
    UseRequest,
    assess_use,
)
from .published_license import (
    LicenseVerifier,
    PublishedLicenseGrant,
    assess_published_license,
)


class SourceUseRefusal(ValueError):
    """One or more declared input uses lack an effective decision."""


@dataclass(frozen=True)
class MaterializationPlan:
    """Declared inputs and data classes for a named internal computation.

    An upstream source authority must establish that this roster is complete;
    this value object does not authenticate source content or discover hidden inputs.
    """

    sources: tuple[SourceIdentity, ...]
    data_classes: tuple[str, ...]
    purpose: str

    def __post_init__(self) -> None:
        if (
            not isinstance(self.sources, tuple)
            or not self.sources
            or any(not isinstance(source, SourceIdentity) for source in self.sources)
            or len({source.native_key for source in self.sources}) != len(self.sources)
            or not isinstance(self.data_classes, tuple)
            or not self.data_classes
            or any(
                not isinstance(item, str) or item not in DATA_CLASSES
                for item in self.data_classes
            )
            or len(set(self.data_classes)) != len(self.data_classes)
            or not isinstance(self.purpose, str)
            or not self.purpose
            or self.purpose != self.purpose.strip()
        ):
            raise ValueError("Materialization source plan is incomplete or ambiguous")


_MATERIALIZATION_TOKEN = object()


@dataclass(frozen=True, init=False)
class InternalResult:
    """Private value and its declared source plan; no publication right follows."""

    plan: MaterializationPlan
    _value: Any
    authorities: tuple[DecisionRecord | PublishedLicenseGrant, ...]

    def __init__(
        self,
        plan: MaterializationPlan,
        value: Any,
        *,
        authorities: tuple[DecisionRecord | PublishedLicenseGrant, ...] = (),
        _token: object | None = None,
    ) -> None:
        if _token is not _MATERIALIZATION_TOKEN:
            raise SourceUseRefusal("Internal results must pass the source-use boundary")
        object.__setattr__(self, "plan", plan)
        object.__setattr__(self, "_value", deepcopy(value))
        object.__setattr__(self, "authorities", authorities)

    @property
    def value(self) -> Any:
        """Return a detached value; the private snapshot is not a signature."""
        return deepcopy(self._value)


def _plan_authorities(
    plan: MaterializationPlan,
    data_classes: Sequence[str],
    uses: Sequence[str],
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    verify: DecisionVerifier | None,
    license_grants: Sequence[PublishedLicenseGrant] = (),
    verify_license: LicenseVerifier | None = None,
) -> tuple[DecisionRecord | PublishedLicenseGrant, ...] | None:
    """Return each authenticated authority; any missing source use refuses."""
    if not isinstance(plan, MaterializationPlan) or not data_classes or not uses:
        raise ValueError("Source-use plan requires explicit classes and uses")
    snapshot_records = tuple(records)
    snapshot_grants = tuple(license_grants)
    snapshot_context = dict(context)
    authorities: list[DecisionRecord | PublishedLicenseGrant] = []
    for source in plan.sources:
        for data_class in data_classes:
            for use in uses:
                request = UseRequest(source, data_class, use, plan.purpose)
                decision = assess_use(
                    request, snapshot_records, context=snapshot_context, verify=verify
                )
                if decision.allowed:
                    authorities.append(
                        next(
                            r
                            for r in snapshot_records
                            if r.decision_id == decision.decision_id
                        )
                    )
                    continue
                if decision.reason != "no_decision":
                    return None
                licensed = assess_published_license(
                    request,
                    snapshot_grants,
                    context=snapshot_context,
                    verify=verify_license,
                )
                if not licensed.allowed:
                    return None
                authorities.append(
                    next(
                        g for g in snapshot_grants if g.grant_id == licensed.decision_id
                    )
                )
    return tuple(authorities)


def authorize_plan(
    plan: MaterializationPlan,
    data_classes: Sequence[str],
    uses: Sequence[str],
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    verify: DecisionVerifier | None,
    license_grants: Sequence[PublishedLicenseGrant] = (),
    verify_license: LicenseVerifier | None = None,
) -> bool:
    """Require every declared source/class/use decision, never a union of rights."""
    return (
        _plan_authorities(
            plan,
            data_classes,
            uses,
            records,
            context=context,
            verify=verify,
            license_grants=license_grants,
            verify_license=verify_license,
        )
        is not None
    )


def materialize_internal(
    plan: MaterializationPlan,
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    verify: DecisionVerifier | None,
    load_source: Callable[[SourceIdentity], bytes],
    compute: Callable[[Mapping[str, bytes]], Any],
    license_grants: Sequence[PublishedLicenseGrant] = (),
    verify_license: LicenseVerifier | None = None,
    additional_requirements: tuple[tuple[str, str], ...] = (),
) -> InternalResult:
    """Authorize all inputs, then compute only from exact captured evidence bytes.

    Composite input requires each component's derivative decision in addition to
    analysis and internal use. The source owner must establish roster completeness
    and authenticate source revision; the evidence digest binds immutable bytes
    actually supplied to the computation. A refused plan opens no source.
    """
    uses = (
        ("analysis", "internal", "derivative")
        if len(plan.sources) > 1
        else ("analysis", "internal")
    )
    authorities = _plan_authorities(
        plan,
        plan.data_classes,
        uses,
        records,
        context=context,
        verify=verify,
        license_grants=license_grants,
        verify_license=verify_license,
    )
    if authorities is None:
        raise SourceUseRefusal("Required source-use decision is unavailable or refused")
    if (
        not isinstance(additional_requirements, tuple)
        or any(
            not isinstance(requirement, tuple)
            or len(requirement) != 2
            or not all(isinstance(value, str) for value in requirement)
            for requirement in additional_requirements
        )
        or len(set(additional_requirements)) != len(additional_requirements)
    ):
        raise ValueError("Additional source-use requirements are invalid")
    for data_class, use in additional_requirements:
        extra = _plan_authorities(
            plan,
            (data_class,),
            (use,),
            records,
            context=context,
            verify=verify,
            license_grants=license_grants,
            verify_license=verify_license,
        )
        if extra is None:
            raise SourceUseRefusal(
                "Required source-use decision is unavailable or refused"
            )
        authorities += extra
    captured: dict[str, bytes] = {}
    for source in plan.sources:
        content = load_source(source)
        if (
            not isinstance(content, bytes)
            or hashlib.sha256(content).hexdigest() != source.evidence_sha256
        ):
            raise SourceUseRefusal(
                "Captured source evidence differs from its reviewed identity"
            )
        captured[source.native_key] = content
    return InternalResult(
        plan,
        compute(MappingProxyType(captured)),
        authorities=authorities,
        _token=_MATERIALIZATION_TOKEN,
    )
