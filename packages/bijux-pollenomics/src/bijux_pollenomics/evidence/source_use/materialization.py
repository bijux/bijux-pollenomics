"""Check declared source uses before invoking internal computation."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from .decisions import (
    DATA_CLASSES,
    DecisionRecord,
    DecisionVerifier,
    SourceIdentity,
    UseRequest,
    assess_use,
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
    value: Any

    def __init__(
        self, plan: MaterializationPlan, value: Any, *, _token: object | None = None
    ) -> None:
        if _token is not _MATERIALIZATION_TOKEN:
            raise SourceUseRefusal("Internal results must pass the source-use boundary")
        object.__setattr__(self, "plan", plan)
        object.__setattr__(self, "value", value)


def authorize_plan(
    plan: MaterializationPlan,
    data_classes: Sequence[str],
    uses: Sequence[str],
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    verify: DecisionVerifier | None,
) -> bool:
    """Require every declared source/class/use decision, never a union of rights."""
    if not isinstance(plan, MaterializationPlan) or not data_classes or not uses:
        raise ValueError("Source-use plan requires explicit classes and uses")
    for source in plan.sources:
        for data_class in data_classes:
            for use in uses:
                request = UseRequest(source, data_class, use, plan.purpose)
                if not assess_use(
                    request, records, context=context, verify=verify
                ).allowed:
                    return False
    return True


def materialize_internal(
    plan: MaterializationPlan,
    records: Sequence[DecisionRecord],
    *,
    context: Mapping[str, str],
    verify: DecisionVerifier | None,
    load_and_compute: Callable[[], Any],
) -> InternalResult:
    """Check all inputs before any supplied loading or computation callback.

    Composite input requires each component's derivative decision in addition to
    analysis and internal use. This boundary governs only the declared roster;
    the source owner must bind that roster to the actual input before invoking it.
    """
    uses = (
        ("analysis", "internal", "derivative")
        if len(plan.sources) > 1
        else ("analysis", "internal")
    )
    if not authorize_plan(
        plan, plan.data_classes, uses, records, context=context, verify=verify
    ):
        raise SourceUseRefusal("Required source-use decision is unavailable or refused")
    return InternalResult(plan, load_and_compute(), _token=_MATERIALIZATION_TOKEN)
