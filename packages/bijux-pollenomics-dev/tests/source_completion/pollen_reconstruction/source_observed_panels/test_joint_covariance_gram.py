"""Exact Gram comparison for a declared joint use of retained panel counts."""

from dataclasses import replace
from fractions import Fraction as F
import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.source_observed_panels import (
    shared_ppe,
)
from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.joint_fixed_site_covariance import (
    ConditionalResultInput,
    CountSupport,
    JointFixedSiteCovariance,
    joint_fixed_site_covariance,
)


def _inputs() -> tuple[list[ConditionalResultInput], list[tuple[float, float]]]:
    root = Path(
        os.environ.get(
            "BIJUX_SWEDISH_PANEL_REPOSITORY", Path(__file__).resolve().parents[6]
        )
    )
    # read() checks all three source digests and retained panel/window identity.
    retained = shared_ppe.read(root)
    source = {name: (root / name).read_bytes() for name in shared_ppe.PINS}
    assert all(
        hashlib.sha256(data).hexdigest() == shared_ppe.PINS[name]
        for name, data in source.items()
    )
    report = json.loads(source[shared_ppe.REPORT])
    params = shared_ppe._parameters(source[shared_ppe.PARAMETERS])
    rows = [
        row
        for row in report["multisite_baseline_windows"]
        if row["grid_id"] == "779" and row["window_index"] in (1, 2)
    ]
    assert [row["window_index"] for row in rows] == [1, 2]
    assert len(retained["result_axes"]) == 45
    # Digest identifies this retained summary and window, not native sample IDs.
    pin = shared_ppe.PINS[shared_ppe.REPORT]
    result = []
    for row in rows:
        counts = row["selected_panel_counts_by_dataset"]["23013"]
        digest = hashlib.sha256(
            f"{pin}:779:{row['window_index']}:23013".encode()
        ).hexdigest()
        support = CountSupport(
            16622,
            23013,
            13366,
            row["younger_cal_bp"],
            row["older_cal_bp_exclusive"],
            digest,
        )
        result.append(
            ConditionalResultInput(
                f"window-{row['window_index']}",
                support,
                shared_ppe.TAXA,
                np.array(counts),
                np.ones(2),
                np.ones(2, dtype=bool),
            )
        )
    return result, params


def _exact(
    rows: list[ConditionalResultInput], means: list[float]
) -> tuple[list[list[F]], list[tuple[F, list[F]]]]:
    """Build exact covariance as a positive weighted sum of outer products."""
    size = 2 * len(rows)
    p = [F.from_float(float(x)) for x in means]
    # L Lᵀ is an explicitly declared correlated, positive definite PPE law.
    L = ((F(1, 8), F(0)), (F(1, 16), F(1, 8)))
    h = [[F(0), F(0)] for _ in range(size)]
    groups: dict[CountSupport, list[tuple[int, list[F], list[list[F]]]]] = {}
    for r, row in enumerate(rows):
        n = [F(int(x)) for x in row.counts]
        a = [1 / x for x in p]  # unit deposition is a declared hypothetical input
        w = [n[i] * a[i] for i in range(2)]
        total = sum(w)
        q = [x / total for x in w]
        jac = [
            [a[j] * (int(i == j) - q[i]) / total for j in range(2)] for i in range(2)
        ]
        for i in range(2):
            for j in range(2):
                h[2 * r + i][j] = -q[j] * (int(i == j) - q[i]) / p[j]
        groups.setdefault(row.support, []).append((r, n, jac))
    factors: list[tuple[F, list[F]]] = []
    for members in groups.values():
        n = members[0][1]
        weight = n[0] * n[1] / sum(n)
        vector = [F(0)] * size
        for r, _, jac in members:
            for i in range(2):
                vector[2 * r + i] = jac[i][0] - jac[i][1]
        factors.append((weight, vector))
    for column in range(2):
        factors.append(
            (
                F(1),
                [
                    sum((h[i][j] * L[j][column] for j in range(2)), F(0))
                    for i in range(size)
                ],
            )
        )
    matrix = [
        [
            sum((weight * v[i] * v[j] for weight, v in factors), F(0))
            for j in range(size)
        ]
        for i in range(size)
    ]
    return matrix, factors


def test_source_counts_joint_api_match_exact_gram() -> None:
    rows, params = _inputs()
    # The same count support appears twice under two declared geometries here
    # (both unit deposition); the other window has a separate count latent.
    rows = [rows[0], replace(rows[0], result_id="same-support"), rows[1]]
    covariance = np.array([[1 / 64, 1 / 128], [1 / 128, 5 / 256]])
    out = joint_fixed_site_covariance(
        tuple(rows),
        parameter_ids=shared_ppe.TAXA,
        ppe=np.array([x[0] for x in params]),
        ppe_covariance=covariance,
        assume_disjoint_window_count_independence=True,
        assume_distinct_unit_count_independence=False,
    )
    exact, factors = _exact(rows, [x[0] for x in params])
    assert out.distinct_count_supports == 2
    np.testing.assert_allclose(
        out.total_covariance, np.array(exact, dtype=float), rtol=3e-13, atol=1e-17
    )
    for i in range(6):
        for j in range(6):
            assert exact[i][j] == exact[j][i]
        for start in (0, 2, 4):
            assert exact[i][start] + exact[i][start + 1] == 0
    # For any real x, xᵀCx = Σ weight*(x·factor)² ≥ 0.
    assert all(weight >= 0 for weight, _ in factors)
    for direction in ([1, -1, 2, -2, 3, -3], [1, 0, -1, 0, 0, 0]):
        square = sum(
            weight * sum(F(x) * v for x, v in zip(direction, vector, strict=True)) ** 2
            for weight, vector in factors
        )
        direct = sum(
            F(direction[i] * direction[j]) * exact[i][j]
            for i in range(6)
            for j in range(6)
        )
        assert direct == square >= 0
    np.testing.assert_allclose(
        out.total_covariance[:2, :2], out.total_covariance[:2, 2:4], rtol=0, atol=1e-16
    )
    assert out.ppe_covariance[0, 4] != 0
    contrast = np.array([1.0, 0, 0, 0, -1, 0])
    exact_difference = exact[0][0] + exact[4][4] - 2 * exact[0][4]
    assert float(contrast @ out.total_covariance @ contrast) == pytest.approx(
        float(exact_difference), rel=3e-13, abs=1e-17
    )
    marginal = fixed_site_cover_covariance(
        rows[0].counts[None, :],
        np.ones((1, 2)),
        np.array([x[0] for x in params]),
        covariance,
        taxon_measured=np.ones((1, 2), dtype=bool),
    )
    np.testing.assert_allclose(
        marginal.total_covariance, out.total_covariance[:2, :2], rtol=3e-13, atol=1e-17
    )
    assert not np.array_equal(
        out.ppe_covariance,
        joint_fixed_site_covariance(
            tuple(rows),
            parameter_ids=shared_ppe.TAXA,
            ppe=np.array([x[0] for x in params]),
            ppe_covariance=np.diag(np.diag(covariance)),
            assume_disjoint_window_count_independence=True,
            assume_distinct_unit_count_independence=False,
        ).ppe_covariance,
    )


def test_source_window_overlap_and_changed_axis_refused() -> None:
    rows, params = _inputs()
    overlap = replace(rows[1], support=replace(rows[1].support, younger_cal_bp=200))

    def evaluate(
        inputs: tuple[ConditionalResultInput, ...],
    ) -> JointFixedSiteCovariance:
        return joint_fixed_site_covariance(
            inputs,
            parameter_ids=shared_ppe.TAXA,
            ppe=np.array([x[0] for x in params]),
            ppe_covariance=np.zeros((2, 2)),
            assume_disjoint_window_count_independence=True,
            assume_distinct_unit_count_independence=False,
        )

    with pytest.raises(ValidationError, match="overlap"):
        evaluate((rows[0], overlap))
    with pytest.raises(ValidationError):
        evaluate(
            (
                rows[0],
                replace(
                    rows[0],
                    result_id="changed",
                    parameter_ids=tuple(reversed(rows[0].parameter_ids)),
                ),
            )
        )


def test_zero_count_and_ppe_uncertainty() -> None:
    rows, params = _inputs()
    row = replace(rows[0], counts=np.array([10, 0]))
    out = joint_fixed_site_covariance(
        (row,),
        parameter_ids=shared_ppe.TAXA,
        ppe=np.array([x[0] for x in params]),
        ppe_covariance=np.zeros((2, 2)),
        assume_disjoint_window_count_independence=True,
        assume_distinct_unit_count_independence=False,
    )
    np.testing.assert_array_equal(out.total_covariance, np.zeros((2, 2)))
