"""The two declared vegetation definitions retain their separate populations."""

import pytest

from bijux_pollenomics.analysis.fieldwork.land_use.vegetation import (
    BROADLEAVED_TREE_TAXA,
    CONIFER_TAXA,
    TREE_ASSIGNED_TAXA,
    vegetation_proxy_values,
)


def test_source_and_operational_groups_are_not_conflated() -> None:
    values = {key: 1.0 for key in TREE_ASSIGNED_TAXA}
    values.update({"ET": 30.0, "ST": 25.0, "Corylus.avellana": 20.0})
    assert len(CONIFER_TAXA) == 3
    assert len(BROADLEAVED_TREE_TAXA) == 11
    assert vegetation_proxy_values(values, available=True) == (55.0, 14.0)


def test_available_precision_is_not_rounded_to_display() -> None:
    values = {key: 0.0 for key in TREE_ASSIGNED_TAXA}
    values.update({"ET": 1.0, "ST": 0.0, "Pinus": 1.0000004})
    source, assigned = vegetation_proxy_values(values, available=True)
    assert source == 1.0
    assert assigned == 1.0000004
    assert round(assigned, 6) == source


def test_unavailable_values_do_not_become_zero() -> None:
    assert vegetation_proxy_values(None, available=False) == (None, None)


@pytest.mark.parametrize("missing", [None, False, float("nan"), -1.0])
def test_available_proxy_refuses_missing_or_invalid_taxa(missing: object) -> None:
    values: dict[str, object] = {key: 1.0 for key in TREE_ASSIGNED_TAXA}
    values.update({"ET": 1.0, "ST": 2.0, "Betula": missing})
    with pytest.raises(ValueError, match="LandClim Betula"):
        vegetation_proxy_values(values, available=True)
