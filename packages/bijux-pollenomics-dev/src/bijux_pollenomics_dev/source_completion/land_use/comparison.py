"""Retain Swedish pollen and land-use requests with explicit support losses."""

from __future__ import annotations

import argparse
import csv
from decimal import Decimal
import hashlib
from io import StringIO
import json
import math
from pathlib import Path
from typing import Any, Literal

from bijux_pollenomics.collection.sources.kk10.authority import SOURCE_SHA256
from bijux_pollenomics_dev.landscape_history.landclim import aggregation

from . import native_window_support, temporal_inventory
from .ancestry import account as ancestry_account
from .ancestry import graph as ancestry_graph

_SELF = "bijux_pollenomics_dev.source_completion.land_use.comparison"
_REPORT = Path("reports/science/swedish-landscape-history/land-use-comparison")
_NATIVE = _REPORT / "native-window-support.json"
_TEMPORAL = Path(
    "reports/science/swedish-landscape-history/temporal-support/eligibility.json"
)
_RECENT = Path(
    "reports/science/swedish-landscape-history/represented-cells/receipt.json"
)
_PINS = {
    _NATIVE: "69bb210668848c3421260f9674ab741170403287ae50aed32132f9c0c72a16bc",
    _TEMPORAL: "ef81a02a248bdd7dc54a8dd992858e40adb5851e3e2a62a44ad45d30ca345f99",
    _RECENT: "a809140306c75061a54afcf75ab8920c83344503bb270656c43e027a1a3de575",
}


def _hash(path: Path) -> str:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Required comparison input is unavailable")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def require_identical_keys(expected: set[str], actual: set[str]) -> None:
    """Refuse equal-sized but different source cohorts."""
    if expected != actual:
        raise ValueError("Comparison support identities differ")


def support_decision(
    *,
    left_window: tuple[int, int],
    right_window: tuple[int, int],
    left_mask: str,
    right_mask: str,
    available: bool,
) -> str:
    """Compare declared support labels without authorizing a numerical comparison.

    Matching caller-supplied labels does not establish datum, physical mask,
    calendar provenance or a common scientific estimand.
    """
    if (
        type(available) is not bool
        or not left_mask
        or not right_mask
        or left_window[0] >= left_window[1]
        or right_window[0] >= right_window[1]
    ):
        raise ValueError("Comparison support must be explicit and valid")
    if not available:
        return "unavailable_match"
    if left_window != right_window:
        return "different_time_support"
    if left_mask != right_mask:
        return "different_spatial_support"
    return "declared_support_labels_match_unverified"


def direction(
    values: tuple[
        float | None | Literal["unresolved"],
        float | None | Literal["unresolved"],
        float | None | Literal["unresolved"],
    ],
) -> tuple[str, str, str]:
    """Classify synthetic directions, keeping missing and unresolved distinct."""

    def one(value: float | None | Literal["unresolved"]) -> str:
        if value is None:
            return "missing"
        if value == "unresolved":
            return "unresolved"
        if not math.isfinite(value):
            raise ValueError("Direction requires finite values")
        return "increase" if value > 0 else "decrease" if value < 0 else "tie"

    return one(values[0]), one(values[1]), one(values[2])


def transition_areas(
    rows: list[
        tuple[
            str,
            float,
            tuple[
                float | None | Literal["unresolved"],
                float | None | Literal["unresolved"],
                float | None | Literal["unresolved"],
            ],
        ]
    ],
) -> dict[tuple[str, str, str], float]:
    """Count each declared grid once within a direction partition."""
    seen: set[str] = set()
    groups: dict[tuple[str, str, str], list[float]] = {}
    for grid, area, values in rows:
        if not grid or grid in seen or not math.isfinite(area) or area <= 0:
            raise ValueError("Transition grid identity or area is invalid")
        seen.add(grid)
        groups.setdefault(direction(values), []).append(area)
    return {key: math.fsum(areas) for key, areas in groups.items()}


def build(repository: Path) -> dict[str, Any]:
    """Build a source-bound request table without unqualified model differences."""
    root = repository.resolve()
    own = (
        root / "packages/bijux-pollenomics-dev/src" / (_SELF.replace(".", "/") + ".py")
    )
    if (
        __file__ is None
        or own.is_symlink()
        or Path(__file__).resolve() != own.resolve()
    ):
        raise ValueError("Loaded comparison owner differs from selected checkout")
    owner_sha = _hash(own)
    aggregation_path = (
        root
        / "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/landscape_history/landclim/aggregation.py"
    )
    if (
        aggregation.__file__ is None
        or aggregation_path.is_symlink()
        or Path(aggregation.__file__).resolve() != aggregation_path.resolve()
    ):
        raise ValueError("Loaded area-weight owner differs from selected checkout")
    aggregation_sha = _hash(aggregation_path)
    ancestry = ancestry_account.review(root)
    ancestry_rows = {
        (row["left"], row["right"]): row for row in ancestry["comparisons"]
    }
    if len(ancestry_rows) != len(ancestry["comparisons"]):
        raise ValueError("Repeated source-ancestry comparison")
    validation = {}
    for source in ("local_native_kk10", "hyde_retained"):
        row = ancestry_rows[("landclim_937075", source)]
        decision = ancestry_graph.Assessment(
            row["lineage_decision"],
            tuple(row["shared_nodes"]),
            tuple(row["unresolved_nodes"]),
        )
        validation[source] = ancestry_graph.validation_disposition(
            decision, matched_support=False
        )
    for name, expected in _PINS.items():
        if _hash(root / name) != expected:
            raise ValueError("A retained comparison source identity differs")
    temporal = temporal_inventory.build(root)
    if temporal != json.loads((root / _TEMPORAL).read_bytes()):
        raise ValueError("Retained temporal inventory does not replay")
    history = json.loads((root / temporal_inventory.HISTORY_RECEIPT).read_bytes())
    history_rows = {
        (row["grid_id"], row["younger_bp"], row["older_bp"]): row
        for values in history["histories"].values()
        for row in values
    }
    native = json.loads((root / _NATIVE).read_bytes())
    native_window_support._verify_input_hashes(root, native["input_sha256"])
    if (
        native["native_source_sha256"] != SOURCE_SHA256
        or native["spatial_receipt_sha256"] != native_window_support._SPATIAL_SHA
    ):
        raise ValueError("Native source or spatial receipt identity differs")
    native_owners = native_window_support._owners(root)
    if native["owner_sha256"] != native_owners:
        raise ValueError("Native support owner identity differs")
    native_rows = {
        (r["grid_id"], r["younger_bp"], r["older_bp"]): r for r in native["rows"]
    }
    temporal_rows = {
        (r["grid_id"], r["younger_bp"], r["older_bp"]): r for r in temporal["rows"]
    }
    if (
        len(native_rows) != 650
        or len(temporal_rows) != 650
        or len(history_rows) != 650
        or native_rows.keys() != temporal_rows.keys()
        or history_rows.keys() != temporal_rows.keys()
    ):
        raise ValueError("Native and pollen source keys differ")
    rows = []
    for key in sorted(temporal_rows, key=lambda item: (int(item[0]), item[1], item[2])):
        pollen, source = temporal_rows[key], native_rows[key]
        labels = pollen["native_integer_labels"]
        if (
            labels != source["source_point_labels"]
            or source["valid_pixel_years"] + source["missing_pixel_years"]
            != labels * 144
        ):
            raise ValueError("Native temporal support does not reconcile")
        reasons = []
        if pollen["pollen_status"] != "eligible":
            reasons.append("pollen_" + pollen["pollen_status"])
        if pollen["native_label_status"] != "complete_labels":
            reasons.append("kk10_" + pollen["native_label_status"])
        if source["missing_pixel_years"]:
            reasons.append("kk10_missing_pixel_years")
        reasons.extend(
            (
                "kk10_interval_mean_unqualified",
                "native_datum_and_land_mask_unqualified",
                "different_vegetation_and_land_use_estimands",
                "hyde_release_rights_support_unqualified",
            )
        )
        rows.append(
            {
                **pollen,
                "pollen_source_id": "landclim_937075",
                "pollen_quality": history_rows[key]["quality"],
                "pollen_mean_source_locator": history_rows[key]["mean_source_locator"],
                "kk10_source_id": "kk10_871369",
                "hyde_source_id": "hyde_unresolved",
                "native_valid_pixel_years": source["valid_pixel_years"],
                "native_missing_pixel_years": source["missing_pixel_years"],
                "comparison_status": "unavailable",
                "independent_validation": dict(validation),
                "support_decision": support_decision(
                    left_window=(key[1], key[2]),
                    right_window=(key[1], key[2]),
                    left_mask="published_landclim_grid",
                    right_mask="kk10_datum_and_terrestrial_support_unqualified",
                    available=False,
                ),
                "reasons": reasons,
                "kk10_matched_value": None,
                "hyde_matched_value": None,
                "cross_source_difference": None,
            }
        )
    by_key = {(r["grid_id"], r["younger_bp"], r["older_bp"]): r for r in rows}
    grids = {r["grid_id"] for r in rows}
    pair_ids = sorted(
        (
            g
            for g in grids
            if by_key[g, 100, 350]["pollen_status"]
            == by_key[g, 350, 700]["pollen_status"]
            == "eligible"
        ),
        key=int,
    )
    pairs = []
    for grid in pair_ids:
        younger, older = by_key[grid, 100, 350], by_key[grid, 350, 700]
        delta = Decimal(younger["modeled_OL_percent"]) - Decimal(
            older["modeled_OL_percent"]
        )
        pairs.append(
            {
                "grid_id": grid,
                "latitude": float(younger["latitude"]),
                "younger_ol_percent": younger["modeled_OL_percent"],
                "older_ol_percent": older["modeled_OL_percent"],
                "change_pp": str(delta),
                "comparison_status": "unavailable",
            }
        )
    denominator = math.fsum(aggregation.cell_area_km2(row["latitude"]) for row in pairs)
    weighted = (
        math.fsum(
            aggregation.cell_area_km2(row["latitude"]) * float(row["change_pp"])
            for row in pairs
        )
        / denominator
        if denominator
        else None
    )
    long_ids = {
        grid
        for grid in grids
        if all(
            by_key[grid, lower, upper]["pollen_status"] == "eligible"
            for lower, upper in temporal_inventory.WINDOWS
            if lower >= 100 and upper <= 7700
        )
    }
    recent = json.loads((root / _RECENT).read_bytes())
    recent_ids = set(recent["cohorts"]["fixed_recent"]["grid_ids"])
    if (
        len(pair_ids) != 25
        or len(long_ids) != 21
        or len(recent_ids) != 21
        or "932" not in long_ids
        or "1128" in long_ids
        or "1128" not in recent_ids
        or "932" in recent_ids
    ):
        raise ValueError("Published cohort identities differ")
    candidates = [
        r
        for r in rows
        if r["native_label_status"] == "complete_labels"
        and r["pollen_status"] == "eligible"
    ]
    if (
        len(candidates) != 400
        or sum(r["native_missing_pixel_years"] == 0 for r in candidates) != 208
    ):
        raise ValueError("Native candidate accounting differs")
    if (
        _hash(own) != owner_sha
        or _hash(aggregation_path) != aggregation_sha
        or native_window_support._owners(root) != native_owners
        or any(_hash(root / name) != digest for name, digest in _PINS.items())
        or ancestry_account.review(root) != ancestry
    ):
        raise ValueError("Comparison source changed during analysis")
    native_window_support._verify_input_hashes(root, native["input_sha256"])
    return {
        "schema": "swedish-pollen-land-use-comparison.v1",
        "source_sha256": {str(k): v for k, v in _PINS.items()},
        "owner_sha256": {"comparison": owner_sha, "area_weight": aggregation_sha},
        "source_frame": "26 published whole-degree LandClim grid cells by 25 source windows",
        "sources": {
            "landclim_937075": {
                "doi": "10.1594/PANGAEA.937075",
                "scenario": "published regional REVEALS",
                "variables": "OL and AL modeled vegetation",
                "unit": "percentage cover",
                "reference": "published whole-degree source grid cell",
                "calendar": "published calibrated BP window",
            },
            "kk10_871369": {
                "doi": "10.1594/PANGAEA.871369",
                "scenario": "original KK10",
                "variables": "land_use",
                "unit": "fraction",
                "reference": "native five-arcminute whole cell",
                "calendar": "annual BP point labels; interval meaning unqualified",
            },
            "hyde_unresolved": {
                "doi": None,
                "scenario": None,
                "variables": None,
                "unit": None,
                "reference": None,
                "calendar": "unavailable pending exact release and use decisions",
            },
        },
        "matching_rules": [
            "LandClim OL and AL are modeled vegetation estimates, not raw pollen; AL is contained in OL.",
            "KK10 is modeled whole-pixel land-use fraction, not cereal or observed vegetation.",
            "The native coordinate datum, terrestrial mask and annual interval meaning remain unqualified.",
            "HYDE release, rights, country codes and common physical and temporal support remain unqualified.",
            "No source-specific mapping justifies cross-source numerical differences or independent validation.",
        ],
        "coverage": {
            "requests": len(rows),
            "pollen_numeric_label_candidates": len(candidates),
            "native_complete_pixel_year_candidates": 208,
            "native_missing_pixel_year_candidates": 192,
            "matched_multi_source_rows": 0,
        },
        "pollen_only_pair": {
            "younger_window_bp": [100, 350],
            "older_window_bp": [350, 700],
            "grid_ids": pair_ids,
            "matched_source_grid_ids": [],
            "lost_grid_ids": pair_ids,
            "area_weighted_change_pp": weighted,
            "matched_model_change_pp": None,
            "pairs": pairs,
        },
        "long_series": {
            "grid_ids": sorted(long_ids, key=int),
            "recent_fixed_grid_ids": sorted(recent_ids, key=int),
            "only_long": sorted(long_ids - recent_ids, key=int),
            "only_recent": sorted(recent_ids - long_ids, key=int),
            "matched_source_grid_ids": [],
        },
        "source_ancestry": "LandClim versus the admitted native KK10 and unresolved HYDE inputs has unqualified ancestry; study-level OpenLand shared REVEALS and standard-KK10 ancestry is not evidence of native row identity.",
        "ancestry_source_sha256": ancestry["source_sha256"],
        "validation_design": {
            "requested_grid_windows": len(rows),
            "verified_untouched_validation_rows": 0,
            "actual_prior_exposure": "unknown_not_inferred_from_missing_provenance",
            "status": "withheld_no_prospective_reference_or_matched_panel_established",
        },
        "rows": rows,
    }


def render_csv(pairs: list[dict[str, Any]]) -> str:
    """Render the source-only numeric companion without adding model values."""
    out = StringIO(newline="")
    fields = [
        "grid_id",
        "latitude",
        "older_ol_percent",
        "younger_ol_percent",
        "change_pp",
        "comparison_status",
    ]
    writer = csv.DictWriter(out, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    writer.writerows(pairs)
    return out.getvalue()


def render_svg(pairs: list[dict[str, Any]]) -> str:
    """Render pollen-derived source changes with a visibly unavailable model panel."""
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 700 680" role="img" aria-labelledby="title desc">',
        '<title id="title">Published modeled open-land changes by grid</title>',
        '<desc id="desc">Pollen-derived source changes only; no matched land-use panel is available.</desc>',
        '<rect width="700" height="680" fill="white"/><text x="20" y="24" font-size="17">Modeled OL change, 100–350 minus 350–700 BP (pp)</text>',
        '<line x1="350" y1="40" x2="350" y2="600" stroke="black"/>',
    ]
    for index, row in enumerate(pairs):
        value = float(row["change_pp"])
        y = 45 + index * 21
        width = min(abs(value) * 4, 280)
        x = 350 if value >= 0 else 350 - width
        parts.append(
            f'<text x="20" y="{y + 11}" font-size="11">{row["grid_id"]}</text><rect x="{x:.3f}" y="{y}" width="{width:.3f}" height="12" fill="#245b73"/><text x="640" y="{y + 11}" font-size="10">{value:.2f}</text>'
        )
    parts.append(
        '<text x="20" y="650" font-size="14">Matched KK10/HYDE comparison unavailable: 0 of 25 pairs.</text></svg>'
    )
    return "\n".join(parts) + "\n"


def main() -> None:
    """Write a new numerical table and pollen-only figure under artifacts."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root, output = args.repository.resolve(), args.output.resolve()
    if not output.is_relative_to(root / "artifacts") or output.exists():
        raise ValueError("Output must be a new directory under repository artifacts")
    result = build(root)
    output.mkdir(parents=True)
    (output / "comparison.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n"
    )
    (output / "pollen-pairs.csv").write_text(
        render_csv(result["pollen_only_pair"]["pairs"])
    )
    (output / "pollen-pairs.svg").write_text(
        render_svg(result["pollen_only_pair"]["pairs"])
    )


if __name__ == "__main__":
    main()
