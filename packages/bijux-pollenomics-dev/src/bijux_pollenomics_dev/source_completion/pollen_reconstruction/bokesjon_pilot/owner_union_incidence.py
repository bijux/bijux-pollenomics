"""Check hypothetical shared-grain owner unions against retained source counts."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from . import sample_contributions
from .taxa import native


@dataclass(frozen=True)
class OwnerCounts:
    """One source owner's reported category counts, retaining missing cells."""

    owner: int
    first: int | None
    second: int | None


def _validate(rows: tuple[OwnerCounts, ...], universe: int, max_owners: int) -> None:
    if (
        type(rows) is not tuple
        or len(rows) > 64
        or any(type(row) is not OwnerCounts for row in rows)
        or type(universe) is not int
        or not 0 <= universe <= 256
        or type(max_owners) is not int
        or not 1 <= max_owners <= 256
    ):
        raise ValueError("Owner roster or finite model limits are invalid")
    if any(
        type(row.owner) is not int
        or row.owner <= 0
        or any(
            count is not None and (type(count) is not int or not 0 <= count <= 256)
            for count in (row.first, row.second)
        )
        for row in rows
    ) or len({row.owner for row in rows}) != len(rows):
        raise ValueError("Owner identity or category count is invalid")


def construct_witness(
    rows: tuple[OwnerCounts, ...],
    *,
    universe: int,
    max_owners: int,
    checker: Path,
    groups: tuple[tuple[int, ...], ...] | None = None,
) -> dict[str, Any]:
    """Construct and check one shared-universe completion, if feasible.

    Missing category counts remain unconstrained. The count universe, owner
    overlap and multiplicity are caller-declared hypothetical premises.
    """
    _validate(rows, universe, max_owners)
    executable = checker.resolve(strict=True)
    if not executable.is_file():
        raise ValueError("Checker must resolve to a regular file")
    checker_before = sha256(executable.read_bytes()).hexdigest()
    complete = tuple(
        row.owner for row in rows if row.first is not None and row.second is not None
    )
    if groups is None:
        groups = (complete,) if complete else ()
    if (
        type(groups) is not tuple
        or any(type(group) is not tuple or not group for group in groups)
        or any(type(owner) is not int for group in groups for owner in group)
    ):
        raise ValueError("Complete-owner groups must be nonempty typed tuples")
    grouped = tuple(owner for group in groups for owner in group)
    if len(grouped) != len(set(grouped)) or set(grouped) != set(complete):
        raise ValueError("Groups must partition exactly the fully reported owners")
    group_data = []
    for group in groups:
        pairs = [
            (row.first, row.second)
            for row in rows
            if row.owner in group and row.first is not None and row.second is not None
        ]
        first_sum = sum(a for a, _ in pairs)
        second_sum = sum(b for _, b in pairs)
        owner_lower = sum(max(a, b) for a, b in pairs)
        pooled_lower = max(first_sum, second_sum)
        group_data.append(
            {
                "owners": list(group),
                "firstTotal": first_sum,
                "secondTotal": second_sum,
                "ownerLower": owner_lower,
                "pooledLower": pooled_lower,
                "loss": owner_lower - pooled_lower,
            }
        )
    lower = [max(row.first or 0, row.second or 0) for row in rows]
    upper = [
        universe
        if row.first is None or row.second is None
        else min(universe, row.first + row.second)
        for row in rows
    ]
    total_lower = sum(lower)
    if (
        any(lo > hi for lo, hi in zip(lower, upper, strict=True))
        or total_lower > max_owners * universe
        or universe > sum(upper)
    ):
        raise ValueError("No represented incidence fits the declared universe")
    sizes = list(lower)
    remaining = max(universe, total_lower) - total_lower
    for index, (lo, hi) in enumerate(zip(lower, upper, strict=True)):
        increase = min(hi - lo, remaining)
        sizes[index] += increase
        remaining -= increase
    if remaining:
        raise ValueError("Owner union allocation is incomplete")
    columns: list[list[int]] = [[] for _ in range(universe)]
    encoded = []
    offset = 0
    for row, size in zip(rows, sizes, strict=True):
        members = [(offset + position) % universe for position in range(size)]
        offset += size
        for grain in members:
            columns[grain].append(row.owner)
        first_count = row.first if row.first is not None else size
        second_count = row.second if row.second is not None else size
        first = members[:first_count]
        second = members[size - second_count :]
        encoded.append(
            {
                "owner": row.owner,
                "first": row.first,
                "second": row.second,
                "firstMembers": first,
                "secondMembers": second,
            }
        )
    request = {
        "rows": encoded,
        "columns": columns,
        "maxOwners": max_owners,
        "groups": group_data,
    }
    process = subprocess.run(
        [str(executable)],
        input=json.dumps(request, separators=(",", ":")),
        text=True,
        capture_output=True,
        timeout=60,
        check=False,
    )
    if (process.returncode, process.stdout.strip()) != (
        0,
        "owner-incidence-witness-accepted",
    ):
        raise ValueError("Owner-incidence checker refused the represented witness")
    if sha256(executable.read_bytes()).hexdigest() != checker_before:
        raise ValueError("Owner-incidence checker changed during checking")
    return {
        "checker_sha256": checker_before,
        "owners": encoded,
        "columns": columns,
        "max_owners": max_owners,
        "universe": universe,
        "lower_by_owner": lower,
        "sum_lower": total_lower,
        "complete_owner_groups": group_data,
        "conditional_lower": max(
            max(lower, default=0), (total_lower + max_owners - 1) // max_owners
        ),
    }


def inspect_krag(
    repository: Path,
    *,
    universe: int,
    max_owners: int,
    checker: Path,
    groups: tuple[tuple[int, ...], ...] | None = None,
) -> dict[str, Any]:
    """Bind the hypothetical witness to the maintained KRAG source roster."""
    root = repository.resolve()
    owner_path = Path(sample_contributions.__file__).resolve()
    native_path = Path(native.__file__).resolve()
    if not owner_path.is_relative_to(root) or not native_path.is_relative_to(root):
        raise ValueError("KRAG readers are outside the selected repository")
    owner_before = sha256(owner_path.read_bytes()).hexdigest()
    native_before = sha256(native_path.read_bytes()).hexdigest()
    review = sample_contributions.read_sedge_review(root)
    rows = tuple(
        OwnerCounts(
            row["sample_id"],
            row["cereal_undifferentiated"]["count"],
            row["cereal_type"]["count"],
        )
        for row in review["samples"]
    )
    result = construct_witness(
        rows, universe=universe, max_owners=max_owners, checker=checker, groups=groups
    )
    if (
        sample_contributions.read_sedge_review(root) != review
        or sha256(owner_path.read_bytes()).hexdigest() != owner_before
        or sha256(native_path.read_bytes()).hexdigest() != native_before
    ):
        raise ValueError("KRAG source or reader changed during checking")
    return {
        "source_sha256": review["source_sha256"],
        "protocol_sha256": review["protocol_sha256"],
        "source_reader_sha256": owner_before,
        "native_reader_sha256": native_before,
        "dataset_id": review["dataset_id"],
        "collection_unit_id": review["collection_unit_id"],
        "chronology_id": review["chronology_id"],
        "category_taxon_ids": (427, 1947),
        "window_cal_bp_half_open": review["window_cal_bp_half_open"],
        "source_rows": rows,
        "witness": result,
    }
