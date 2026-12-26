"""Check source-bound allocation outcomes and loaded owner identity."""

import json
from pathlib import Path

import pytest

pytest.importorskip("shapely")
pytest.importorskip("pyproj")

from bijux_pollenomics_dev.landscape_history.landclim import (  # noqa: E402
    country_allocation,
    country_allocation_evidence,
    country_weights,
)


def test_eight_paired_cells_preserve_joint_witnesses_and_source_rounding() -> None:
    root = Path(__file__).resolve().parents[5]
    result = country_allocation_evidence.build(root)
    published = (
        root
        / "reports/science/swedish-landscape-history/country-allocation/evidence.json"
    )
    assert result == json.loads(published.read_bytes())
    assert len(result["rows"]) == 16
    assert len({row["grid_id"] for row in result["rows"]}) == 8
    rye = result["results"]["Secale"]["change_bounds_pp"]
    openness = result["results"]["OL"]["change_bounds_pp"]
    assert rye[0] < rye[1] < 0
    assert openness[0] < 0 < openness[1]
    assert all(
        len(row["groups"]["OL"]["joint_witnesses"]) == 2 for row in result["rows"]
    )
    assert any(
        row["other_cereal_rounding_difference_pp"] != "0" for row in result["rows"]
    )


@pytest.mark.parametrize("owner", [country_weights, country_allocation])
def test_calculation_owner_from_another_checkout_is_rejected(
    monkeypatch: pytest.MonkeyPatch,
    owner: object,
) -> None:
    root = Path(__file__).resolve().parents[5]
    monkeypatch.setattr(
        owner, "__file__", str(root / "artifacts/foreign-country-weights.py")
    )
    with pytest.raises(ValueError, match="owner differs"):
        country_allocation_evidence.build(root)


def test_zero_intersection_is_not_published_as_a_zero_mean(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(__file__).resolve().parents[5]
    actual = country_weights.represented_cell_areas

    def outside(boundary: object, centers: object) -> object:
        return actual(boundary, {"outside": (-140.0, 0.0)})  # type: ignore[arg-type]

    monkeypatch.setattr(country_weights, "represented_cell_areas", outside)
    with pytest.raises(ValueError, match="Empty represented cell support: outside"):
        country_allocation_evidence.build(root)
