"""Conditional endpoint witnesses retain shared source-reporting conventions."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import product
from typing import Any

from .reporting import STATUSES, endpoint_state


def shared_reporting_outcomes(
    samples: Sequence[tuple[str, str, int]],
    policies: Mapping[str, tuple[str, ...]] | None,
    *,
    evidence_reference: str | None,
) -> dict[str, Any]:
    """Enumerate shared group conventions in an explicitly conditional model.

    Each sample is (protocol group, current reporting state, endpoint0or1).
    A policy choosing `implicit_zero` is admissible only after a caller has
    justified complete reporting and an eligible denominator for that group.
    This pure enumerator does not authenticate that supplied scientific policy.
    """
    if any(
        not isinstance(group, str)
        or not group
        or type(endpoint) is not int
        or endpoint not in (0, 1)
        or state not in STATUSES
        for group, state, endpoint in samples
    ):
        raise ValueError(
            "Shared source groups, states and endpoint identities are required"
        )
    if {endpoint for _group, _state, endpoint in samples} != {0, 1}:
        return {
            "status": "refused_no_paired_sample_roster",
            "witnesses": [],
            "patterns": None,
        }
    groups = sorted({group for group, _state, _endpoint in samples})
    if policies is None or not evidence_reference or set(policies) != set(groups):
        return {
            "status": "refused_shared_reporting_policy_unavailable",
            "witnesses": [],
            "patterns": None,
        }
    if len(groups) > 12 or any(
        not policies[group]
        or any(v not in {"unreported", "implicit_zero"} for v in policies[group])
        for group in groups
    ):
        raise ValueError("The declared finite reporting policy is invalid or too large")
    witnesses = []
    for choices in product(*(policies[group] for group in groups)):
        assignment = dict(zip(groups, choices, strict=True))
        endpoints = [
            endpoint_state(
                [
                    assignment[group] if state == "unreported" else state
                    for group, state, end in samples
                    if end == index
                ]
            )
            for index in (0, 1)
        ]
        witnesses.append(
            {
                "shared_group_assignment": assignment,
                "endpoint_reporting_states": endpoints,
                "evidence_reference": evidence_reference,
            }
        )
    return {
        "status": "conditional_shared_protocol_model",
        "witnesses": witnesses,
        "patterns": sorted(
            {tuple(row["endpoint_reporting_states"]) for row in witnesses}
        ),
    }
