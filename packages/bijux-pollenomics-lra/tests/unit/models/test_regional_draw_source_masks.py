"""Regional draw sources must not turn missing masked values into cover."""

from __future__ import annotations

from typing import TypedDict

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.models.regional_draw_source import RegionalCoverDrawSource
from bijux_pollenomics_lra.provenance.identity import sha256_object


class SourceFields(TypedDict):
    values: np.ndarray
    taxon_ids: tuple[str, ...]
    bin_id: str
    younger_bp: float
    older_bp: float
    draw_ids: tuple[int, ...]
    regional_site_ids: tuple[str, ...]
    eligible_site_ids: tuple[str, ...]
    parent_manifest_sha256: str
    draw_member_sha256: str


def _source(values: np.ndarray, *, verified_member: bool) -> RegionalCoverDrawSource:
    fields: SourceFields = {
        "values": values,
        "taxon_ids": ("A", "B"),
        "bin_id": "bin",
        "younger_bp": 100.0,
        "older_bp": 200.0,
        "draw_ids": tuple(range(1000)),
        "regional_site_ids": ("site-a", "site-b"),
        "eligible_site_ids": ("site-a", "site-b"),
        "parent_manifest_sha256": "a" * 64,
        "draw_member_sha256": "b" * 64,
    }
    if verified_member:
        return RegionalCoverDrawSource.from_verified_member(**fields)
    return RegionalCoverDrawSource(
        **fields, selected_tensor_sha256=sha256_object(np.asarray(values))
    )


@pytest.mark.parametrize("verified_member", [False, True])
@pytest.mark.parametrize("whole_taxon", [False, True])
def test_masked_regional_draws_are_not_admitted_as_observed(
    verified_member: bool, whole_taxon: bool
) -> None:
    values = np.tile([0.25, 0.75], (1000, 1))
    mask = np.zeros(values.shape, dtype=bool)
    if whole_taxon:
        mask[:, 0] = True
    else:
        mask[0, 0] = True
    with pytest.raises(ValidationError, match="masked.*missing"):
        _source(np.ma.array(values, mask=mask), verified_member=verified_member)


@pytest.mark.parametrize("verified_member", [False, True])
def test_all_false_mask_preserves_values_and_identity(verified_member: bool) -> None:
    values = np.tile([0.25, 0.75], (1000, 1))
    plain = _source(values, verified_member=verified_member)
    unmasked = _source(np.ma.array(values, mask=False), verified_member=verified_member)
    np.testing.assert_array_equal(unmasked.values, plain.values)
    assert unmasked.selected_tensor_sha256 == plain.selected_tensor_sha256
    assert not unmasked.values.flags.writeable
