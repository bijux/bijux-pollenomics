"""Reviewed model extents are evidence, not chronology selection."""

from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
from typing import Any

from bijux_pollenomics_dev.source_completion.swedish_whole_site_recovery.source_limits import (
    nonunique_reported_control_depths,
    reviewed_depth_scope,
)


def _scope() -> dict[str, Any]:
    return {
        "chronology_id": 12,
        "note_sha256": sha256(b"synthetic note").hexdigest(),
        "minimum": "2",
        "maximum": "8",
        "unit": "cm",
    }


def _source() -> dict[str, Any]:
    return {
        "status": "permitted",
        "chronologies": {
            "present": True,
            "value": [
                {
                    "chronology": {
                        "chronologyid": 12,
                        "chronology": {"notes": "synthetic note"},
                        "chroncontrols": [
                            {
                                "chroncontrolid": 1,
                                "depth": Decimal("4"),
                                "chroncontrolage": 100,
                            },
                            {
                                "chroncontrolid": 2,
                                "depth": Decimal("4"),
                                "chroncontrolage": 110,
                            },
                        ],
                    }
                }
            ],
        },
    }


def _depth(value: Decimal) -> dict[str, Any]:
    return {
        "depth_status": "documented_provider_cm_midpoint",
        "depth_unit": "cm",
        "depth": value,
    }


def test_source_limit_boundaries_and_nonunique_reported_controls() -> None:
    model = _source()
    assert (
        reviewed_depth_scope(model, _depth(Decimal("8")), _scope())
        == "inside_reviewed_source_range"
    )
    assert (
        reviewed_depth_scope(model, _depth(Decimal("8.001")), _scope())
        == "outside_reviewed_source_range"
    )
    repeated = nonunique_reported_control_depths(model, _scope())
    assert len(repeated) == 1 and repeated[0]["reported_depth_cm"] == "4"
    assert [row["chroncontrolage"] for row in repeated[0]["source_controls"]] == [
        100,
        110,
    ]
    assert (
        repeated[0]["interpretation"]
        == "same_reported_depth_precision_and_linkage_unresolved"
    )


def test_changed_note_denied_authority_and_unknown_units_do_not_establish_range() -> (
    None
):
    changed = deepcopy(_source())
    changed["chronologies"]["value"][0]["chronology"]["chronology"]["notes"] = "changed"
    assert (
        reviewed_depth_scope(changed, _depth(Decimal("4")), _scope())
        == "source_note_unavailable_or_changed"
    )
    assert (
        reviewed_depth_scope({"status": "refused"}, _depth(Decimal("4")), _scope())
        == "source_note_unavailable_or_changed"
    )
    assert (
        reviewed_depth_scope(_source(), {"depth": 4}, _scope())
        == "authorized_cm_depth_unavailable"
    )
    assert (
        reviewed_depth_scope(_source(), _depth(Decimal("4")), None) == "not_applicable"
    )
