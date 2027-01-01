from fractions import Fraction as F

import pytest

from bijux_pollenomics.analysis.lra.spatial_certificates.component_support import (
    supported_component,
)


def test_identification_is_component_specific_and_never_imputes_missing():
    values = {"tree": F(1, 2), "rye": F(1, 10), "other_cereal": None, "grass": None}
    assert supported_component(values, ("rye",)) == F(1, 10)
    assert supported_component(values, ("rye", "other_cereal")) is None
    assert supported_component(values, ("rye", "other_cereal", "grass")) is None
    assert supported_component(values, tuple(values)) is None


def test_complete_nested_components_and_denominator_refusals():
    values = {
        "tree": F(1, 2),
        "rye": F(1, 10),
        "other_cereal": F(1, 10),
        "grass": F(3, 10),
    }
    arable = supported_component(values, ("rye", "other_cereal"))
    open_land = supported_component(values, ("rye", "other_cereal", "grass"))
    assert arable == F(1, 5) and open_land == F(1, 2)
    with pytest.raises(ValueError):
        supported_component({"tree": F(1), "grass": F(1)}, ("grass",))
    with pytest.raises(ValueError):
        supported_component({"tree": F(1, 2), "grass": F(1, 4)}, ("grass",))
    with pytest.raises(ValueError):
        supported_component(values, ("unavailable_cereal",))
