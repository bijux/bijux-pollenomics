"""Bind permitted method and sample support to the exact repeat-source owners."""

from __future__ import annotations

from typing import Any

from ..swedish_recent_ages.authorized_claims import same_native_value


def bind_permitted_metadata(
    datasets: list[dict[str, Any]],
    samples: list[dict[str, Any]],
    permitted: dict[str, dict[Any, Any]],
) -> None:
    """Replace owned fields with an already evaluated, scoped metadata projection.

    The caller owns source-use verification. Missing permission retains source
    identity while withholding depths and unsupported method fields; it never
    supplies a zero depth or claims that the original source lacked a value.
    """
    by_dataset = {
        row["dataset_id"]: [
            sample for sample in samples if sample["dataset_id"] == row["dataset_id"]
        ]
        for row in datasets
    }
    for dataset in datasets:
        key = dataset["dataset_id"]
        metadata = permitted.get(key)
        if metadata is not None:
            for field, prefix in (
                ("site_id", "site"),
                ("dataset_id", "dataset"),
                ("collection_unit_id", "collection-unit"),
            ):
                value = metadata[field]
                if (
                    type(value) is not int
                    or value <= 0
                    or dataset[field] != f"neotoma:{prefix}:{value}"
                ):
                    raise ValueError("Guarded repeat metadata owner differs")
            expected = {
                sample["sample_id"].removeprefix("neotoma:sample:")
                for sample in by_dataset[key]
            }
            if metadata["samples"].keys() != expected:
                raise ValueError("Guarded repeat metadata sample roster differs")
            dataset["source_payload"] = {
                name: field["value"]
                for name, field in metadata["dataset"].items()
                if field["present"]
            }
        else:
            dataset["source_payload"] = {}
        dataset["collection_unit_metadata"] = {}
        dataset["collection_unit_metadata_status"] = "not_in_permitted_projection"
        for sample in by_dataset[key]:
            support = (
                metadata["samples"][sample["sample_id"].removeprefix("neotoma:sample:")]
                if metadata
                else None
            )
            if support is not None:
                original = sample["source_payload"]
                for field, source_field in (
                    ("depth", "source_depth"),
                    ("thickness", "source_thickness"),
                    ("analysisunitid", "source_analysis_unit_id"),
                ):
                    grant = support[field]
                    if (
                        type(grant["present"]) is not bool
                        or grant["present"] != (field in original)
                        or not same_native_value(grant["value"], original.get(field))
                        or not same_native_value(
                            grant["value"], sample.get(source_field)
                        )
                    ):
                        raise ValueError("Guarded repeat sample support differs")
                for field in ("depthunits", "depthunit", "depth_unit", "depth_units"):
                    grant = support[field]
                    if (
                        type(grant["present"]) is not bool
                        or grant["present"] != (field in original)
                        or not same_native_value(grant["value"], original.get(field))
                    ):
                        raise ValueError(
                            "Guarded repeat depth-unit declaration differs"
                        )
                sample["source_payload"] = {
                    name: field["value"]
                    for name, field in support.items()
                    if field["present"]
                }
            else:
                for field in (
                    "source_depth",
                    "source_depth_unit",
                    "source_thickness",
                    "source_analysis_unit_id",
                ):
                    sample[field] = None
                sample["source_payload"] = {}
            for field in (
                "source_sample_name",
                "source_sample_analysts",
                "source_analysis_unit_name",
            ):
                sample[field] = None
