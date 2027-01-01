"""Bind a point-age REVEALS request to its retained native Neotoma rows."""

from __future__ import annotations

from decimal import Decimal, DecimalException
from functools import lru_cache
import hashlib
import json
import math
from pathlib import Path
from typing import Any

from ....collection.sources.neotoma.client import positive_native_id
from ....core.filesystem import BoundedInputTree
from ..engine.errors import LRARefusal

_MAX_SOURCE_BYTES = 32 * 1024 * 1024
_AGE_TYPES = {
    "calendar_bp": "Calendar years BP",
    "calibrated_bp": "Calibrated radiocarbon years BP",
}


class _SourceFloat(float):
    """Retain a JSON number's decimal token alongside its binary64 value."""

    exact: Decimal

    def __new__(cls, token: str) -> _SourceFloat:
        value = super().__new__(cls, token)
        value.exact = Decimal(token)
        return value


def _unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate source key")
        result[key] = value
    return result


def _exact(value: Any) -> Any:
    return value.exact if isinstance(value, _SourceFloat) else value


@lru_cache(maxsize=1, typed=True)
def _matching_sites(
    raw: bytes, dataset_id: int
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Retain one byte-exact snapshot and only its matching decoded sites.

    The caller still reads, bounds and checks the digest on every validation.
    One raw snapshot (at most 32 MiB) and its selected site remain resident.
    """
    document = json.loads(raw, object_pairs_hook=_unique, parse_float=_SourceFloat)
    matches = [
        row["site"]
        for row in document["rows"]
        if positive_native_id(row["site"]["dataset"]["datasetid"]) == dataset_id
    ]
    if len(matches) != 1:
        raise ValueError("dataset identity is not unique")
    exact_matches = [
        row["site"]
        for row in document["rows"]
        if positive_native_id(_exact(row["site"]["dataset"]["datasetid"])) == dataset_id
    ]
    if len(exact_matches) != 1:
        raise ValueError("exact dataset identity is not unique")
    return matches[0], exact_matches[0]


def validate_point_source(payload: dict[str, Any], root: Path) -> None:
    """Check selected owners, point ages, literal taxon counts and full NISP.

    Repeated pollen/NISP IDs or names in one sample are refused because their
    counting relationship is unresolved; they are not merged or declared to be
    duplicate observations. Distinct non-pollen or non-NISP rows are preserved.
    This authenticates correspondence to retained bytes, not original acquisition,
    chronology uncertainty, parameter applicability or use rights.
    """
    samples = payload["regional"]["samples"]
    if payload["data_kind"] == "synthetic":
        if any(
            sample.get("native_source") is not None
            or sample["age_bounds_status"] != "not_reported"
            for sample in samples
        ):
            raise LRARefusal(
                "invalid_point_source",
                "Synthetic requests cannot declare native source rows or reported bounds",
            )
        return
    sample = samples[0]
    source = sample.get("native_source")
    if source is None or len(samples) != 1:
        raise LRARefusal(
            "invalid_point_source", "One native pooled source declaration is required"
        )
    try:
        ref = next(
            ref
            for ref in payload["evidence"]
            if ref["evidence_id"] == sample["raw_evidence_id"]
        )
        if ref["role"] != "raw_snapshot":
            raise ValueError("raw source role differs")
        path = root / ref["path"]
        with BoundedInputTree(
            path.parent, max_bytes=_MAX_SOURCE_BYTES, max_files=1, selected=path.name
        ) as tree:
            tree.validate()
            raw = tree.read(path, max_bytes=_MAX_SOURCE_BYTES)
            tree.validate()
        if hashlib.sha256(raw).hexdigest() != ref["sha256"]:
            raise ValueError("native bytes differ")
        site, exact_site = _matching_sites(raw, source["dataset_id"])
        unit = site["collectionunit"]
        if (
            str(positive_native_id(site["siteid"])) != sample["site_id"]
            or positive_native_id(unit["collectionunitid"])
            != source["collection_unit_id"]
        ):
            raise ValueError("site or collection unit differs")
        if (
            positive_native_id(site["dataset"]["datasetid"]) != source["dataset_id"]
            or positive_native_id(unit["dataset"]["datasetid"]) != source["dataset_id"]
        ):
            raise ValueError("collection unit dataset differs")
        chronologies = [
            row["chronology"]
            for row in unit["chronologies"]
            if positive_native_id(row["chronology"]["chronologyid"])
            == source["chronology_id"]
        ]
        if (
            len(chronologies) != 1
            or chronologies[0]["chronology"]["modelagetype"]
            != _AGE_TYPES[sample["age_type"]]
        ):
            raise ValueError("collection unit chronology differs")
        rows = unit["dataset"]["samples"]
        exact_rows = exact_site["collectionunit"]["dataset"]["samples"]
        if len(source["taxon_ids"]) != len(payload["taxa"]) or len(
            source["sample_ids"]
        ) != len(sample["age_points_bp"]):
            raise ValueError("native axes differ")
        bounds = sample.get("reported_age_bounds_bp")
        if bounds is not None and len(bounds) != len(source["sample_ids"]):
            raise ValueError("native age bounds axis differs")
        window = next(
            row
            for row in payload["temporal_matching"]["bins"]
            if row["bin_id"] == sample["bin_id"]
        )
        eligible = []
        exact_ages_by_sample: dict[int, dict[str, Any]] = {}
        seen = set()
        for owner, exact_owner in zip(rows, exact_rows, strict=True):
            native_id = positive_native_id(owner["sampleid"])
            if native_id in seen:
                raise ValueError("native sample identities are invalid or duplicated")
            seen.add(native_id)
            if _exact(exact_owner["sampleid"]) != native_id:
                raise ValueError("exact sample identity differs")
            ages = [
                age
                for age in owner["ages"]
                if positive_native_id(age["chronologyid"]) == source["chronology_id"]
            ]
            if len(ages) != 1 or ages[0]["agetype"] != _AGE_TYPES[sample["age_type"]]:
                raise ValueError("point-window cohort has an unknown chronology")
            point = ages[0]["age"]
            if (
                isinstance(point, bool)
                or not isinstance(point, (int, float))
                or not math.isfinite(point)
            ):
                raise ValueError("point-window cohort has an invalid age")
            exact_ages = [
                age
                for age in exact_owner["ages"]
                if positive_native_id(_exact(age["chronologyid"]))
                == source["chronology_id"]
            ]
            if len(exact_ages) != 1:
                raise ValueError("exact chronology identity differs")
            exact_ages_by_sample[native_id] = exact_ages[0]
            exact_point = _exact(exact_ages[0]["age"])
            if (
                isinstance(exact_point, bool)
                or not isinstance(exact_point, (int, Decimal))
                or not Decimal(exact_point).is_finite()
            ):
                raise ValueError("point-window cohort has an invalid exact age")
            # Use the request number's canonical JSON decimal spelling. The
            # native source decimal is never narrowed before membership.
            younger = Decimal(str(window["younger_bp"]))
            older = Decimal(str(window["older_bp"]))
            if younger <= Decimal(exact_point) < older:
                eligible.append(native_id)
        if set(eligible) != set(source["sample_ids"]):
            raise ValueError("native point-window membership differs")
        counts = [0] * len(payload["taxa"])
        full_nisp = 0
        for index, (sample_id, point) in enumerate(
            zip(source["sample_ids"], sample["age_points_bp"], strict=True)
        ):
            owners = [row for row in rows if row["sampleid"] == sample_id]
            if len(owners) != 1:
                raise ValueError("native sample identity is not unique")
            owner = owners[0]
            ages = [
                age
                for age in owner["ages"]
                if positive_native_id(age["chronologyid"]) == source["chronology_id"]
            ]
            if (
                len(ages) != 1
                or ages[0]["age"] != point
                or ages[0]["agetype"] != _AGE_TYPES[sample["age_type"]]
            ):
                raise ValueError("point age differs")
            native_bounds = [ages[0].get("ageyounger"), ages[0].get("ageolder")]
            exact_age = exact_ages_by_sample[sample_id]
            exact_native_bounds = [
                _exact(exact_age.get("ageyounger")),
                _exact(exact_age.get("ageolder")),
            ]
            if bounds is not None:
                if any(
                    isinstance(value, bool)
                    or not isinstance(value, (int, Decimal))
                    or not Decimal(value).is_finite()
                    for value in exact_native_bounds
                ):
                    raise ValueError("invalid native point age bounds")
                exact_point = Decimal(_exact(exact_age["age"]))
                if (
                    not Decimal(exact_native_bounds[0])
                    <= exact_point
                    <= Decimal(exact_native_bounds[1])
                ):
                    raise ValueError("native point lies outside reported bounds")
            if bounds is None:
                if native_bounds != [None, None]:
                    raise ValueError("point age or missing bounds differ")
            else:
                younger, older = bounds[index]
                if (
                    not math.isfinite(younger)
                    or not math.isfinite(older)
                    or not younger <= point <= older
                    or any(
                        isinstance(value, bool) or not isinstance(value, (int, float))
                        for value in native_bounds
                    )
                    or native_bounds != [younger, older]
                ):
                    raise ValueError("reported age bounds differ")
            for cell in owner["datum"]:
                element = cell["element"]
                elementtype = cell.get("elementtype")
                if (
                    elementtype is not None
                    and (element == "pollen" or elementtype == "pollen")
                    and element != elementtype
                ):
                    raise ValueError("contradictory native pollen element fields")
            pollen = [
                cell
                for cell in owner["datum"]
                if cell["element"] == "pollen" and cell["units"] == "NISP"
            ]
            for cell in pollen:
                if cell.get("taxonid") is not None:
                    try:
                        positive_native_id(cell["taxonid"])
                    except ValueError as exc:
                        raise ValueError(
                            "Invalid native pollen taxon identity"
                        ) from exc
            if len({cell.get("taxonid") for cell in pollen}) != len(pollen) or len(
                {cell.get("variablename") for cell in pollen}
            ) != len(pollen):
                raise ValueError(
                    "ambiguous native pollen identities within a sample; counting relationship is unresolved"
                )
            for cell in pollen:
                value = cell["value"]
                if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                    raise ValueError("invalid native pollen count")
                full_nisp += value
            for index, (taxon_id, label) in enumerate(
                zip(source["taxon_ids"], payload["taxa"], strict=True)
            ):
                cells = [cell for cell in pollen if cell["taxonid"] == taxon_id]
                if len(cells) != 1 or cells[0]["variablename"] != label:
                    raise ValueError("literal taxon cell missing or ambiguous")
                counts[index] += cells[0]["value"]
        if counts != sample["counts"] or full_nisp != source["full_pollen_nisp"]:
            raise ValueError("native counts or full pollen denominator differ")
    except (
        OSError,
        DecimalException,
        ValueError,
        KeyError,
        TypeError,
        OverflowError,
        StopIteration,
    ) as exc:
        raise LRARefusal("invalid_point_source", str(exc)) from exc
