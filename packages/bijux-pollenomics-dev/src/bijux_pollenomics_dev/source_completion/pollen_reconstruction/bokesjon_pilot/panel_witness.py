"""Represent the public Bökesjön owner roster and reopened three-taxon product."""

from decimal import Decimal
from fractions import Fraction
from hashlib import sha256
import json
from math import lcm
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra.inputs.lock_custody import prepare_current_request
from bijux_pollenomics.analysis.lra.inputs.validation import validate_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.analysis.lra.outputs.three_taxon_normalization import (
    derive_three_taxon_witness,
)

from . import ancient_three_taxon, sample_contributions, sample_weighting
from .taxa.native import literal_pollen_positions


def _source_ages(
    raw: bytes, *, dataset: int, unit: int, chronology: int
) -> tuple[list[tuple[int, int, Fraction, Fraction]], dict[int, list[dict[str, Any]]]]:
    decoded = json.loads(raw, parse_float=Decimal)
    sites = [
        row["site"]
        for row in decoded["rows"]
        if row["site"]["dataset"]["datasetid"] == dataset
    ]
    if len(sites) != 1 or sites[0]["siteid"] != 28872:
        raise ValueError("Bokesjon site or dataset differs")
    collection = sites[0]["collectionunit"]
    if (
        collection["collectionunitid"] != unit
        or collection["dataset"]["datasetid"] != dataset
    ):
        raise ValueError("Bokesjon collection or dataset differs")
    result = []
    native_datums: dict[int, list[dict[str, Any]]] = {}
    for row in collection["dataset"]["samples"]:
        matches = [age for age in row["ages"] if age.get("chronologyid") == chronology]
        owner = row["sampleid"]
        analysis_unit = row["analysisunitid"]
        if not (
            len(matches) == 1
            and type(owner) is int
            and type(analysis_unit) is int
            and owner > 0
            and analysis_unit > 0
        ):
            raise ValueError("Bokesjon chronological ownership differs")
        age = matches[0]
        point = age["age"]
        if (
            age["agetype"] != "Calibrated radiocarbon years BP"
            or age["ageyounger"] is not None
            or age["ageolder"] is not None
            or type(point) not in {int, Decimal}
        ):
            raise ValueError("Bokesjon requires uncensored reported point ages")
        represented = Fraction(point if type(point) is int else float(point))
        result.append((owner, analysis_unit, Fraction(point), represented))
        native_datums[owner] = row["datum"]
    if len(result) != 52 or len({owner for owner, _, _, _ in result}) != 52:
        raise ValueError("Incomplete Bokesjon required age roster")
    return result, native_datums


def _shift_interval(
    lower: int, upper: int, points: list[Fraction]
) -> tuple[Fraction, Fraction]:
    left = [lower - point for point in points if lower <= point < upper]
    right = [upper - point for point in points if lower <= point < upper]
    if not left:
        raise ValueError("Bokesjon selection contains no witnessed point")
    left.extend(upper - point for point in points if point >= upper)
    right.extend(lower - point for point in points if point < lower)
    return max(left), min(right)


def _owned_ages(
    ages: list[tuple[int, int, Fraction, Fraction]],
) -> tuple[list[dict[str, Any]], dict[str, int], dict[str, list[str]]]:
    lower, upper = sample_contributions.WINDOW
    decimal = [row[2] for row in ages]
    binary64 = [row[3] for row in ages]
    if any(
        (lower <= exact < upper) != (lower <= represented < upper)
        for exact, represented in zip(decimal, binary64, strict=True)
    ):
        raise ValueError("Decimal and binary64 Bokesjon membership differ")
    left_decimal, right_decimal = _shift_interval(lower, upper, decimal)
    left_binary64, right_binary64 = _shift_interval(lower, upper, binary64)
    left, right = max(left_decimal, left_binary64), min(right_decimal, right_binary64)
    if not left <= 0 < right:
        raise ValueError("No common Bokesjon point shift interval contains zero")
    scale = lcm(*(point.denominator for point in (*decimal, *binary64)))
    rows = [
        {
            "sample": owner,
            "unit": unit,
            "decimal": int(exact * scale),
            "binary64": int(represented * scale),
            "selected": lower <= exact < upper,
        }
        for owner, unit, exact, represented in ages
    ]
    window = {
        "scale": scale,
        "lower": lower * scale,
        "upper": upper * scale,
        "shiftLower": int(left * scale),
        "shiftUpper": int(right * scale),
    }
    intervals = {
        "decimal": [str(left_decimal), str(right_decimal)],
        "binary64": [str(left_binary64), str(right_binary64)],
        "common": [str(left), str(right)],
    }
    return rows, window, intervals


def _approved_request(
    repository: Path, samples: list[dict[str, Any]], native: list[list[int]]
) -> str:
    historical = (repository / sample_weighting.REQUEST).read_bytes()
    if sha256(historical).hexdigest() != sample_weighting.REQUEST_SHA256:
        raise ValueError("Bokesjon approved request edition differs")
    base = prepare_current_request(
        json.loads(historical),
        input_root=repository,
        archived_lock=sample_weighting.ARCHIVED_LOCK,
    ).current_request()
    return validate_request(
        ancient_three_taxon.prepare_request(base, samples, native),
        input_root=repository,
    ).sha256


def _owner_counts(
    row: dict[str, Any],
    sample: dict[str, Any],
    panel: list[int],
    datums: list[dict[str, Any]],
) -> dict[str, Any]:
    indexed, admitted = literal_pollen_positions(datums)
    if indexed != admitted:
        raise ValueError("Bokesjon source roster contains unqualified pollen records")
    if any(
        type(item.get("taxonid")) is not int or item["taxonid"] < 0 for item in datums
    ):
        raise ValueError("Bokesjon observation taxon identity differs")
    records = [
        {
            "ordinal": ordinal,
            "taxon": item["taxonid"],
            "pollen": item["value"] if ordinal in admitted else None,
        }
        for ordinal, item in enumerate(datums)
    ]
    return {
        "sample": row["sample"],
        "unit": row["unit"],
        "first": panel[0],
        "second": panel[1],
        "third": panel[2],
        "observed": sample["pollen_N"],
        "observationRows": len(records),
        "pollenRows": len(admitted),
        "records": records,
    }


def reopen_panel(
    repository: Path,
    product: Path,
    manifest_sha256: str,
    *,
    checker: Path | None = None,
) -> dict[str, Any]:
    """Build a complete source-to-result projection from verified physical inputs."""
    result = read_lra_product(
        product,
        expected_manifest_sha256=manifest_sha256,
        native_source_input_root=repository,
        normalization_source_root=repository if checker is not None else None,
        three_taxon_normalization_checker=checker,
    )
    manifest = result.manifest()
    sites = sample_contributions.read_contributions(repository, sites=("BOKE",))[
        "sites"
    ]
    samples = sites["BOKE"]["samples"]
    native = ancient_three_taxon.native_panel(repository)
    if _approved_request(repository, samples, native) != manifest["request_sha256"]:
        raise ValueError(
            "Bokesjon product differs from its approved three-taxon request"
        )
    request_raw = (product / "request.json").read_bytes()
    if sha256(request_raw).hexdigest() != manifest["files"]["request.json"]:
        raise ValueError("Bokesjon product request changed after readback")
    request = json.loads(request_raw)
    projected = derive_three_taxon_witness(
        product, request, repository, expected_member_hashes=manifest["files"]
    )

    filename, size, digest, dataset, unit, chronology = sample_contributions.SOURCES[
        "BOKE"
    ]
    source = repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads" / filename
    raw = sample_contributions._pinned_bytes(source, size, digest)
    ages, datums = _source_ages(raw, dataset=dataset, unit=unit, chronology=chronology)
    rows, window, intervals = _owned_ages(ages)
    selected = [row for row in rows if row["selected"]]
    if [row["sample"] for row in selected] != [
        sample["sample_id"] for sample in samples
    ]:
        raise ValueError("Bokesjon age selection and selected counts differ")
    counts = [
        _owner_counts(row, sample, observed, datums[row["sample"]])
        for row, sample, observed in zip(selected, samples, native, strict=True)
    ]
    panel_records = sum(
        record["pollen"] is not None
        and record["taxon"] in ancient_three_taxon.TAXON_IDS
        for row in counts
        for record in row["records"]
    )
    decimals = list(map(Fraction, projected["reported_decimals"]))
    witness = {
        "site": 28872,
        "collection": unit,
        "dataset": dataset,
        "chronology": chronology,
        "taxa": list(ancient_three_taxon.TAXON_IDS),
        "window": window,
        "ages": rows,
        "counts": counts,
        "observed": sum(row["observed"] for row in counts),
        "observationRows": sum(row["observationRows"] for row in counts),
        "pollenRows": sum(row["pollenRows"] for row in counts),
        "panelRows": panel_records,
        "normalization": projected["checker_request"],
        "reported": [
            {"num": share.numerator, "den": share.denominator} for share in decimals
        ],
    }
    if (
        read_lra_product(
            product,
            expected_manifest_sha256=manifest_sha256,
            native_source_input_root=repository,
        )
        != result
    ):
        raise ValueError("Bokesjon product changed during representative projection")
    return {
        "format": "bokesjon-public-three-taxon-projection.v1",
        "source": {
            "path": source.relative_to(repository).as_posix(),
            "bytes": size,
            "sha256": digest,
        },
        "product": {
            "manifest_sha256": manifest_sha256,
            "calculation_sha256": manifest["scientific_content_sha256"],
            "request_sha256": manifest["request_sha256"],
            "deposition_sha256": manifest["files"]["numerical/deposition_factors.csv"],
            "reconstruction_sha256": manifest["files"]["numerical/reconstruction.csv"],
            "reported_decimals": projected["reported_decimals"],
        },
        "common_point_shift_ranges_bp_half_open": intervals,
        "witness": witness,
    }
