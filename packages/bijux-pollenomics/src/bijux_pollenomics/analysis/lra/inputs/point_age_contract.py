"""Pure consistency checks for the declared native point-age pollen profile."""

from __future__ import annotations

from typing import Any


def validate_point_age_contract(payload: dict[str, Any]) -> None:
    """Check declared axes, half-open membership and native count containment.

    This checks the saved declaration only; it does not authenticate source bytes
    or approve chronology, taxonomy, denominator, or ecological interpretation.
    """
    if payload.get("schema_version") != "lra-point-reveals-request.v1":
        return
    bins = {item["bin_id"]: item for item in payload["temporal_matching"]["bins"]}
    if len(bins) != len(payload["temporal_matching"]["bins"]):
        raise ValueError("Duplicate point-age bin identity")
    taxa = payload["taxa"]
    samples = payload["regional"]["samples"]
    if payload["data_kind"] == "source_observations" and (
        len(samples) != 1 or samples[0].get("native_source") is None
    ):
        raise ValueError("One native pooled source declaration is required")
    if payload["data_kind"] == "synthetic" and any(
        sample.get("native_source") is not None
        or sample["age_bounds_status"] == "reported"
        for sample in samples
    ):
        raise ValueError(
            "Synthetic point profiles cannot declare native sources or reported bounds"
        )
    for sample in samples:
        points = sample["age_points_bp"]
        interval = bins[sample["bin_id"]]
        if interval["younger_bp"] >= interval["older_bp"] or any(
            not interval["younger_bp"] <= age < interval["older_bp"] for age in points
        ):
            raise ValueError("Point age lies outside its half-open bin")
        bounds = sample.get("reported_age_bounds_bp")
        if sample["age_bounds_status"] == "reported":
            if (
                bounds is None
                or len(bounds) != len(points)
                or any(len(pair) != 2 or pair[0] > pair[1] for pair in bounds)
            ):
                raise ValueError("Reported point-age bounds are inconsistent")
            if any(
                not younger <= point <= older
                for point, (younger, older) in zip(points, bounds, strict=True)
            ):
                raise ValueError("Point age lies outside its reported bounds")
        elif bounds is not None:
            raise ValueError("Unreported point-age bounds must be absent")
        counts = sample["counts"]
        if (
            len(counts) != len(taxa)
            or any(
                isinstance(count, bool)
                or not isinstance(count, (int, float))
                or count < 0
                or int(count) != count
                for count in counts
            )
            or not 0 < sum(counts) <= 2**53
        ):
            raise ValueError("Selected pollen count axis differs from taxa")
        native = sample.get("native_source")
        if native is not None and (
            len(native["sample_ids"]) != len(points)
            or len(native["taxon_ids"]) != len(taxa)
            or sum(counts) > native["full_pollen_nisp"]
        ):
            raise ValueError("Native sample, taxon or pollen denominator differs")
