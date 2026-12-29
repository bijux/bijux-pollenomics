"""Bind modeled area enclosures to the Swedish changing-support comparison."""

from __future__ import annotations

from hashlib import sha256
import json
from math import lcm
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from . import spherical_cells, support_geometry, support_geometry_source
from .inputs import CellWindow
from .support_geometry import Population, compare, latitude_regimes

_SCHEMA = "landclim-changing-support-spherical-certificate.v1"
_FORMAL = (
    "formal/Pollenomics/Statistics/SupportSignReversal.lean",
    "formal/Pollenomics/Commands/Statistics/SupportSignReversal.lean",
)
_VERDICTS = {"strict_reversal": 0, "no_strict_reversal": 1, "unresolved": 2}


def certificate_pins(repository: Path) -> dict[str, str]:
    """Bind the bounded geometry implementation and exact checker sources."""
    directory = Path(__file__).resolve().parent
    modules = (
        Path(__file__),
        Path(str(spherical_cells.__file__)),
        Path(str(support_geometry.__file__)),
        Path(str(support_geometry_source.__file__)),
    )
    owner = (
        repository
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim"
    )
    if directory != owner or any(
        path.resolve(strict=True).parent != owner for path in modules
    ):
        raise ValueError(
            "Geometry certificate code differs from the requested source checkout"
        )
    paths = (*modules, *(repository / file for file in _FORMAL))
    return {
        path.relative_to(repository).as_posix(): sha256(
            read_regular_file(path, max_bytes=512 * 1024)
        ).hexdigest()
        for path in paths
    }


def _bounded_rows(
    cells: tuple[CellWindow, ...],
    transitions: list[dict[str, Any]],
) -> tuple[list[dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    by_key = {(cell.grid_id, cell.younger_bp, cell.older_bp): cell for cell in cells}
    if len(by_key) != len(cells):
        raise ValueError("Duplicate grid/window in geometry certificate")
    checked = []
    witness: dict[str, list[dict[str, Any]]] = {"rows": [], "enclosures": []}
    for transition in transitions:
        older, younger = transition["older_bp"], transition["younger_bp"]
        bands = []
        for band in transition["bands"]:
            old_ids = band["older"]["grid_ids"]
            new_ids = band["younger"]["grid_ids"]
            shared = band["intersection"]["grid_ids"]
            if set(shared) != set(old_ids) & set(new_ids):
                raise ValueError(
                    "Geometry certificate has inconsistent intersection owners"
                )
            sources = (
                (older, old_ids),
                (older, shared),
                (younger, shared),
                (younger, new_ids),
            )
            older_population, shared_older, shared_younger, younger_population = (
                Population.from_cells(by_key[(grid, *window)] for grid in ids)
                for window, ids in sources
            )
            metrics = {}
            for metric in band["metrics"]:
                bounded, verdict = compare(
                    older_population,
                    shared_older,
                    shared_younger,
                    younger_population,
                    metric,
                )
                metrics[metric] = {
                    "enclosures": {
                        name: value.as_strings() if value is not None else None
                        for name, value in bounded.items()
                    },
                    "sign_verdict": verdict,
                }
                if verdict == "unavailable":
                    continue
                intervals = [
                    bounded[name]
                    for name in (
                        "older_mean",
                        "older_intersection_mean",
                        "younger_intersection_mean",
                        "younger_mean",
                        "difference_pp",
                        "within_cell_pp",
                    )
                ]
                a, x, y, b, net, matched = (
                    item for item in intervals if item is not None
                )
                means = [(item.lower + item.upper) / 2 for item in (a, x, y, b)]
                denominator = lcm(*(value.denominator for value in means))
                old, shared_old, shared_new, new = (
                    int(value * denominator) for value in means
                )
                change, paired = new - old, shared_new - shared_old
                witness["rows"].append(
                    {
                        "denominator": denominator,
                        "older": old,
                        "olderShared": shared_old,
                        "youngerShared": shared_new,
                        "younger": new,
                        "net": change,
                        "matched": paired,
                        "support": change - paired,
                        "reversed": (paired > 0 > change) or (change > 0 > paired),
                    }
                )
                denominator = lcm(
                    *(
                        value.denominator
                        for value in (
                            net.lower,
                            net.upper,
                            matched.lower,
                            matched.upper,
                        )
                    )
                )
                witness["enclosures"].append(
                    {
                        "denominator": denominator,
                        "netLower": int(net.lower * denominator),
                        "netUpper": int(net.upper * denominator),
                        "matchedLower": int(matched.lower * denominator),
                        "matchedUpper": int(matched.upper * denominator),
                        "verdict": _VERDICTS[verdict],
                    }
                )
            bands.append(
                {
                    "south_latitude": band["south_latitude"],
                    "north_latitude": band["north_latitude"],
                    "reason": band["reason"],
                    "older": {"grid_ids": old_ids, **older_population.geometry()},
                    "intersection": {"grid_ids": shared, **shared_older.geometry()},
                    "younger": {"grid_ids": new_ids, **younger_population.geometry()},
                    "metrics": metrics,
                }
            )
        checked.append({"older_bp": older, "younger_bp": younger, "bands": bands})
    return checked, witness


def certified_support(
    cells: tuple[CellWindow, ...],
    transitions: list[dict[str, Any]],
    *,
    checker: Path,
    checker_sha256: str,
) -> dict[str, Any]:
    """Check rational sign bounds for the source-owned cell populations."""
    executable = checker.absolute()
    if executable.resolve(strict=True) != executable:
        raise ValueError("Support-sign checker must be a contained executable file")
    if (
        sha256(read_regular_file(executable, max_bytes=128 * 1024**2)).hexdigest()
        != checker_sha256
    ):
        raise ValueError("Support-sign checker identity differs")
    bounded, witness = _bounded_rows(cells, transitions)
    body = json.dumps(witness, sort_keys=True, separators=(",", ":")).encode()
    result = subprocess.run(
        [str(executable)], input=body, capture_output=True, check=False, timeout=30
    )
    if (
        sha256(read_regular_file(executable, max_bytes=128 * 1024**2)).hexdigest()
        != checker_sha256
    ):
        raise ValueError("Support-sign checker changed during evaluation")
    if (result.returncode, result.stdout, result.stderr) != (0, b"accepted\n", b""):
        raise ValueError(
            "Compiled support checker refused the represented geometry bounds"
        )
    return {
        "schema_version": _SCHEMA,
        "area_scope": "Full 1° spherical cells at exact source centres; the modeled sphere uses radius 6371.0088 km.",
        "mean_scope": "Existing represented cover values in percentage points. Unavailable cells contribute no weight.",
        "checker_scope": "The checker validates telescoping for encoded midpoint means and sign verdicts for supplied interval endpoints. Source ownership and analytic area enclosures are checked by the replay.",
        "checker_sha256": checker_sha256,
        "checker_request_sha256": sha256(body).hexdigest(),
        "transitions": bounded,
        "latitude_regimes_58_61": latitude_regimes(cells),
    }
