"""Preserve component-specific panel qualification and missing evidence."""

from dataclasses import dataclass
from typing import Literal

Measurement = Literal["positive", "zero", "unreported", "unmeasured"]
Qualification = Literal["supported", "unsupported", "unknown"]


@dataclass(frozen=True)
class TaxonSupport:
    """Supplied measurement, mapping and response support for one taxon."""

    taxon: str
    measurement: Measurement
    mapping: Qualification
    response: Qualification


@dataclass(frozen=True)
class Component:
    """A named component and the exact taxon axis its model requires."""

    name: str
    required: tuple[str, ...]


@dataclass(frozen=True)
class ComponentDecision:
    """Conditional support and all missing or unsupported requirements."""

    component: str
    requirements_met: bool
    reasons: tuple[tuple[str, str], ...]


def component_decisions(
    components: tuple[Component, ...], support: tuple[TaxonSupport, ...]
) -> tuple[ComponentDecision, ...]:
    """Evaluate each declared axis independently, without imputing missing taxa.

    Supplied support and component axes require independent source and model
    qualification; passing this check is not an empirical identifiability proof.
    """

    def canonical(value: object) -> bool:
        return type(value) is str and bool(value) and value == value.strip()

    if not isinstance(support, tuple) or any(
        not isinstance(row, TaxonSupport) for row in support
    ):
        raise ValueError("a taxon support roster is required")
    if any(not canonical(row.taxon) for row in support) or len(
        {row.taxon for row in support}
    ) != len(support):
        raise ValueError("taxon identities must be canonical and unique")
    for row in support:
        if row.measurement not in (
            "positive",
            "zero",
            "unreported",
            "unmeasured",
        ) or any(
            value not in ("supported", "unsupported", "unknown")
            for value in (row.mapping, row.response)
        ):
            raise ValueError("unknown evidence status")
    by_taxon = {row.taxon: row for row in support}
    if (
        not isinstance(components, tuple)
        or not components
        or any(not isinstance(c, Component) for c in components)
    ):
        raise ValueError("a nonempty component roster is required")
    names: set[str] = set()
    decisions: list[ComponentDecision] = []
    for component in components:
        if (
            not canonical(component.name)
            or component.name in names
            or not isinstance(component.required, tuple)
            or not component.required
            or any(not canonical(x) for x in component.required)
            or len(set(component.required)) != len(component.required)
        ):
            raise ValueError("unique component names and nonempty taxon axes required")
        names.add(component.name)
        reasons: list[tuple[str, str]] = []
        for taxon in component.required:
            selected = by_taxon.get(taxon)
            if selected is None:
                reasons.append((taxon, "no_record"))
                continue
            if selected.measurement not in ("positive", "zero"):
                reasons.append((taxon, selected.measurement))
            if selected.mapping != "supported":
                reasons.append((taxon, "mapping_" + selected.mapping))
            if selected.response != "supported":
                reasons.append((taxon, "response_" + selected.response))
        decisions.append(ComponentDecision(component.name, not reasons, tuple(reasons)))
    return tuple(decisions)
