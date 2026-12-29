"""Verify matched Nordic prediction and sealed outcome ownership."""

from __future__ import annotations

from collections import Counter
from typing import Any

from .prediction_scope import TAXA
from .represented_mixture import require_closed_vector
from .transfer_inputs import REFUSAL, PreparedCountry, SiteBin, coordinate, site_bin_key


def verify_fold(
    country: str,
    prepared: PreparedCountry,
    candidate: dict[str, Any],
    selected: dict[str, Any],
    census: dict[str, Any],
) -> dict[SiteBin, dict[str, Any]]:
    """Reconcile every method and refusal against the independently admitted fold."""
    if (
        selected["schema_version"] != "nordic-selected-pollen-predictions.v1"
        or selected["country"] != country
        or selected["selection"] != candidate
        or selected["target_outcomes_read"] is not False
    ):
        raise ValueError(
            "Nordic frozen predictions declare an inconsistent model or source role"
        )
    roster = prepared.roster
    fixed = prepared.fixed_predictions
    support = {
        bin_id: (
            sorted(p["site_id"] for p in profiles),
            sorted(p["group_id"] for p in profiles),
        )
        for bin_id, profiles in prepared.donors_by_bin.items()
    }
    predicted = prepared.predicted_keys
    refused = roster.keys() - predicted
    if census != {
        "candidate_site_bins": len(roster),
        "predicted_site_bins": len(predicted),
        "refused_site_bins": len(refused),
    } or any(type(value) is not int for value in census.values()):
        raise ValueError("Frozen Nordic country candidate census changed")
    if (
        Counter(site_bin_key(row) for row in selected["predictions"])
        != Counter(predicted)
        or Counter(site_bin_key(row) for row in selected["refusals"])
        != Counter(refused)
        or Counter(site_bin_key(row, "site_id") for row in fixed["refused_targets"])
        != Counter(refused)
    ):
        raise ValueError(
            "Nordic frozen prediction/refusal ownership or multiplicity changed"
        )
    if any(row["reason"] != REFUSAL for row in selected["refusals"]) or any(
        row["country"] != country
        or row["reason"] != REFUSAL
        or row["training_groups"] != support[site_bin_key(row, "site_id")[1]][1]
        for row in fixed["refused_targets"]
    ):
        raise ValueError("Nordic frozen refusal does not describe its owned fold")
    for is_fixed, body in ((True, fixed), (False, selected)):
        for row in body["predictions"]:
            key = site_bin_key(row)
            site, (training_sites, training_groups) = roster[key], support[key[1]]
            if (
                row["country"] != country
                or row["target_site_name"] != site["site_name"]
                or row["target_pollen_counts_read"] is not False
                or row["training_site_ids"] != training_sites
            ):
                raise ValueError(
                    "Nordic frozen row disagrees with its target, donors or blind role"
                )
            require_closed_vector(row["prediction_fractions"], TAXA)
            if is_fixed:
                if (
                    row["training_group_ids"] != training_groups
                    or tuple(row["taxon_axis"]) != TAXA
                ):
                    raise ValueError(
                        "Nordic fixed method disagrees with its donors or taxon axis"
                    )
            elif (
                row["candidate"] != candidate["id"]
                or "method" in row
                or (
                    "target_coordinate_input" in row
                    and coordinate(row["target_coordinate_input"])
                    != coordinate(site["coordinate"])
                )
                or (
                    "training_group_ids" in row
                    and row["training_group_ids"] != training_groups
                )
            ):
                raise ValueError(
                    "Nordic selected row disagrees with its declared model or fold"
                )
    return roster


def verify_outcomes(
    country: str,
    roster: dict[SiteBin, dict[str, Any]],
    result: dict[str, Any],
) -> dict[str, dict[str, Any]]:
    """Reconcile the complete sealed native outcome census, including zero cells."""
    outcomes: dict[str, dict[str, Any]] = result["sites"]
    expected = {f"{site}:{bin_id}": owner for (site, bin_id), owner in roster.items()}
    if result["country"] != country or outcomes.keys() != expected.keys():
        raise ValueError(
            "Nordic sealed outcome population differs from its prepared owners"
        )
    samples_seen: set[str] = set()
    for key, cell in outcomes.items():
        samples = set(cell["sample_ids"])
        counts = cell["counts"]
        if (
            not samples
            or not samples <= set(expected[key]["candidate_sample_ids"])
            or samples & samples_seen
            or set(counts) != set(TAXA)
            or any(type(value) is not int or value < 0 for value in counts.values())
            or type(cell["closed_nisp"]) is not int
            or type(cell["all_pollen_nisp"]) is not int
            or sum(counts.values()) != cell["closed_nisp"]
            or cell["closed_nisp"] > cell["all_pollen_nisp"]
        ):
            raise ValueError(
                "Nordic sealed outcome does not preserve its sample or count scope"
            )
        samples_seen.update(samples)
    return outcomes
