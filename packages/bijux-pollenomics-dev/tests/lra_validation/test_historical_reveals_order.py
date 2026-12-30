"""Compare exact order extrema with the native historical variance calculation."""

from __future__ import annotations

import csv
from fractions import Fraction
import hashlib
from itertools import permutations
import json
import math
import os
from pathlib import Path

import numpy as np
import pytest

from bijux_pollenomics_dev.lra_validation.counting_coverage import PROTOCOL_SHA256
from bijux_pollenomics_dev.lra_validation.historical_reveals_order import (
    common_order_range,
    historical_site_terms,
)
from bijux_pollenomics_dev.lra_validation.wald_coverage_bounds import PROTOCOL
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.publication import individual_cover_variance

ROOT = Path(__file__).resolve().parents[4]


def test_common_order_extrema_match_every_small_panel_permutation() -> None:
    taxa = ("A", "B", "C", "D")
    ppe = [Fraction(x) for x in (2, 3, 1, 4)]
    diagonal = np.diag([0.01, 0.02, 0.005, 0.0])
    covariance = [
        [Fraction.from_float(float(value)) for value in row] for row in diagonal
    ]
    observations = (
        ([12, 9, 5, 4], [Fraction(x) for x in (4, 3, 6, 1)]),
        ([4, 10, 8, 11], [Fraction(x) for x in (2, 6, 3, 4)]),
    )
    terms = [
        historical_site_terms(taxa, counts, ppe, deposition, covariance)
        for counts, deposition in observations
    ]
    envelope = common_order_range(terms)
    observed = {}
    for key in permutations(range(len(taxa))):
        observed[tuple(taxa[i] for i in key)] = sum(
            sum(site.marginal_variances(key)) for site in terms
        )
        index = list(key)
        for site, (counts, deposition) in zip(terms, observations, strict=True):
            _, runtime = individual_cover_variance(
                np.asarray(counts)[index],
                np.asarray(ppe, dtype=float)[index],
                diagonal[np.ix_(index, index)],
                np.asarray(deposition, dtype=float)[index],
            )
            predicted = np.asarray(site.marginal_variances(key), dtype=float)[index]
            np.testing.assert_allclose(runtime, predicted, rtol=3e-15, atol=1e-17)
    assert envelope.minimum == min(observed.values())
    assert envelope.maximum == max(observed.values())
    assert observed[envelope.minimum_order] == envelope.minimum
    assert observed[envelope.maximum_order] == envelope.maximum

    counts, deposition = observations[0]
    index = [3, 1, 2, 0]
    fixed_before = fixed_site_cover_covariance(
        np.asarray([counts]),
        np.asarray([deposition], dtype=float),
        np.asarray(ppe, dtype=float),
        diagonal,
        taxon_measured=np.ones((1, len(taxa)), dtype=bool),
    )
    fixed_after = fixed_site_cover_covariance(
        np.asarray([counts])[:, index],
        np.asarray([deposition], dtype=float)[:, index],
        np.asarray(ppe, dtype=float)[index],
        diagonal[np.ix_(index, index)],
        taxon_measured=np.ones((1, len(taxa)), dtype=bool),
    )
    np.testing.assert_allclose(
        fixed_after.total_covariance,
        fixed_before.total_covariance[np.ix_(index, index)],
        rtol=3e-15,
        atol=1e-17,
    )
    covariance[0][1] = covariance[1][0] = Fraction(1, 1000)
    with pytest.raises(ValueError, match="diagonal PPE covariance"):
        historical_site_terms(taxa, counts, ppe, deposition, covariance)


def test_author_prepared_grid512_historical_order_witness() -> None:
    selected = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not selected:
        pytest.skip("Pinned author-reference capsule was not selected")
    raw = (ROOT / PROTOCOL).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PROTOCOL_SHA256
    protocol = json.loads(raw, parse_float=Fraction)
    source_path = ROOT / PROTOCOL.with_name("source-author-uncertainty.json")
    source_bytes = source_path.read_bytes()
    assert hashlib.sha256(source_bytes).hexdigest() == protocol["source_report_sha256"]
    source = json.loads(source_bytes, parse_float=Fraction)
    root = Path(selected)
    receipt_bytes = (root / "reference/receipt.json").read_bytes()
    assert hashlib.sha256(receipt_bytes).hexdigest() == (
        "947a0b65ea9237a285fefcb2a71e9d6cc3e02fd5493e77dad5f64c3e09d639f7"
    )
    inputs = json.loads(receipt_bytes)["input_files"]
    taxa = source["prepared_targets"]
    assert taxa == protocol["taxon_axis"]
    ppe = [Fraction(value) for value in source["ppe"]]
    covariance = [
        [Fraction(value) for value in row] for row in source["ppe_covariance"]
    ]
    terms = []
    observations = []
    for site_id, total, deposition in zip(
        source["site_ids"],
        source["selected_counts_by_site"],
        source["deposition"],
        strict=True,
    ):
        name = f"run.REVEALS.files/LRAready_{site_id}.csv"
        original = (root / "author" / name).read_bytes()
        assert hashlib.sha256(original).hexdigest() == inputs[name]
        rows = list(csv.reader(original.decode().splitlines()))
        age = str(source["window_midpoint_bp"])
        assert rows[0].count(age) == 1
        column = rows[0].index(age)
        assert len(rows[3:]) == len({row[0] for row in rows[3:]})
        counts_by_taxon = {row[0]: int(row[column]) for row in rows[3:]}
        counts = [counts_by_taxon[taxon] for taxon in taxa]
        assert sum(counts) == total
        terms.append(historical_site_terms(taxa, counts, ppe, deposition, covariance))
        observations.append((counts, deposition))
    envelope = common_order_range(terms)
    for order, extremum in (
        (envelope.minimum_order, envelope.minimum),
        (envelope.maximum_order, envelope.maximum),
    ):
        index = [taxa.index(name) for name in order]
        exact = sum(sum(site.marginal_variances(index)) for site in terms)
        assert exact == extremum
        native = Fraction()
        for counts, deposition in observations:
            _, variance = individual_cover_variance(
                np.asarray(counts)[index],
                np.asarray(ppe, dtype=float)[index],
                np.asarray(covariance, dtype=float)[np.ix_(index, index)],
                np.asarray(deposition, dtype=float)[index],
            )
            native += sum(Fraction.from_float(float(value)) for value in variance)
        assert math.isclose(native, extremum, rel_tol=3e-15)
    spread = (envelope.maximum - envelope.minimum) / envelope.minimum
    assert Fraction(59, 1000) < spread < Fraction(6, 100)
    largest_variance_ratio = Fraction()
    for site in terms:
        for i in range(len(taxa)):
            others = tuple(j for j in range(len(taxa)) if i != j)
            first = site.marginal_variances((i, *others))[i]
            last = site.marginal_variances((*others, i))[i]
            largest_variance_ratio = max(largest_variance_ratio, last / first)
    assert Fraction(436, 100) ** 2 < largest_variance_ratio < Fraction(438, 100) ** 2
