"""Check the shared population of a collection summary and its stage matrix."""

from collections.abc import Mapping
import json


def validate_shared_source_family_rows(
    summary: Mapping[str, object], matrix: Mapping[str, object]
) -> None:
    """Refuse mismatched owners or shared fields without rejecting stage extensions."""

    def indexed(value: object) -> dict[str, Mapping[str, object]]:
        if not isinstance(value, list):
            raise ValueError("Source-family rows must be a list")
        result = {}
        for row in value:
            if not isinstance(row, Mapping):
                raise ValueError("Source-family row must be an object")
            key = row.get("source_key")
            if not isinstance(key, str) or not key or key in result:
                raise ValueError("Source-family owners must be unique nonempty strings")
            result[key] = row
        return result

    left = indexed(summary.get("source_family_state_rows"))
    right = indexed(matrix.get("rows"))
    if type(matrix.get("row_count")) is not int or matrix["row_count"] != len(right):
        raise ValueError("Source-family matrix row count differs from its owners")
    if left.keys() != right.keys():
        raise ValueError("Source-family summary and matrix owners differ")
    for owner in left:
        for field in (
            "raw_status",
            "normalized_status",
            "reviewed_status",
            "published_status",
            "authority_status",
            "authority_reasons",
            "coverage_metrics",
            "blocking_reasons",
        ):
            if field not in left[owner] or field not in right[owner]:
                raise ValueError(f"Source-family shared field missing: {owner}.{field}")
            if json.dumps(left[owner][field], sort_keys=True) != json.dumps(
                right[owner][field], sort_keys=True
            ):
                raise ValueError(f"Source-family shared field differs: {owner}.{field}")
