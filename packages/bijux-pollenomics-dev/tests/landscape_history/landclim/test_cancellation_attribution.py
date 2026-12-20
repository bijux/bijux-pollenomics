"""Joint keyed taxon and spatial cancellation without assumed closure."""

from fractions import Fraction as F

import pytest

from bijux_pollenomics_dev.landscape_history.landclim.cancellation_attribution import (
    CellTransition,
    attribute_cancellation,
)
from bijux_pollenomics_dev.landscape_history.landclim.classification import GROUPS, TAXA


def covers(**values: int) -> dict[str, F]:
    return {key: F(values.get(key, 0)) for key in TAXA}


def cell(before: dict[str, F], after: dict[str, F], weight: int = 1) -> CellTransition:
    return CellTransition(before, after, F(weight))


def test_taxon_then_spatial_and_spatial_then_taxon_can_attribute_differently() -> None:
    before = covers(Pinus=1, Picea=1)
    a = cell(before, covers(Pinus=2, Picea=0))
    b = cell(before, covers(Pinus=0, Picea=2))
    result = attribute_cancellation({"north": a, "south": b}, GROUPS)
    assert result["mean_taxon_l1"] == 2
    assert result["mean_group_l1"] == result["aggregated_group_l1"] == 0
    assert result["within_group_cancellation"] == 1
    assert result["spatial_cancellation"] == 0
    # Spatial pooling of each taxon first cancels both changes before grouping.
    pooled_before = {key: (a.before[key] + b.before[key]) / 2 for key in TAXA}
    pooled_after = {key: (a.after[key] + b.after[key]) / 2 for key in TAXA}
    pooled = attribute_cancellation(
        {"pooled": cell(pooled_before, pooled_after)}, GROUPS
    )
    assert pooled["within_group_cancellation"] == 0
    assert pooled["mean_taxon_l1"] == 0
    assert result == attribute_cancellation({"south": b, "north": a}, GROUPS)


def test_unequal_weights_and_closure_residual_remain_explicit() -> None:
    base = covers(Pinus=3)
    up = cell(base, covers(Pinus=5), 1)
    down = cell(base, covers(Pinus=1), 3)
    result = attribute_cancellation({"up": up, "down": down}, GROUPS)
    assert result["total_weight"] == 4
    assert result["mean_taxon_l1"] == result["mean_group_l1"] == 2
    assert result["aggregated_group_l1"] == 1
    assert result["spatial_cancellation"] == F(1, 2)
    assert result["mean_closure_residual"] == -1
    assert result["gross_half_l1"] == result["closure_correction"] == F(1, 2)
    assert result["paired_exchange"] == 0


def test_balanced_cross_group_exchange_and_no_change() -> None:
    before = covers(Pinus=2, Betula=1)
    after = covers(Pinus=1, Betula=2)
    result = attribute_cancellation({"cell": cell(before, after)}, GROUPS)
    assert result["mean_closure_residual"] == 0
    assert result["aggregated_group_l1"] == 2
    assert result["paired_exchange"] == 1
    unchanged = attribute_cancellation({"cell": cell(before, before)}, GROUPS)
    assert unchanged["mean_taxon_l1"] == 0
    assert unchanged["spatial_cancellation"] == 0
    assert unchanged["closure_correction"] == 0
    assert unchanged["paired_exchange"] == 0


def test_ambiguous_cohort_weights_and_axes_refuse() -> None:
    source = covers(Pinus=1)
    with pytest.raises(ValueError, match="nonempty keyed"):
        attribute_cancellation({}, GROUPS)
    with pytest.raises(ValueError, match="nonempty keyed"):
        attribute_cancellation({"": cell(source, source)}, GROUPS)
    for value in (F(0), F(-1), 1.0, True):
        with pytest.raises(ValueError, match="positive exact weight"):
            attribute_cancellation(
                {"cell": CellTransition(source, source, value)},  # type: ignore[arg-type]
                GROUPS,
            )
    with pytest.raises(ValueError, match="complete source taxon axis"):
        attribute_cancellation({"cell": cell(source, {"Pinus": F(1)})}, GROUPS)


def test_retained_matched_band_uses_maintained_cohort_and_source_pins() -> None:
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.cancellation_source import (
        matched_band,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS

    observed = matched_band(Path.cwd(), WINDOWS[1], WINDOWS[0], 55)
    result, owner = observed.attribution, observed.owner_summary
    assert len(result["grid_ids"]) == owner["count"] == 8
    assert list(result["grid_ids"]) == owner["grid_ids"]
    assert len(observed.source_sha256) >= 3
    assert any(
        path.endswith("cancellation_source.py") for path in observed.calculation_sha256
    )
    assert result["mean_taxon_l1"] == result["aggregated_group_l1"] + 2 * (
        result["within_group_cancellation"] + result["spatial_cancellation"]
    )
    assert (
        result["paired_exchange"] + result["closure_correction"]
        == result["gross_half_l1"]
    )
    assert result["mean_closure_residual"] != 0
    assert result["spatial_cancellation"] > 0
    assert abs(
        result["spatial_cancellation"] - F.from_float(owner["cancellation_pp"])
    ) < F(1, 10**12)
    assert abs(result["mean_group_l1"] / 2 - F.from_float(owner["within_cell_pp"])) < F(
        1, 10**12
    )
    assert abs(
        result["aggregated_group_l1"] / 2 - F.from_float(owner["band_mean_pp"])
    ) < F(1, 10**12)


def test_retained_matched_cancellation_with_compiled_checker() -> None:
    """Check each identified group/cell and each weighted spatial group."""
    import json
    from math import lcm
    import os
    from pathlib import Path
    import subprocess

    from bijux_pollenomics_dev.landscape_history.landclim.cancellation_source import (
        matched_band,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import WINDOWS

    checker = os.environ.get("BIJUX_LRA_DIRECTIONAL_CHECKER")
    if checker is None:
        pytest.skip("Compiled directional checker not supplied")
    result = matched_band(Path.cwd(), WINDOWS[1], WINDOWS[0], 55).attribution
    requests: list[dict[str, int]] = []

    def check_pair(positive: F, negative: F) -> None:
        scale = lcm(positive.denominator, negative.denominator)
        requests.append(
            {
                "positive": int(positive * scale),
                "negative": int(negative * scale),
                "signed": int((positive - negative) * scale),
                "absolute": int(abs(positive - negative) * scale),
                "cancellation": int(min(positive, negative) * scale),
            }
        )

    for group, cells in result["cell_groups"].items():
        assert tuple(cells) == result["grid_ids"]
        for values in cells.values():
            check_pair(values["positive"], values["negative"])
        group_result = result["groups"][group]
        assert group_result["positive"] == sum(
            (
                v["weight"] * max(v["positive"] - v["negative"], F())
                for v in cells.values()
            ),
            F(),
        )
        assert group_result["negative"] == sum(
            (
                v["weight"] * max(v["negative"] - v["positive"], F())
                for v in cells.values()
            ),
            F(),
        )
        check_pair(group_result["positive"], group_result["negative"])
    witness = [v for group in result["cell_groups"].values() for v in group.values()]
    total = result["total_weight"]
    assert (
        sum((v["weight"] * (v["positive"] + v["negative"]) for v in witness), F())
        == result["mean_taxon_l1"] * total
    )
    assert (
        sum((v["weight"] * abs(v["positive"] - v["negative"]) for v in witness), F())
        == result["mean_group_l1"] * total
    )
    assert (
        sum((v["weight"] * min(v["positive"], v["negative"]) for v in witness), F())
        == result["within_group_cancellation"] * total
    )
    assert (
        sum(
            (abs(v["positive"] - v["negative"]) for v in result["groups"].values()), F()
        )
        == result["aggregated_group_l1"] * total
    )
    assert (
        sum((v["spatial_cancellation"] for v in result["groups"].values()), F())
        == result["spatial_cancellation"] * total
    )
    changed = {**requests[0], "cancellation": requests[0]["cancellation"] + 1}
    completed = subprocess.run(
        [checker],
        input=json.dumps(requests + [changed]),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    assert json.loads(completed.stdout) == [True] * len(requests) + [False]


def test_retained_cohort_has_one_exact_weight_and_taxon_scale() -> None:
    """Construct a single integer representation of the source-bound theorem."""
    import hashlib
    from math import lcm
    from pathlib import Path

    from bijux_pollenomics_dev.landscape_history.landclim.cancellation_source import (
        matched_band,
    )
    from bijux_pollenomics_dev.landscape_history.landclim.inputs import (
        WINDOWS,
        load_cells,
    )

    root = Path.cwd()
    observed = matched_band(root, WINDOWS[1], WINDOWS[0], 55)
    result = observed.attribution
    lookup = {
        (row.grid_id, (row.younger_bp, row.older_bp)): row for row in load_cells(root)
    }
    weights = {
        grid: next(iter(result["cell_groups"].values()))[grid]["weight"]
        for grid in result["grid_ids"]
    }
    weight_scale = lcm(*(value.denominator for value in weights.values()))
    scaled_weights = {key: int(value * weight_scale) for key, value in weights.items()}
    values: dict[tuple[str, str, str], F] = {}
    for grid in result["grid_ids"]:
        for label, window in (("before", WINDOWS[1]), ("after", WINDOWS[0])):
            row = lookup[(grid, window)]
            for taxon in TAXA:
                values[(grid, label, taxon)] = F.from_float(row.estimates[taxon])
    value_scale = lcm(*(value.denominator for value in values.values()))
    denominator = value_scale * sum(scaled_weights.values())
    assert denominator > 0
    raw = within = spatial = pooled = source_residual = 0
    excess_positive = excess_negative = 0
    for group, taxa in GROUPS.items():
        group_positive = group_negative = 0
        for grid in result["grid_ids"]:
            changes = [
                int(
                    (values[(grid, "after", taxon)] - values[(grid, "before", taxon)])
                    * value_scale
                )
                for taxon in taxa
            ]
            positive = sum(max(value, 0) for value in changes)
            negative = sum(max(-value, 0) for value in changes)
            direction = result["cell_groups"][group][grid]
            assert F(positive, value_scale) == direction["positive"]
            assert F(negative, value_scale) == direction["negative"]
            weight = scaled_weights[grid]
            raw += weight * (positive + negative)
            within += weight * min(positive, negative)
            group_positive += weight * max(positive - negative, 0)
            group_negative += weight * max(negative - positive, 0)
            source_residual += weight * sum(changes)
        spatial += min(group_positive, group_negative)
        pooled += abs(group_positive - group_negative)
        excess_positive += max(group_positive - group_negative, 0)
        excess_negative += max(group_negative - group_positive, 0)
    assert F(raw, denominator) == result["mean_taxon_l1"]
    assert F(within, denominator) == result["within_group_cancellation"]
    assert F(spatial, denominator) == result["spatial_cancellation"]
    assert F(pooled, denominator) == result["aggregated_group_l1"]
    assert raw == pooled + 2 * (within + spatial)
    assert source_residual == excess_positive - excess_negative
    assert F(source_residual, denominator) == result["mean_closure_residual"]
    assert pooled == abs(source_residual) + 2 * min(excess_positive, excess_negative)
    assert all(
        hashlib.sha256((root / path).read_bytes()).hexdigest() == digest
        for path, digest in observed.source_sha256.items()
    )
