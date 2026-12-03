"""SEAD site inventory preserves source-key uniqueness."""

from __future__ import annotations

import pytest

from bijux_pollenomics.collection.sources.sead.catalog.inventory import (
    build_sead_site_inventory,
)


@pytest.mark.parametrize(
    "rows",
    [
        [{"site_id": 7, "site_name": "A"}, {"site_id": 7, "site_name": "B"}],
        [{"site_id": 7}, {"site_id": 7}],
        [{"site_id": 7}, {"site_id": "007"}],
    ],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_site_identity_refused_before_linked_inventory(rows, reverse):
    if reverse:
        rows = list(reversed(rows))
    called = False

    def populate(_rows):
        nonlocal called
        called = True
        return {}

    with pytest.raises(ValueError, match=r"Duplicate SEAD tbl_sites.site_id: 7"):
        build_sead_site_inventory(
            bbox=(0, 0, 1, 1),
            fetch_sead_rows_fn=lambda *_args, **_kwargs: rows,
            populate_inventory_fields_fn=populate,
        )
    assert not called


def test_distinct_native_site_ids_are_sorted_and_preserved():
    rows = [{"site_id": "10", "site_name": "B"}, {"site_id": 7, "site_name": "A"}]
    result = build_sead_site_inventory(
        bbox=(0, 0, 1, 1),
        fetch_sead_rows_fn=lambda *_args, **_kwargs: rows,
        populate_inventory_fields_fn=lambda selected: {"row_count": len(selected)},
    )
    assert result.rows == [rows[1], rows[0]]
    assert result.inventory_summary == {"row_count": 2}
