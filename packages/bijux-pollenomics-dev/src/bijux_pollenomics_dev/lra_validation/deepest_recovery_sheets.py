"""Conditional sample-sheet recovery for source-owned detection plans."""

from dataclasses import dataclass
from pathlib import Path

from bijux_pollenomics_dev.lra_validation.deepest_resolution_plan import (
    PlanInput,
    ZeroResolutionPlan,
    checked_zero_resolution_plans,
)


@dataclass(frozen=True, slots=True)
class VariableSeries:
    """One source variable's ordered sample axis and detection states."""

    variable_id: str
    sample_ids: tuple[str, ...]
    states: tuple[bool | None, ...]


@dataclass(frozen=True, slots=True)
class RecoverySheet:
    """A selected physical sheet with explicitly supported zero findings."""

    sheet_id: str
    sample_id: str
    cost: int
    zero_variables: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class SheetPlans:
    """Conditional plans, shared sheet cost and previously observed zeros."""

    plans: tuple[tuple[str, ZeroResolutionPlan], ...]
    sheet_cost: int
    already_zero: tuple[tuple[str, str], ...]
    sheets: tuple[RecoverySheet, ...]


def _canonical(value: object) -> bool:
    return type(value) is str and bool(value) and value == value.strip()


def checked_sheet_zero_plans(
    series: tuple[VariableSeries, ...], sheets: tuple[RecoverySheet, ...], checker: Path
) -> SheetPlans:
    """Plan supplied zero findings without inferring the contents of blank cells.

    A sheet's integer cost is charged once, even when it supplies findings for
    several variables. The caller supplies which cells the sheet supports;
    merely selecting a sheet does not resolve any other unknown. This is a
    conditional calculation, not evidence that the physical sheet exists.
    """
    if (
        not isinstance(series, tuple)
        or not series
        or any(not isinstance(row, VariableSeries) for row in series)
    ):
        raise ValueError("a nonempty retained variable-series tuple is required")
    if not isinstance(sheets, tuple) or any(
        not isinstance(sheet, RecoverySheet) for sheet in sheets
    ):
        raise ValueError("a retained sheet tuple is required")
    by_variable: dict[str, VariableSeries] = {}
    for row in series:
        if (
            not _canonical(row.variable_id)
            or row.variable_id in by_variable
            or not isinstance(row.sample_ids, tuple)
            or not isinstance(row.states, tuple)
            or not row.sample_ids
            or len(row.sample_ids) != len(row.states)
            or any(not _canonical(value) for value in row.sample_ids)
            or len(set(row.sample_ids)) != len(row.sample_ids)
            or any(
                value is not None and type(value) is not bool for value in row.states
            )
        ):
            raise ValueError("each variable requires a unique valid sample axis")
        by_variable[row.variable_id] = row
    selected: dict[str, list[str]] = {key: [] for key in by_variable}
    already: list[tuple[str, str]] = []
    seen_sheets: set[str] = set()
    seen_cells: set[tuple[str, str]] = set()
    total = 0
    for sheet in sheets:
        if (
            not _canonical(sheet.sheet_id)
            or sheet.sheet_id in seen_sheets
            or not _canonical(sheet.sample_id)
            or type(sheet.cost) is not int
            or sheet.cost < 0
            or not isinstance(sheet.zero_variables, tuple)
            or any(not _canonical(key) for key in sheet.zero_variables)
            or len(set(sheet.zero_variables)) != len(sheet.zero_variables)
        ):
            raise ValueError("sheet identities, cost and findings must be valid")
        seen_sheets.add(sheet.sheet_id)
        total += sheet.cost
        if not any(sheet.sample_id in row.sample_ids for row in series):
            raise ValueError("sheet sample is outside the supplied source axes")
        for variable in sheet.zero_variables:
            source_row = by_variable.get(variable)
            cell = (sheet.sample_id, variable)
            if (
                source_row is None
                or sheet.sample_id not in source_row.sample_ids
                or cell in seen_cells
            ):
                raise ValueError("sheet finding has no unique source cell")
            seen_cells.add(cell)
            state = source_row.states[source_row.sample_ids.index(sheet.sample_id)]
            if state is True:
                raise ValueError("zero finding conflicts with an observed positive")
            if state is False:
                already.append(cell)
            else:
                selected[variable].append(sheet.sample_id)
    requests: tuple[PlanInput, ...] = tuple(
        (row.states, row.sample_ids, tuple(selected[row.variable_id])) for row in series
    )
    plans = checked_zero_resolution_plans(requests, checker)
    return SheetPlans(
        tuple((row.variable_id, plan) for row, plan in zip(series, plans, strict=True)),
        total,
        tuple(already),
        sheets,
    )


def source_sheet_zero_plans(
    repository: Path,
    site_id: str,
    variable_ids: tuple[str, ...],
    sheets: tuple[RecoverySheet, ...],
    checker: Path,
) -> dict[str, object]:
    """Bind conditional sheet findings to the retained source inventory."""
    from bijux_pollenomics_dev.lra_validation.deepest_resolution_plan import (
        _source_plan_input,
        _source_readiness,
    )

    if not isinstance(variable_ids, tuple) or not variable_ids:
        raise ValueError("a retained variable identity tuple is required")
    source = _source_readiness(repository)
    series = tuple(
        VariableSeries(variable, sample_ids, states)
        for variable in variable_ids
        for states, sample_ids, _ in (
            _source_plan_input(source, site_id, variable, ()),
        )
    )
    result = checked_sheet_zero_plans(series, sheets, checker)
    return {
        "source_identity": source["source_identity"],
        "site_id": site_id,
        "sheet_cost": result.sheet_cost,
        "already_zero": result.already_zero,
        "sheets": result.sheets,
        "plans": result.plans,
        "assumption": "Only the explicitly specified sheet cells hypothetically resolve to zero.",
        "limitations": "The sheet findings and their costs are caller-supplied, not verified archive evidence; no ecological event is established.",
    }
