"""Account for display precision across a published component table."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
import hashlib
from io import StringIO
import json
from pathlib import Path
from typing import Any

from . import component_precision as precision
from . import component_precision_physical as physical


def _hash(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError(f"Required precision input unavailable: {path}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build(repository: Path) -> dict[str, Any]:
    """Preserve every table row, including unavailable and uncertified results."""
    root = repository.resolve()
    owner = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/component_precision_inventory.py"
    )
    module = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/component_precision.py"
    )
    physical_module = module.with_name("component_precision_physical.py")
    if (
        __file__ is None
        or Path(__file__).resolve() != owner.resolve()
        or precision.__file__ is None
        or Path(precision.__file__).resolve() != module.resolve()
        or physical.__file__ is None
        or Path(physical.__file__).resolve() != physical_module.resolve()
    ):
        raise ValueError("Precision owner is not from the selected checkout")
    table = root / precision.SOURCE / "component-change.csv"
    receipt = root / precision.SOURCE / "receipt.json"
    locked = json.loads((root / "reports/source-lock.json").read_bytes())["sources"]
    hashes = {
        str(path.relative_to(root)): _hash(path)
        for path in (table, receipt, module, physical_module, owner)
    }
    for path in (table, receipt):
        if (
            locked.get(str(path.relative_to(root)))
            != hashes[str(path.relative_to(root))]
        ):
            raise ValueError("Component source differs from source lock")
    if (
        json.loads(receipt.read_bytes())["table_sha256"]
        != hashes[str(table.relative_to(root))]
    ):
        raise ValueError("Component table differs from its receipt")
    rows = list(csv.DictReader(StringIO(table.read_text())))
    identities = set()
    results = []
    for row in rows:
        identity = tuple(
            row[k]
            for k in (
                "comparison",
                "cohort",
                "south_latitude",
                "north_latitude",
                "omitted_grid_id",
                "grid_ids",
            )
        )
        if identity in identities:
            raise ValueError("Duplicate component result identity")
        identities.add(identity)
        result: dict[str, Any] = {
            "identity": list(identity),
            "source_status": row["status"],
            "rounding_status": "source_unavailable",
            "rounding": None,
        }
        if row["status"] == "available":
            displays = {
                key: precision._display(Fraction(row[key])) for key in precision.FIELDS
            }
            try:
                result["rounding"] = precision.joint_rounding(displays)
            except ValueError as error:
                if str(error).startswith("Display intervals do not guarantee"):
                    try:
                        result["rounding"] = physical.joint_physical_rounding(displays)
                    except ValueError as physical_error:
                        if "jointly incompatible" not in str(physical_error):
                            raise
                        result["rounding_status"] = "jointly_incompatible"
                        result["rounding_reason"] = str(physical_error)
                        result["display"] = displays
                    else:
                        result["rounding_status"] = (
                            "certified_conditional_on_display_rule"
                        )
                elif "jointly incompatible" in str(error):
                    result["rounding_status"] = "jointly_incompatible"
                    result["rounding_reason"] = str(error)
                    result["display"] = displays
                else:
                    raise
            else:
                result["rounding_status"] = "certified_conditional_on_display_rule"
        elif row["status"] != "unavailable":
            raise ValueError("Unknown component source status")
        results.append(result)
    if not rows or any(_hash(root / path) != digest for path, digest in hashes.items()):
        raise ValueError("Component input or owner changed during inventory")
    return {
        "schema": "swedish-component-precision-inventory.v1",
        "source_sha256": hashes,
        "units": "endpoint percent; change percentage points",
        "population": "all rows in the retained component-change table; not all Swedish published results",
        "display_rule": "a proposed six-decimal rendering, nearest with exact ties toward positive infinity; not a claim that every existing figure uses this format",
        "limits": {
            "source_rounding": "not quantified by displayed-rounding intervals",
            "numerical_computation": "upstream binary64 weighted calculations not certified",
            "sampling": "unavailable for these summaries",
            "scientific_model": "unquantified; no probabilistic interval is claimed",
            "scenario": "alternative cohorts and omissions are unweighted sensitivities",
        },
        "rows": results,
    }


def main() -> None:
    """Write a reproducible component precision inventory."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, default=Path.cwd())
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = args.repository.resolve()
    output = args.output.resolve()
    if not output.is_relative_to(root) or output.exists():
        raise ValueError("Output must be an absent path inside the repository")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(build(root), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    main()
