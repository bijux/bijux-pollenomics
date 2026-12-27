"""Retain complete native sample frames without imputing absent pollen cells."""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any

from bijux_pollenomics.collection.sources.neotoma.chronology.quality import (
    SOURCE_PROFILE,
)
from bijux_pollenomics.collection.sources.neotoma.chronology.source_support import (
    _number,
    _unit_contradiction,
)

from ...swedish_source_use.neotoma_json import decode_neotoma_source
from ...swedish_source_use.purposes import OBSERVED_PROFILES

OWNER_FIELDS = (
    "sample_id",
    "dataset_id",
    "collection_unit_id",
    "site_id",
    "country_code",
)
CLASS_REASONS = {
    "rye": "unresolved_source_taxon_definition_under_2118",
    "other_cereal_type": "unresolved_source_taxon_definition_under_2118",
    "open_vegetation": "unresolved_source_taxon_definition_under_2118_and_2135",
}


def sample_support(sample: dict[str, Any]) -> dict[str, Any]:
    """Use the documented provider cm contract, refusing explicit contradictions."""
    source = sample.get("source_sample_support")
    fields = decode_neotoma_source(source) if isinstance(source, str) else None
    empty = {"depth": None, "depth_unit": None, "source_sample_ordinal": None}
    if sample["source_use_status"] != "permitted":
        return {**empty, "depth_status": "source_count_use_refused"}
    if fields is None:
        return {**empty, "depth_status": "source_support_use_unavailable"}
    if not isinstance(fields, dict):
        raise ValueError("Profile sample support is not an object")
    payload = {
        key: value["value"]
        for key, value in fields.items()
        if isinstance(value, dict) and value.get("present") is True
    }
    ordinal = fields.get("source_sample_ordinal")
    if type(ordinal) is not int or ordinal < 0:
        return {**empty, "depth_status": "native_sample_order_unavailable"}
    if _unit_contradiction({"source_payload": payload}):
        return {
            **empty,
            "source_sample_ordinal": ordinal,
            "depth_status": "explicit_depth_unit_contradiction",
        }
    native_depth = payload.get("depth")
    depth: int | float | Decimal | None
    reason: str | None
    if isinstance(native_depth, Decimal) and native_depth.is_finite():
        depth, reason = native_depth, None
    else:
        depth, reason = _number(native_depth, "source_depth")
    if reason:
        return {**empty, "source_sample_ordinal": ordinal, "depth_status": reason}
    return {
        "depth": depth,
        "depth_unit": "cm",
        "source_sample_ordinal": ordinal,
        "depth_status": "documented_provider_cm_midpoint",
        "unit_basis": "explicit_native_cm"
        if any(
            payload.get(key) is not None
            for key in ("depthunits", "depthunit", "depth_unit", "depth_units")
        )
        else SOURCE_PROFILE["name"],
    }


def measurement_status(row: dict[str, Any]) -> str:
    """Zero requires an explicit source numeric occurrence, never an absent row."""
    if row["source_use_status"] != "permitted":
        return "source_use_blocked"
    if row.get("native_pollen_status") != "literal_source_pollen":
        return "not_literal_source_pollen"
    value = row.get("exact_numeric_value")
    if not isinstance(value, str):
        return "source_value_unavailable"
    try:
        number = Decimal(value)
    except InvalidOperation:
        return "source_value_unavailable"
    if not number.is_finite() or number < 0:
        return "source_value_unavailable"
    return "reported_zero" if number == 0 else "reported_positive"


def build_profiles(counts: dict[str, Any]) -> dict[str, Any]:
    """Every registered site receives tables and a reason for each unavailable axis.

    The complete native pollen vocabulary is displayed; this does not promote
    any literal taxon into an approved cereal or open-vegetation definition.
    """
    if counts["source_use"]["purpose"] != OBSERVED_PROFILES:
        raise ValueError("An observed-profile source-use assessment is required")
    sample_index: dict[str, dict[str, Any]] = {}
    for original in counts["samples"]:
        key = original["sample_id"]
        if key in sample_index:
            raise ValueError("Profile sample identity is repeated")
        sample_index[key] = {**original, **sample_support(original)}
    by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
    by_dataset: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for sample in sample_index.values():
        by_site[sample["site_id"]].append(sample)
        by_dataset[sample["dataset_id"]].append(sample)
    rows: list[dict[str, Any]] = []
    channels: dict[str, dict[str, dict[str, Any]]] = defaultdict(dict)
    present: set[tuple[str, str]] = set()
    occurrences: Counter[tuple[str, str]] = Counter()
    observation_ids: set[str] = set()
    for original in counts["observations"]:
        owner = sample_index.get(original["sample_id"])
        if owner is None or any(owner[key] != original[key] for key in OWNER_FIELDS):
            raise ValueError("Profile observation differs from its native sample owner")
        if original["observation_id"] in observation_ids:
            raise ValueError("Profile occurrence identity is repeated")
        observation_ids.add(original["observation_id"])
        item = {
            **original,
            **{
                key: owner[key]
                for key in (
                    "depth",
                    "depth_unit",
                    "depth_status",
                    "source_sample_ordinal",
                )
            },
            "observation_status": measurement_status(original),
            "terrestrial_denominator": None,
            "terrestrial_percentage": None,
            "effort_basis": "reported_source_unit_sum_not_original_pollen_effort",
            "reported_source_sums": owner["reported_sums_by_exact_unit"],
            "reporting_protocol": "unresolved_under_2119_and_2172",
            "class_admission": "native_source_channel_only_no_approved_ecological_class",
            "age_panel_status": "unavailable_no_approved_sample_chronology_and_pooling",
        }
        rows.append(item)
        if original.get("native_pollen_status") == "literal_source_pollen":
            variable = original["variable_id"]
            if not isinstance(variable, str) or not variable:
                raise ValueError("A native pollen channel identity is required")
            channel = {
                key: original[key]
                for key in (
                    "variable_id",
                    "source_taxon_id",
                    "source_reported_name",
                    "source_unit",
                    "source_element",
                    "source_element_type",
                    "source_context",
                )
            }
            previous = channels[original["dataset_id"]].setdefault(variable, channel)
            if previous != channel:
                raise ValueError("A native pollen channel changes within its dataset")
            present.add((original["sample_id"], variable))
            occurrences[(original["sample_id"], variable)] += 1
    # The Cartesian inventory records omissions only within the source dataset's
    # actual reported channel roster; another dataset cannot donate a channel.
    for dataset_id, roster in sorted(channels.items()):
        for sample in by_dataset[dataset_id]:
            if sample["source_use_status"] != "permitted":
                continue
            for variable, channel in sorted(roster.items()):
                if (sample["sample_id"], variable) in present:
                    continue
                rows.append(
                    {
                        **{key: sample[key] for key in OWNER_FIELDS},
                        **channel,
                        **{
                            key: sample[key]
                            for key in (
                                "depth",
                                "depth_unit",
                                "depth_status",
                                "source_sample_ordinal",
                            )
                        },
                        "observation_id": None,
                        "source_use_status": "permitted",
                        "observation_status": "unreported_not_measured_zero",
                        "exact_numeric_value": None,
                        "numeric_token": None,
                        "terrestrial_denominator": None,
                        "terrestrial_percentage": None,
                        "effort_basis": "reported_source_unit_sum_not_original_pollen_effort",
                        "reported_source_sums": sample["reported_sums_by_exact_unit"],
                        "reporting_protocol": "unresolved_under_2119_and_2172",
                        "class_admission": "native_source_channel_only_no_approved_ecological_class",
                        "age_panel_status": "unavailable_no_approved_sample_chronology_and_pooling",
                    }
                )
    represented_samples = {row["sample_id"] for row in rows}
    for sample_id, sample in sample_index.items():
        if sample_id not in represented_samples:
            rows.append(
                {
                    **{key: sample[key] for key in OWNER_FIELDS},
                    **{
                        key: sample[key]
                        for key in (
                            "depth",
                            "depth_unit",
                            "depth_status",
                            "source_sample_ordinal",
                        )
                    },
                    "observation_id": None,
                    "variable_id": None,
                    "source_use_status": sample["source_use_status"],
                    "observation_status": "unavailable_no_reported_source_channels",
                    "terrestrial_denominator": None,
                    "terrestrial_percentage": None,
                }
            )
    sites: list[dict[str, Any]] = []
    rows_by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        row["same_sample_channel_occurrences"] = occurrences.get(
            (row["sample_id"], row.get("variable_id") or ""), 0
        )
        rows_by_site[row["site_id"]].append(row)
    for identity, samples in sorted(by_site.items()):
        countries = sorted({sample["country_code"] for sample in samples})
        bands = []
        profiles = []
        for dataset_id in sorted({sample["dataset_id"] for sample in samples}):
            support = counts["source_use"]["source_qualifications"].get(dataset_id, {})
            bands.append(
                support.get(
                    "latitude_band",
                    {"band": "unresolved", "reason": "coordinate_use_unavailable"},
                )
            )
            profile_samples = sorted(
                by_dataset[dataset_id],
                key=lambda sample: (
                    sample["source_sample_ordinal"] is None,
                    sample["source_sample_ordinal"] or 0,
                    sample["sample_id"],
                ),
            )
            depths = [
                sample["depth"]
                for sample in profile_samples
                if sample["depth"] is not None
            ]
            order = (
                "insufficient_depth_support"
                if len(depths) < 2
                else (
                    "increasing_native_depth"
                    if all(a <= b for a, b in zip(depths, depths[1:], strict=False))
                    else "requires_depth_order_reconciliation"
                )
            )
            profiles.append(
                {
                    "dataset_id": dataset_id,
                    "collection_unit_ids": sorted(
                        {sample["collection_unit_id"] for sample in profile_samples}
                    ),
                    "sample_count": len(profile_samples),
                    "depth_sample_count": len(depths),
                    "depth_order_status": order,
                    "missing_depth_reasons": dict(
                        Counter(
                            sample["depth_status"]
                            for sample in profile_samples
                            if sample["depth"] is None
                        )
                    ),
                    "chronology_status": "source_age_selection_and_pooling_not_approved",
                }
            )
        distinct_bands = {item["band"] for item in bands}
        band = next(iter(distinct_bands)) if len(distinct_bands) == 1 else "unresolved"
        site_rows = rows_by_site[identity]
        plottable = [
            row
            for row in site_rows
            if row["depth"] is not None
            and row["observation_status"] in {"reported_positive", "reported_zero"}
        ]
        sites.append(
            {
                "site_id": identity,
                "source_site_names": sorted(
                    {
                        str(
                            counts.get("profile_source_metadata", {})
                            .get(sample["dataset_id"], {})
                            .get("site_name", {})
                            .get("value")
                        )
                        for sample in samples
                        if counts.get("profile_source_metadata", {})
                        .get(sample["dataset_id"], {})
                        .get("site_name", {})
                        .get("value")
                        is not None
                    }
                ),
                "retained_comparable_age_sample_count": sum(
                    bool(sample.get("retained_comparable_age_claim_ids"))
                    for sample in samples
                ),
                "country_codes": countries,
                "latitude_band": band,
                "latitude_qualifications": bands,
                "sample_count": len(samples),
                "depth_sample_count": sum(
                    sample["depth"] is not None for sample in samples
                ),
                "reported_observation_rows": sum(
                    row["observation_id"] is not None for row in site_rows
                ),
                "explicit_missing_channel_cells": sum(
                    row["observation_id"] is None for row in site_rows
                ),
                "plotted_occurrences": len(plottable),
                "depth_panel_status": "source_labelled_observations"
                if plottable
                else "unavailable_no_permitted_numeric_pollen_at_qualified_depth",
                "age_panel_status": "unavailable_no_approved_sample_chronology_and_pooling",
                "class_status": CLASS_REASONS,
                "profiles": profiles,
                "recurrence_status": "unavailable_unresolved_taxon_reporting_and_chronology_conventions",
            }
        )
    if sum(site["reported_observation_rows"] for site in sites) != len(
        counts["observations"]
    ):
        raise ValueError(
            "Per-site observations do not cover the registered source frame"
        )
    return {
        "sites": sites,
        "observations": rows,
        "samples": list(sample_index.values()),
        "source_count_account": {
            key: value
            for key, value in counts.items()
            if key not in {"samples", "observations"}
        },
        "coverage": {
            "sites": len(sites),
            "samples": len(sample_index),
            "source_observation_occurrences": len(counts["observations"]),
            "unreported_channel_cells": len(rows) - len(counts["observations"]),
            "sites_with_depth_panel": sum(
                site["plotted_occurrences"] > 0 for site in sites
            ),
            "sites_without_retained_comparable_age": sum(
                site["retained_comparable_age_sample_count"] == 0 for site in sites
            ),
            "sites_without_retained_comparable_age_with_depth": sum(
                site["retained_comparable_age_sample_count"] == 0
                and site["depth_sample_count"] > 0
                for site in sites
            ),
            "sites_without_approved_age_with_depth": sum(
                site["depth_sample_count"] > 0 for site in sites
            ),
            "retained_age_gap_by_country": {
                country: {
                    "criterion": "no_sample_owned_retained_claim_with_neutral_comparable_posture;not_an_approved_chronology_criterion",
                    "site_ids": [
                        site["site_id"]
                        for site in sites
                        if "|".join(site["country_codes"]) == country
                        and site["retained_comparable_age_sample_count"] == 0
                    ],
                    "sites": sum(
                        "|".join(site["country_codes"]) == country
                        and site["retained_comparable_age_sample_count"] == 0
                        for site in sites
                    ),
                    "sites_with_qualified_depth": sum(
                        "|".join(site["country_codes"]) == country
                        and site["retained_comparable_age_sample_count"] == 0
                        and site["depth_sample_count"] > 0
                        for site in sites
                    ),
                    "sites_with_numeric_pollen_depth_panel": sum(
                        "|".join(site["country_codes"]) == country
                        and site["retained_comparable_age_sample_count"] == 0
                        and site["plotted_occurrences"] > 0
                        for site in sites
                    ),
                }
                for country in sorted(
                    {"|".join(site["country_codes"]) for site in sites}
                )
            },
            "latitude_bands": dict(Counter(site["latitude_band"] for site in sites)),
            "latitude_bands_by_country": {
                country: dict(
                    Counter(
                        site["latitude_band"]
                        for site in sites
                        if "|".join(site["country_codes"]) == country
                    )
                )
                for country in sorted(
                    {"|".join(site["country_codes"]) for site in sites}
                )
            },
            "country_assignments": dict(
                Counter("|".join(site["country_codes"]) for site in sites)
            ),
        },
        "depth_unit_contract": SOURCE_PROFILE,
        "scope": "private_literal_source_pollen_values_not_approved_cereal_open_land_or_vegetation_cover",
    }
