"""Bound paired-site support under one model per native collection unit."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import TypedDict


class PairedBounds(TypedDict):
    """Conditional source-site bounds and compatible assignment witnesses."""

    minimum_paired_source_sites: int
    maximum_paired_source_sites: int
    minimum_assignment: dict[str, str] | None
    maximum_assignment: dict[str, str] | None
    scope: str


@dataclass(frozen=True)
class ModelSupport:
    """Endpoint support for a dataset under one native unit/model profile.

    False means no source point under the declared rule, not historical
    absence. None preserves missing or unqualified endpoint evidence.
    """

    dataset_id: str
    site_id: str
    chronology_id: str
    older: bool | None
    younger: bool | None
    collection_unit_id: str

    @property
    def paired(self) -> bool | None:
        """Return endpoint pairing while preserving unknown support."""
        if self.older is False or self.younger is False:
            return False
        if self.older is True and self.younger is True:
            return True
        return None


def _options(rows: Sequence[ModelSupport]) -> dict[str, tuple[ModelSupport, ...]]:
    grouped: dict[str, list[ModelSupport]] = defaultdict(list)
    seen: set[tuple[str, str]] = set()
    owner: dict[str, tuple[str, str]] = {}
    unit_site: dict[str, str] = {}
    for row in rows:
        if not isinstance(row, ModelSupport) or any(
            not isinstance(value, str) or not value
            for value in (
                row.dataset_id,
                row.site_id,
                row.collection_unit_id,
                row.chronology_id,
            )
        ):
            raise ValueError(
                "Dataset, site, collection unit and model identities are required"
            )
        if any(
            value is not None and type(value) is not bool
            for value in (row.older, row.younger)
        ):
            raise ValueError("Endpoint support must be Boolean or unknown")
        if (row.dataset_id, row.chronology_id) in seen:
            raise ValueError("A dataset/model profile is repeated")
        if row.dataset_id in owner and owner[row.dataset_id] != (
            row.site_id,
            row.collection_unit_id,
        ):
            raise ValueError("A dataset has conflicting native owners")
        if (
            row.collection_unit_id in unit_site
            and unit_site[row.collection_unit_id] != row.site_id
        ):
            raise ValueError("A native unit has conflicting site owners")
        seen.add((row.dataset_id, row.chronology_id))
        owner[row.dataset_id] = row.site_id, row.collection_unit_id
        unit_site[row.collection_unit_id] = row.site_id
        grouped[row.dataset_id].append(row)
    if not grouped:
        raise ValueError("A nonempty declared scenario roster is required")
    return {
        dataset: tuple(sorted(options, key=lambda item: item.chronology_id))
        for dataset, options in sorted(grouped.items())
    }


def check_assignment(
    rows: Sequence[ModelSupport], assignment: Mapping[str, str]
) -> dict[str, bool | None]:
    """Check one listed model per dataset and one common model per native unit."""
    options = _options(rows)
    if set(assignment) != set(options):
        raise ValueError("Assignment must choose one model for every dataset")
    sites: dict[str, list[bool | None]] = defaultdict(list)
    unit_choice: dict[str, str] = {}
    for dataset, available in options.items():
        selected = [
            row for row in available if row.chronology_id == assignment[dataset]
        ]
        if len(selected) != 1:
            raise ValueError("Assignment chooses a model outside its dataset")
        row = selected[0]
        if (
            row.collection_unit_id in unit_choice
            and unit_choice[row.collection_unit_id] != row.chronology_id
        ):
            raise ValueError("Datasets in one native unit must share one chronology")
        unit_choice[row.collection_unit_id] = row.chronology_id
        sites[row.site_id].append(row.paired)
    return {
        site: True if True in values else None if None in values else False
        for site, values in sorted(sites.items())
    }


def paired_site_bounds(rows: Sequence[ModelSupport]) -> PairedBounds:
    """Bound site support under complete declared models per native unit.

    Datasets sharing a native unit use the same model. Unknown support yields
    outer bounds without fabricated attainability. Different native units may
    still share an unverified physical core or other scientific constraints;
    no independent-core or unqualified whole-program optimum is asserted.
    """
    options = _options(rows)
    units: dict[str, list[tuple[str, tuple[ModelSupport, ...]]]] = defaultdict(list)
    for dataset, available in options.items():
        units[available[0].collection_unit_id].append((dataset, available))
    by_site: dict[str, list[tuple[list[str], dict[str, bool | None]]]] = defaultdict(
        list
    )
    for _unit, unit_rows in sorted(units.items()):
        rosters = [
            {row.chronology_id for row in available} for _, available in unit_rows
        ]
        if any(roster != rosters[0] for roster in rosters[1:]):
            raise ValueError("Datasets in a native unit have incomplete model rosters")
        options_by_model: dict[str, bool | None] = {}
        for model in sorted(rosters[0]):
            values_for_model = [
                next(row.paired for row in available if row.chronology_id == model)
                for _, available in unit_rows
            ]
            options_by_model[model] = (
                True
                if True in values_for_model
                else None
                if None in values_for_model
                else False
            )
        by_site[unit_rows[0][1][0].site_id].append(
            ([dataset for dataset, _ in unit_rows], options_by_model)
        )
    lower = upper = 0
    minimum: dict[str, str] = {}
    maximum: dict[str, str] = {}
    min_attained = max_attained = True
    for _site, site_units in sorted(by_site.items()):
        mandatory = any(
            all(state is True for state in states.values()) for _, states in site_units
        )
        possible = any(
            any(state is not False for state in states.values())
            for _, states in site_units
        )
        site_has_true = any(
            any(state is True for state in states.values()) for _, states in site_units
        )
        lower += int(mandatory)
        upper += int(possible)
        for datasets, states in site_units:
            false = next((key for key, state in states.items() if state is False), None)
            true = next((key for key, state in states.items() if state is True), None)
            unknown = next(
                (key for key, state in states.items() if state is None), None
            )
            first = next(iter(states))
            if mandatory:
                min_model = first
            elif false is not None:
                min_model = false
            else:
                min_model = first
                min_attained = False
            if true is not None:
                max_model = true
            elif unknown is not None and possible:
                max_model = unknown
                if not site_has_true:
                    max_attained = False
            else:
                max_model = first
            for dataset in datasets:
                minimum[dataset] = min_model
                maximum[dataset] = max_model
    if (
        min_attained
        and sum(value is True for value in check_assignment(rows, minimum).values())
        != lower
    ):
        raise ValueError("Minimum assignment does not attain its stated bound")
    if (
        max_attained
        and sum(value is True for value in check_assignment(rows, maximum).values())
        != upper
    ):
        raise ValueError("Maximum assignment does not attain its stated bound")
    return {
        "minimum_paired_source_sites": lower,
        "maximum_paired_source_sites": upper,
        "minimum_assignment": minimum if min_attained else None,
        "maximum_assignment": maximum if max_attained else None,
        "scope": "conditional_one_model_per_native_unit_unverified_physical_aliases_and_external_constraints",
    }
