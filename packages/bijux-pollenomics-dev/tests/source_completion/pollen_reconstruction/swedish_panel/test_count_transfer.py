"""Controls for the conditional, count-conserving Swedish sensitivity bound."""

from __future__ import annotations

from collections.abc import Sequence
from itertools import product
import json
import math
from pathlib import Path
from typing import Literal

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.count_transfer import (
    Transfer,
    apply_transfers,
    minimum_reversal,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.sensitivity import (
    score_panel,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.source_account import (
    load_retained,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())
SOURCE = ROOT / "docs/report/pollen-reconstruction/swedish-direct-pollen"


@pytest.mark.parametrize("nearest", ([1, 0, 1], [1, 0, 0]))
def test_small_exhaustive_oracle(nearest: list[int]) -> None:
    """Enumerate actions for each of two valid, distinct donor rosters."""
    counts = [[[0, 2], [0, 2]], [[0, 2], [1, 1]], [[2, 0], [0, 2]]]
    budget = 3
    options = []
    for bi in range(2):
        actions: list[Transfer | None] = [None]
        for site in range(3):
            for left, right in ((0, 1), (1, 0)):
                actions.extend(
                    Transfer(bi, site, left, right, k)
                    for k in range(1, min(budget, counts[site][bi][left]) + 1)
                )
        options.append(actions)
    candidates = []
    for pair in product(*options):
        selected = tuple(x for x in pair if x is not None)
        cost = sum(x.grains for x in selected)
        if cost <= budget:
            score = score_panel(apply_transfers(counts, selected), nearest, (0, 1))
            if score.nearest > score.training_mean:
                candidates.append(cost)
    result = minimum_reversal(counts, nearest, budget)
    assert result.minimum_reversal == (min(candidates) if candidates else None)
    if result.minimum_reversal is not None:
        assert sum(x.grains for x in result.witness) == result.minimum_reversal


def test_invalid_transfers_and_bounds() -> None:
    counts = [[[2, 0]], [[1, 1]], [[0, 2]]]
    for action in (
        Transfer(0, 0, 0, 0, 1),
        Transfer(0, 0, 0, 1, 3),
        Transfer(0, 0, 0, 1, True),
    ):
        with pytest.raises(ValueError):
            apply_transfers(counts, [action])
    with pytest.raises(ValueError):
        apply_transfers(counts, [Transfer(0, 0, 0, 1, 1), Transfer(0, 1, 0, 1, 1)])
    boundary = [[[(2**63) - 2, 1]], [[1, 0]], [[1, 0]]]
    after = apply_transfers(boundary, [Transfer(0, 0, 1, 0, 1)])
    assert after[0][0] == [(2**63) - 1, 0]
    for invalid in (-1, True, 501):
        with pytest.raises(ValueError):
            minimum_reversal(counts, [1, 0, 1], invalid)
    for invalid_counts in (
        [[[1, 0]] * 14 for _ in range(3)],
        [[[1] * 17] for _ in range(3)],
        [[[2**63, 1]] for _ in range(3)],
        [[[(2**63) - 1, 1]] for _ in range(3)],
    ):
        with pytest.raises(ValueError):
            minimum_reversal(invalid_counts, [1, 0, 1], 1)


def test_retained_exact_reversal_and_input_ownership() -> None:
    """Prove the conditional 188 bound and test the attaining integer edit."""
    inputs = load_retained(SOURCE)
    snapshot = inputs.counts
    result = minimum_reversal(inputs.counts, inputs.nearest, 189)
    assert minimum_reversal(inputs.counts, inputs.nearest, 188).minimum_reversal is None
    assert apply_transfers(inputs.counts, ()) == [
        [list(row) for row in site] for site in inputs.counts
    ]
    assert result.minimum_reversal == 189
    assert sum(t.grains for t in result.witness) == 189
    changed = apply_transfers(inputs.counts, result.witness)
    assert inputs.counts == snapshot
    assert all(
        sum(changed[i][b]) == sum(inputs.counts[i][b])
        for i in range(3)
        for b in range(len(inputs.bins))
    )
    score = score_panel(changed, inputs.nearest, tuple(range(len(inputs.taxa))))
    assert score.nearest > score.training_mean
    assert (
        max(
            t.grains / sum(inputs.counts[t.site_index][t.bin_index])
            for t in result.witness
        )
        > 0.3
    )


def test_actual_producer_and_hellinger_on_retained_witness() -> None:
    """Recompute each donor and target with the real baseline implementation."""
    from bijux_pollenomics.analysis.lra_validation.baselines import (
        predict_spatial_baseline,
    )
    from bijux_pollenomics.analysis.lra_validation.contracts import Fold
    from bijux_pollenomics.analysis.lra_validation.metrics import hellinger_distance
    from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
    from bijux_pollenomics.analysis.lra_validation.spatial.configuration import (
        distance_km,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.count_transfer import (
        hellinger_means,
    )

    inputs = load_retained(SOURCE)
    witness = minimum_reversal(inputs.counts, inputs.nearest, 189).witness
    changed = apply_transfers(inputs.counts, witness)
    config = json.loads((SOURCE / "config.json").read_bytes())
    coordinates = [
        SiteCoordinate(
            config["sites"][site]["latitude"], config["sites"][site]["longitude"]
        )
        for site in inputs.ids
    ]
    for table in (inputs.counts, changed):
        errors = [0.0, 0.0]
        hellinger = [0.0, 0.0]
        for target in range(3):
            donors = [i for i in range(3) if i != target]
            train = tuple(inputs.ids[i] for i in donors)
            fold = Fold(
                "count-transfer",
                train,
                (inputs.ids[target],),
                train,
                (inputs.ids[target],),
            )
            distances = {
                inputs.ids[i]: distance_km(coordinates[target], coordinates[i])
                for i in donors
            }
            assert (
                min(distances, key=lambda name: distances[name])
                == inputs.ids[inputs.nearest[target]]
            )
            for bi in range(len(inputs.bins)):

                def composition(row: Sequence[int]) -> dict[str, float]:
                    total = sum(row)
                    return {
                        name: value / total
                        for name, value in zip(inputs.taxa, row, strict=True)
                    }

                observed = composition(table[target][bi])
                train_rows = {inputs.ids[i]: composition(table[i][bi]) for i in donors}
                methods: tuple[Literal["nearest_site", "training_mean"], ...] = (
                    "nearest_site",
                    "training_mean",
                )
                for method_index, method in enumerate(methods):
                    prediction = dict(
                        predict_spatial_baseline(
                            fold,
                            train_rows,
                            method=method,
                            input_ids=train,
                            dependency_graph=dict.fromkeys(train, ()),
                            distances_km=distances,
                        ).fractions
                    )
                    errors[method_index] += sum(
                        abs(observed[k] - prediction[k]) for k in inputs.taxa
                    )
                    hellinger[method_index] += hellinger_distance(prediction, observed)
        if table is inputs.counts:
            assert errors[0] < errors[1]
        else:
            assert errors[0] > errors[1]
        exact = score_panel(table, inputs.nearest, tuple(range(len(inputs.taxa))))
        assert errors[0] / (3 * len(inputs.bins) * len(inputs.taxa)) == pytest.approx(
            float(exact.nearest), rel=0, abs=1e-14
        )
        assert errors[1] / (3 * len(inputs.bins) * len(inputs.taxa)) == pytest.approx(
            float(exact.training_mean), rel=0, abs=1e-14
        )
        separate = hellinger_means(table, inputs.nearest, inputs.taxa)
        assert all(math.isfinite(x) for x in separate)
        assert tuple(x / (3 * len(inputs.bins)) for x in hellinger) == pytest.approx(
            separate, rel=0, abs=1e-14
        )


def test_retained_account_cli() -> None:
    """The source-bound entry point presents the same finite witness and support."""
    import subprocess
    import sys

    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.count_transfer_account",
            "--source",
            str(SOURCE),
            "--budget",
            "189",
        ],
        cwd=ROOT,
        check=True,
        capture_output=True,
        text=True,
    )
    report = json.loads(result.stdout)
    assert report["minimum_strict_mae_reversal"] == 189
    assert sum(item["grains"] for item in report["transfers"]) == 189
    assert len({item["bin_id"] for item in report["transfers"]}) == len(
        report["transfers"]
    )
    assert len(report["source_sha256"]) == 4
    assert "not an optimum or bound" in report["hellinger_scope"]
    assert all(
        math.isfinite(report[name][key])
        for name in ("baseline", "witness")
        for key in ("nearest_hellinger", "training_mean_hellinger")
    )
