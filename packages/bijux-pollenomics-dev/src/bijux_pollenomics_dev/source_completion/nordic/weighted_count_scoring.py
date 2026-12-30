"""Replay current Nordic count mixtures before applying numerical admission.

This validates arithmetic against supplied prepared data. It does not certify
historical production, source authenticity or scientific independence.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from bijux_pollenomics.analysis.lra_validation.baselines import predict_spatial_baseline
from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.current_composition_scoring import (
    CurrentScore,
    score_weighted_pollen,
)
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km

from ..nordic_direct_pollen import _coordinate


def score_current_nordic_mixture(
    *,
    country: str,
    row: Mapping[str, Any],
    target_site: Mapping[str, Any],
    training: Mapping[str, Any],
    observed_counts: Mapping[str, int | None],
) -> CurrentScore:
    """Replay the declared current fold and score its verified count mixture."""
    site = row["site_id"]
    bin_id = str(row["bin_id"])
    if (
        target_site["site_id"] != site
        or row["country"] != country
        or row.get("target_pollen_counts_read") is not False
    ):
        raise ValueError("Nordic current prediction target or outcome seal differs")
    ordered = [
        profile
        for _, profile in sorted(training.items())
        if bin_id in profile["bins"] and profile["bins"][bin_id]["closed_nisp"] > 0
    ]
    records = tuple(profile["record_id"] for profile in ordered)
    groups = tuple(profile["group_id"] for profile in ordered)
    if len(groups) < 2 or len(groups) != len(set(groups)):
        raise ValueError("Nordic current prediction requires distinct training groups")
    if row["training_site_ids"] != sorted(profile["site_id"] for profile in ordered):
        raise ValueError("Nordic current prediction training identities differ")
    fold = Fold(
        f"author-target:{country}:{site}:{bin_id}",
        records,
        (f"neotoma-site:{site}:bin:{bin_id}",),
        groups,
        (target_site["group_id"],),
    )
    counts = {
        profile["group_id"]: profile["bins"][bin_id]["counts"] for profile in ordered
    }
    for profile in ordered:
        if (
            sum(profile["bins"][bin_id]["counts"].values())
            != profile["bins"][bin_id]["closed_nisp"]
        ):
            raise ValueError("Nordic current count denominator differs")
    compositions = {
        profile["group_id"]: {
            taxon: value / profile["bins"][bin_id]["closed_nisp"]
            for taxon, value in profile["bins"][bin_id]["counts"].items()
        }
        for profile in ordered
    }
    method = row["method"]
    distances = {
        profile["group_id"]: distance_km(
            _coordinate(profile["coordinate"]), _coordinate(target_site["coordinate"])
        )
        for profile in ordered
    }
    predicted = predict_spatial_baseline(
        fold,
        compositions,
        method=method,
        input_ids=records,
        dependency_graph=dict.fromkeys(records, ()),
        distances_km=distances if method != "training_mean" else None,
        predictor_group_ids=groups,
        reduction_profile="left-fold-binary64-v1",
    )
    if dict(predicted.fractions) != row["fractions"]:
        raise ValueError(
            "Nordic current prediction differs from its count construction"
        )
    selected_weights = dict(predicted.selected_weights)
    return score_weighted_pollen(
        row["fractions"],
        observed_counts,
        counts={key: counts[key] for key in selected_weights},
        weights=selected_weights,
    )
