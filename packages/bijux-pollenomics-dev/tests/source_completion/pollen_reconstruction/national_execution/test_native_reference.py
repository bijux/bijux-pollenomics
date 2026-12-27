"""Independent native reference controls never substitute planner row totals."""

from dataclasses import asdict
from hashlib import sha256
import json

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.national_execution.native_reference import (
    NativeReference,
    _owners_from_parts,
    _scope_ids,
)


def part(*, swap: bool = False, reverse: bool = False) -> bytes:
    rows = []
    for identity in (1, 2):
        rows.append(
            {
                "site": {
                    "siteid": identity,
                    "geography": {"private": "not returned"},
                    "collectionunit": {
                        "collectionunitid": identity * 10,
                        "dataset": {
                            "datasetid": identity * 100,
                            "samples": [
                                {
                                    "sampleid": (3 - identity if swap else identity)
                                    * 1000,
                                    "datum": [{"value": "not returned"}],
                                }
                            ],
                        },
                    },
                }
            }
        )
    return json.dumps({"rows": rows[::-1] if reverse else rows}).encode()


def reference(content: bytes) -> NativeReference:
    return _owners_from_parts(
        [("part-001.json", content)],
        {100, 200},
        source_snapshot="synthetic",
        scope_sha256="a" * 64,
        register_sha256="b" * 64,
    )


def test_native_owners_are_complete_order_independent_and_not_physical_identity() -> (
    None
):
    original = reference(part())
    reordered = reference(part(reverse=True))
    assert original.sites == (1, 2)
    assert original.samples == ((1, 10, 100, 1000), (2, 20, 200, 2000))
    assert original.samples == reordered.samples
    assert original.owner_digest(1) == reordered.owner_digest(1)
    assert original.source_parts != reordered.source_parts
    assert "not returned" not in json.dumps(asdict(original))


def test_same_total_native_owner_swap_changes_every_affected_site_digest() -> None:
    original, swapped = reference(part()), reference(part(swap=True))
    assert len(original.samples) == len(swapped.samples)
    assert {row[-1] for row in original.samples} == {row[-1] for row in swapped.samples}
    assert all(
        original.owner_digest(site) != swapped.owner_digest(site)
        for site in original.sites
    )


@pytest.mark.parametrize(
    "mutation",
    [
        "duplicate_dataset",
        "duplicate_sample",
        "missing_terminal",
        "inner_path_malformed",
    ],
)
def test_duplicate_omitted_and_malformed_native_owners_are_refused(
    mutation: str,
) -> None:
    body = json.loads(part())
    rows = body["rows"]
    if mutation == "duplicate_dataset":
        rows.append(rows[0])
    elif mutation == "duplicate_sample":
        rows[1]["site"]["collectionunit"]["dataset"]["samples"][0]["sampleid"] = 1000
    elif mutation == "missing_terminal":
        rows.pop()
    else:
        site = rows[0]["site"]
        site["dataset"] = site["collectionunit"]["dataset"]
        site["collectionunit"]["dataset"] = []
    with pytest.raises(ValueError, match="Repeated|scope|dataset owner"):
        reference(json.dumps(body).encode())


@pytest.mark.parametrize("invalid", [True, 100.0, "100"])
def test_source_native_ids_cannot_alias_numeric_or_boolean_values(
    invalid: object,
) -> None:
    body = json.loads(part())
    body["rows"][0]["site"]["collectionunit"]["dataset"]["datasetid"] = invalid
    with pytest.raises(ValueError, match="positive JSON integers"):
        reference(json.dumps(body).encode())


def test_empty_parents_are_retained_independently_of_sampled_children() -> None:
    body = json.loads(part())
    body["rows"][1]["site"]["collectionunit"]["dataset"]["samples"] = []
    actual = reference(json.dumps(body).encode())
    assert actual.sites == (1, 2)
    assert len(actual.datasets) == 2 and len(actual.samples) == 1
    assert actual.owner_digest(2) != reference(part()).owner_digest(2)


def test_scope_receipt_pin_counts_and_register_edition_are_independent_inputs() -> None:
    body = {
        "results": [{"dataset_id": 100}, {"dataset_id": 200}],
        "result_count": 2,
        "retained_dataset_count": 2,
        "selected_dataset_count": 2,
        "register_sha256": "b" * 64,
    }
    raw = json.dumps(body).encode()
    assert _scope_ids(
        raw, trusted_sha256=sha256(raw).hexdigest(), register_sha256="b" * 64
    ) == {100, 200}
    with pytest.raises(ValueError, match="pin"):
        _scope_ids(
            raw + b" ", trusted_sha256=sha256(raw).hexdigest(), register_sha256="b" * 64
        )
    with pytest.raises(ValueError, match="another register"):
        _scope_ids(
            raw, trusted_sha256=sha256(raw).hexdigest(), register_sha256="c" * 64
        )
    body["selected_dataset_count"] = 1
    changed = json.dumps(body).encode()
    with pytest.raises(ValueError, match="denominators"):
        _scope_ids(
            changed,
            trusted_sha256=sha256(changed).hexdigest(),
            register_sha256="b" * 64,
        )
