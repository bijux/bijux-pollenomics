"""Construct conditional use/open-cover witnesses on one published grid."""

from __future__ import annotations

import csv
from decimal import Decimal
from fractions import Fraction
import hashlib
from io import BytesIO, StringIO
import json
from pathlib import Path
from typing import Any
from zipfile import ZipFile

from bijux_pollenomics.collection.intake import workbooks

from . import openness_partition as partition

SOURCE = Path("data/landclim/normalized/nordic_reveals_temporal_grid_cells.geojson")
PAIRED = Path("reports/science/swedish-landscape-history/paired-source-cells.csv")
ARCHIVE = Path("data/landclim/raw/landclim_ii_reveals_results.zip")
QUALITY = Path("data/landclim/raw/landclim_ii_grid_cell_quality.xlsx")
WORKBOOK_OWNER = Path(
    "packages/bijux-pollenomics/src/bijux_pollenomics/collection/intake/workbooks.py"
)
INPUT_PINS = {
    SOURCE: "2c04cff11aee3ea191540ef00084854402f90ebe8c3b09e0605d22827d29b15e",
    PAIRED: "d460bd6a17dc55b21e6e1c6f213db51ac0cc60b8ac09e95fabb80bdc8c60c03e",
    ARCHIVE: "c585f0691ad95342b8aba083b90fe91dc398f985b6b7fbc19561299389c4fb86",
    QUALITY: "6b805ee27f07d3d047bb785ae5315388b1d3a4b123d510a27f77a86915bc7488",
}
OWNER = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/openness_case.py"
)
PARTITION = Path(
    "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/land_use/openness_partition.py"
)
WINDOWS = ((100, 350), (0, 100))


def _sha(root: Path, path: Path) -> str:
    """Identify a regular source or calculation owner."""
    target = root / path
    if target.is_symlink() or not target.is_file():
        raise ValueError(f"Required regular source is missing: {path}")
    return hashlib.sha256(target.read_bytes()).hexdigest()


def source(root: Path) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Cross-check the two source endpoints on one explicit whole grid."""
    root = root.resolve()
    if (
        Path(__file__).resolve() != (root / OWNER).resolve()
        or Path(partition.__file__).resolve() != (root / PARTITION).resolve()
    ):
        raise ValueError("Loaded openness owner differs from selected checkout")
    if Path(workbooks.__file__).resolve() != (root / WORKBOOK_OWNER).resolve():
        raise ValueError("Loaded workbook reader differs from selected checkout")
    paths = (*INPUT_PINS, OWNER, PARTITION, WORKBOOK_OWNER)
    pins = {str(path): _sha(root, path) for path in paths}
    if any(pins[str(path)] != expected for path, expected in INPUT_PINS.items()):
        raise ValueError("Published source identities differ from frozen inputs")
    source_bytes = (root / SOURCE).read_bytes()
    if hashlib.sha256(source_bytes).hexdigest() != pins[str(SOURCE)]:
        raise ValueError("Source changed before decoding")
    raw = json.loads(source_bytes, parse_float=Decimal)
    paired_bytes = (root / PAIRED).read_bytes()
    if hashlib.sha256(paired_bytes).hexdigest() != pins[str(PAIRED)]:
        raise ValueError("Paired source changed before decoding")
    paired = [
        row
        for row in csv.DictReader(StringIO(paired_bytes.decode("utf-8")))
        if row["grid_id"] == "779"
    ]
    if len(paired) != 2 or {row["window_bp1950"] for row in paired} != {
        "0-100 BP",
        "100-350 BP",
    }:
        raise ValueError("Published paired source roster changed")
    by_label = {row["window_bp1950"]: row for row in paired}
    features: dict[tuple[int, int], dict[str, Any]] = {}
    for feature in raw["features"]:
        props = feature["properties"]
        if (
            props.get("dataset_id") != "937075"
            or str(props.get("parent_grid_record_id")) != "779"
        ):
            continue
        window = (props["time_start_bp"], props["time_end_bp"])
        if window not in WINDOWS:
            continue
        if window in features:
            raise ValueError("Repeated source grid/window")
        features[window] = feature
    if set(features) != set(WINDOWS):
        raise ValueError("Published source grid/window is missing")
    quality_bytes = (root / QUALITY).read_bytes()
    if hashlib.sha256(quality_bytes).hexdigest() != pins[str(QUALITY)]:
        raise ValueError("Quality source changed before decoding")
    quality_rows = workbooks.read_xlsx_sheet_rows_bytes(
        quality_bytes, "GC_quality_by_TW"
    )
    if not quality_rows or quality_rows[0][:5] != [
        "LCGRID_ID",
        "lonDD",
        "latDD",
        "0-100",
        "100-350",
    ]:
        raise ValueError("Published quality axis changed")
    quality = [row for row in quality_rows[1:] if row[0] == "779"]
    if len(quality) != 1 or quality[0][3:5] != ["1", "1"]:
        raise ValueError("Published source quality differs")
    archive_bytes = (root / ARCHIVE).read_bytes()
    if hashlib.sha256(archive_bytes).hexdigest() != pins[str(ARCHIVE)]:
        raise ValueError("Published archive changed before decoding")
    result = []
    for younger, older in WINDOWS:
        feature = features[(younger, older)]
        props = feature["properties"]
        row = by_label[f"{younger}-{older} BP"]
        if (
            props["country"] != "Sweden"
            or props["value_unit"] != "percentage_cover"
            or props["quality_class"] != "high"
            or row["quality"] != "high"
        ):
            raise ValueError("Grid source classification or units changed")
        if feature["geometry"]["coordinates"][0] != [
            [13, 55],
            [14, 55],
            [14, 56],
            [13, 56],
            [13, 55],
        ]:
            raise ValueError("Grid geometry changed")
        archive_name = f"LANDCLIMII.RV.means.JUN2021/TW{1 if younger == 0 else 2}.RV.estimates.jun21.csv"
        with ZipFile(BytesIO(archive_bytes)) as archive:
            if archive.namelist().count(archive_name) != 1:
                raise ValueError("Published source archive member differs")
            archive_rows = list(
                csv.DictReader(StringIO(archive.read(archive_name).decode("utf-8")))
            )
        original = [item for item in archive_rows if item["LCGRID_ID"] == "779"]
        if (
            len(original) != 1
            or original[0]["lonDD"] != "13.5"
            or original[0]["latDD"] != "55.5"
        ):
            raise ValueError("Published source grid ownership differs")
        for name in ("OL", "AL", "Secale", "Cerealia.t"):
            if Decimal(row[name]) != props["reconstruction_values"][name] or Decimal(
                row[name]
            ) != Decimal(original[0][name]):
                raise ValueError("Paired value differs from published source grid")
        ol = Fraction(Decimal(row["OL"])) / 100
        al = Fraction(Decimal(row["AL"])) / 100
        partition.used_fraction_bounds(ol, al)
        identity = f"{younger}-{older} BP"
        source_open = partition.Measure(
            ol, "modeled_open_cover", "fraction", "grid-779", identity, True
        )
        checked_open = partition.Measure(
            Fraction(props["reconstruction_values"]["OL"]) / 100,
            "modeled_open_cover",
            "fraction",
            "grid-779",
            identity,
            True,
        )
        if partition.difference(source_open, checked_open) != 0:
            raise ValueError("Source open-cover identity differs")
        result.append(
            {
                "window_bp": [younger, older],
                "open_fraction": ol,
                "source_cereal_fraction": al,
                "rye_fraction": Fraction(Decimal(row["Secale"])) / 100,
                "other_cereal_type_fraction": Fraction(Decimal(row["Cerealia.t"]))
                / 100,
                "non_cereal_fraction": partition.non_cereal_remainder(ol, al),
                "source_mean_locator": row["mean_locator"],
            }
        )
    if any(_sha(root, Path(path)) != digest for path, digest in pins.items()):
        raise ValueError("Input changed during the source cross-check")
    return result, pins


def build(root: Path) -> dict[str, Any]:
    """Produce source-bound physical allocations and explicit comparison refusals."""
    endpoints, pins = source(root)
    scenarios = {
        "increasing_use": (Fraction(2, 5), Fraction(4, 5)),
        "decreasing_use": (Fraction(4, 5), Fraction(2, 5)),
        "constant_use": (Fraction(2, 5), Fraction(2, 5)),
    }
    result = []
    for name, useds in scenarios.items():
        for endpoint, used in zip(endpoints, useds, strict=True):
            witness = partition.allocate(
                endpoint["open_fraction"], used, endpoint["source_cereal_fraction"]
            )
            result.append(
                {
                    "scenario": name,
                    "window_bp": endpoint["window_bp"],
                    "open_fraction": str(endpoint["open_fraction"]),
                    "cereal_assumed_used": str(endpoint["source_cereal_fraction"]),
                    "non_cereal_open_fraction": str(endpoint["non_cereal_fraction"]),
                    "used_fraction": str(witness.used),
                    "open_in_used": str(witness.open_in_used),
                    "open_in_unused": str(witness.open_in_unused),
                    "used_openness": str(witness.used_openness),
                    "unused_openness": str(witness.unused_openness),
                }
            )
    return {
        "schema_version": "swedish-open-land-use-partition.v1",
        "source_sha256": pins,
        "source": {
            "grid_id": 779,
            "spatial_support": "published whole one-degree cell 13-14 E, 55-56 N; not a Swedish land intersection",
            "windows": "repository source labels in BP relative to 1950; the youngest 0–100 BP label follows original coring support and does not establish a uniform 0 BP surface, common calendar duration or raw sample equivalence",
            "quantity": "modeled percentage cover, not observed pollen percentage or land-use area",
            "license": "PANGAEA 937075 CC BY 4.0",
            "taxonomy_and_overlap": "Published OL includes the AL agricultural/cereal component; the two source cereal taxa are Secale and Cerealia.t (cereal type excluding rye). AL is retained as its own printed source field and is not added to OL. Other grains cannot be resolved individually; neither AL nor either taxon establishes crop area.",
            "endpoint_taxa": [
                {
                    "window_bp": item["window_bp"],
                    "AL_fraction": str(item["source_cereal_fraction"]),
                    "Secale_fraction": str(item["rye_fraction"]),
                    "Cerealia_t_fraction": str(item["other_cereal_type_fraction"]),
                    "AL_minus_taxa_fraction": str(
                        item["source_cereal_fraction"]
                        - item["rye_fraction"]
                        - item["other_cereal_type_fraction"]
                    ),
                }
                for item in endpoints
            ],
            "taxonomy_note": "The source fields' retained decimal residuals are exposed, not silently set to exact zero or treated as ecological differences.",
        },
        "endpoint_used_fraction_bounds": [
            {
                "window_bp": item["window_bp"],
                "lower": str(item["source_cereal_fraction"]),
                "upper": "1",
                "witnesses": [
                    {
                        "used_fraction": str(bound),
                        "open_in_used": str(witness.open_in_used),
                        "open_in_unused": str(witness.open_in_unused),
                        "used_openness": str(witness.used_openness)
                        if witness.used_openness is not None
                        else None,
                        "unused_openness": str(witness.unused_openness)
                        if witness.unused_openness is not None
                        else None,
                    }
                    for bound in partition.used_fraction_bounds(
                        item["open_fraction"], item["source_cereal_fraction"]
                    )
                    for witness in (
                        partition.allocate(
                            item["open_fraction"], bound, item["source_cereal_fraction"]
                        ),
                    )
                ],
                "scope": "sharp physical common-area bounds conditional on the source AL component being nested within both OL and used land; not an ecological or empirical interval",
            }
            for item in endpoints
        ],
        "assumption": "For this conditional exercise, source AL is nested in OL and also assumed to occupy used land. Neither cereal-to-cultivation identity nor extreme ecological allocations are established.",
        "openness_evidence": {
            "used_land": "No source-qualified ecological range is available; physical bounds are [0,1], not an evidence-based plausible interval.",
            "unused_land": "Natural openness is not measured by these modeled cover means; physical bounds are [0,1], including fully open unused land.",
            "uncertainty": "Joint temporal and ecological uncertainty is not supplied. Allocation witnesses are not confidence intervals.",
            "alternatives": [
                "wetland change",
                "disturbance",
                "afforestation",
                "naturally open woodland",
                "browsing",
                "cleared land",
            ],
        },
        "control_results": {
            "equal_openness": str(
                partition.openness_prediction(
                    Fraction(1, 4), Fraction(3, 5), Fraction(3, 5)
                )
            ),
            "overlap_union_bounds": [
                str(value)
                for value in partition.union_bounds(Fraction(3, 5), Fraction(1, 2))
            ],
            "overlap_witnesses": {
                "nested_union": str(
                    partition.union_witness(
                        Fraction(3, 5), Fraction(1, 2), Fraction(1, 2)
                    )
                ),
                "maximum_union": str(
                    partition.union_witness(
                        Fraction(3, 5), Fraction(1, 2), Fraction(1, 10)
                    )
                ),
                "disjoint_union_on_different_feasible_inputs": str(
                    partition.union_witness(Fraction(2, 5), Fraction(1, 2), Fraction(0))
                ),
                "disjoint_3_5_plus_1_2": "infeasible_on_unit_area",
            },
            "management_sensitivity": {
                "scope": "synthetic same-grazing-exposure cases; canopy and open area exhaust used land; not an inferred source relationship",
                "used_fraction": "1/2",
                "unused_openness": "1/5",
                "classes": [
                    {
                        "retained_canopy_fraction_of_used": str(canopy),
                        "open_fraction_of_used": str(1 - canopy),
                        "predicted_whole_area_open_fraction": str(
                            partition.openness_prediction(
                                Fraction(1, 2), 1 - canopy, Fraction(1, 5)
                            )
                        ),
                    }
                    for canopy in (Fraction(4, 5), Fraction(1, 5))
                ],
            },
            "zero_cereal_crop_bounds": [
                str(value)
                for value in partition.crop_fraction_bounds(
                    Fraction(0), Fraction(0), Fraction(1, 2)
                )
            ],
            "inference": "Equal openness at a different used fraction yields the same open fraction. The physical witnesses do not establish ecological plausibility or a unique land-use history.",
        },
        "scenarios": result,
        "support_refusals": {
            "KK10": "the retained native edition is identified, but no matching terrestrial denominator, interval semantics or admitted paired endpoint panel has been established",
            "HYDE": "no admitted matching release, calendar, units or source-use decision",
            "archaeology": "no independent dated land-use record with matched whole-cell and window support",
            "cereal_pollen": "no admitted taxon/denominator-matched raw pollen comparison",
            "pasture": "not directly identified by modeled OL or AL",
        },
        "conditional_research_leads": {
            "abandonment_recovery": {
                "status": "withheld",
                "reason": "source means do not identify dated abandonment, recovery delay or vegetation trajectories; the two unequal source windows cannot establish recovery timing",
            },
            "cross_model_reversal": {
                "status": "withheld",
                "reason": "no permitted cross-source model comparison has matched spatial, temporal and physical support; opposite hypothetical use paths are not a model ranking",
            },
            "linked_regional_extrema": {
                "status": "withheld",
                "reason": "no qualified regional parameter ranges or shared cross-cell constraints are supplied; individual source-grid witnesses do not attain national or linked-parameter extrema",
            },
        },
        "scope": "exact conditional feasibility for modeled endpoint means; not a probability, confidence interval, national estimate or causal finding",
    }
