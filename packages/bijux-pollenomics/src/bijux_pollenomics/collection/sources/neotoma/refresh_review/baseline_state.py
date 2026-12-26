"""Represent invalid producer states as explicit refresh refusals."""

from collections.abc import Callable, Mapping


class InvalidBaselineState(ValueError):
    """A digest-consistent baseline has fields the producer cannot emit."""


def invalid_baselines(
    prior: Mapping[str, object],
    candidate: Mapping[str, object],
    validate: Callable[[Mapping[str, object], str], None],
) -> dict[str, str]:
    """Check both sides so neither invalid state is hidden."""
    errors = {}
    for name, value in (("prior", prior), ("candidate", candidate)):
        try:
            validate(value, name)
        except InvalidBaselineState as error:
            errors[name] = str(error)
    return errors


def invalid_review(
    errors: dict[str, str],
    schema_version: str,
    prior_id: str | None,
    candidate_id: str | None,
) -> dict[str, object]:
    """Do not claim equivalence or authorize an invalid baseline."""
    return {
        "schema_version": schema_version,
        "source_family": "neotoma",
        "status": "refused",
        "refusal_reasons": [f"invalid_{name}_baseline" for name in sorted(errors)],
        "validation_errors": errors,
        "prior_baseline_id": prior_id,
        "candidate_baseline_id": candidate_id,
        "change_count": 0,
        "unexplained_change_count": 0,
        "fixed_point": False,
        "baseline_update_permitted": False,
        "changes": [],
    }


def validate_baseline_counts(value: Mapping[str, object], label: str) -> None:
    """Require producer-style integer counts, without coercing floats or bools."""
    if set(value) != {
        "schema_version",
        "source_family",
        "baseline_id",
        "identity",
        "schemas",
        "counts",
        "input_artifacts",
    }:
        raise ValueError(f"Invalid {label} Neotoma baseline fields")
    counts = value.get("counts")
    if not isinstance(counts, Mapping):
        raise ValueError(
            f"Invalid {label} Neotoma counts: {invalid_value_description(counts)}"
        )
    for key, count in counts.items():
        if type(count) is not int or count < 0:
            raise ValueError(
                f"Invalid {label} Neotoma count {key}: {invalid_value_description(count)}"
            )
    schemas = value.get("schemas")
    upstream = (
        schemas.get("upstream_archive_contract")
        if isinstance(schemas, Mapping)
        else None
    )
    if (
        isinstance(schemas, Mapping)
        and "surfaces" in schemas
        and not isinstance(schemas["surfaces"], Mapping)
    ):
        raise ValueError(f"Invalid {label} Neotoma surface schemas")
    artifacts = value.get("input_artifacts")
    raw = artifacts.get("raw_archive") if isinstance(artifacts, Mapping) else None
    if (
        isinstance(raw, Mapping)
        and "part_sha256" in raw
        and not isinstance(raw["part_sha256"], Mapping)
    ):
        raise ValueError(f"Invalid {label} Neotoma raw part identities")
    if isinstance(upstream, Mapping) and "part_count" in upstream:
        count = upstream["part_count"]
        if type(count) is not int or count < 0:
            raise ValueError(
                f"Invalid {label} Neotoma part count: {invalid_value_description(count)}"
            )


def invalid_value_description(value: object) -> str:
    """Name an invalid state without reproducing untrusted content."""
    if value is None:
        return "null"
    if type(value) is bool:
        return "boolean"
    if type(value) is float:
        return "float"
    if type(value) is int and value < 0:
        return "negative integer"
    if isinstance(value, str) and not value.strip():
        return "empty text"
    return "invalid value"
