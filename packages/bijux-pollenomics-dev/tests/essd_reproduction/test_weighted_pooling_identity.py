"""Exact represented-weight identities on two distinct retained consumers."""

import csv
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_weighting,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions import (
    read_contributions,
)
from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.reconstruction.publication import (
    bootstrap_cover_variance_with_draws,
)


def _weighted(
    rows: list[list[Fraction]], ids: list[str]
) -> tuple[list[Fraction], list[Fraction]]:
    """Relate accumulated positive weights to their mass-weighted closed rows."""
    if (
        not rows
        or len(ids) != len(rows)
        or len(set(ids)) != len(ids)
        or any(not x for x in ids)
    ):
        raise ValueError("Distinct row identities are required")
    width = len(rows[0])
    if not width or any(
        len(row) != width
        or any(type(x) is not Fraction or x < 0 for x in row)
        or sum(row, Fraction()) <= 0
        for row in rows
    ):
        raise ValueError("Complete nonnegative rows with positive mass are required")
    masses = [sum(row, Fraction()) for row in rows]
    total = sum(masses, Fraction())
    pooled = [sum((row[j] for row in rows), Fraction()) / total for j in range(width)]
    closed = [[x / mass for x in row] for row, mass in zip(rows, masses, strict=True)]
    weighted = [
        sum(
            (mass * row[j] for mass, row in zip(masses, closed, strict=True)),
            Fraction(),
        )
        / total
        for j in range(width)
    ]
    assert pooled == weighted
    return pooled, masses


def _weighted_checker(primary: str | None, retained: str | None) -> str | None:
    """Keep the retained manual selector while refusing conflicting paths."""
    if primary and retained and primary != retained:
        raise ValueError("Weighted checker selectors differ")
    return primary or retained


def test_weighted_checker_alias_preserves_identity() -> None:
    assert _weighted_checker("/checker", None) == "/checker"
    assert _weighted_checker(None, "/checker") == "/checker"
    assert _weighted_checker("/checker", "/checker") == "/checker"
    assert _weighted_checker(None, None) is None
    with pytest.raises(ValueError, match="selectors differ"):
        _weighted_checker("/one", "/two")


def test_source_weighting_refuses_invalid_rows_and_keeps_pooling_conditions() -> None:
    rows = [
        [Fraction(9), Fraction(1)],
        [Fraction(1), Fraction(9)],
        [Fraction(1), Fraction(1)],
    ]
    pooled, masses = _weighted(rows, ["a", "b", "c"])
    assert pooled[0] == Fraction(1, 2) and masses == [10, 10, 2]
    unequal = [[Fraction(9), Fraction(1)], [Fraction(1), Fraction(1)]]
    value, _ = _weighted(unequal, ["a", "b"])
    assert value[0] == Fraction(5, 6) != (Fraction(9, 10) + Fraction(1, 2)) / 2
    equal = [[Fraction(9), Fraction(1)], [Fraction(1), Fraction(9)]]
    equal_value, equal_masses = _weighted(equal, ["a", "b"])
    assert equal_masses == [10, 10]
    assert equal_value[0] == (Fraction(9, 10) + Fraction(1, 10)) / 2
    # Pooling raw counts commutes with correction only for the same factor per taxon.
    counts = [[Fraction(8), Fraction(2)], [Fraction(2), Fraction(8)]]
    factors = [Fraction(2), Fraction(4)]
    corrected = [[row[j] / factors[j] for j in range(2)] for row in counts]
    pooled_corrected, _ = _weighted(corrected, ["a", "b"])
    after_pool, _ = _weighted(
        [[sum(row[j] for row in counts) / factors[j] for j in range(2)]], ["pooled"]
    )
    assert pooled_corrected == after_pool
    changed = [
        [counts[0][0] / 2, counts[0][1] / 4],
        [counts[1][0] / 4, counts[1][1] / 4],
    ]
    assert _weighted(changed, ["a", "b"])[0] != after_pool
    for broken, names in (
        ([], []),
        (rows, ["a", "a", "c"]),
        (rows + [[Fraction(0), Fraction(0)]], ["a", "b", "c", "zero"]),
        (rows[:-1], ["a", "b", "c"]),
        (rows + [[Fraction(1)]], ["a", "b", "c", "short"]),
    ):
        with pytest.raises(ValueError):
            _weighted(broken, names)


def test_actual_author_bootstrap_draw_weighting_and_variance() -> None:
    path = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not path:
        pytest.skip("Pinned author-reference capsule was not selected")
    root = Path(path)
    receipt_bytes = (root / "reference/receipt.json").read_bytes()
    assert (
        hashlib.sha256(receipt_bytes).hexdigest()
        == "947a0b65ea9237a285fefcb2a71e9d6cc3e02fd5493e77dad5f64c3e09d639f7"
    )
    receipt = json.loads(receipt_bytes)

    def verify() -> None:
        assert (root / "reference/receipt.json").read_bytes() == receipt_bytes
        for part, directory in (
            ("input_files", "author"),
            ("output_files", "reference"),
        ):
            for name, digest in receipt[part].items():
                assert (
                    hashlib.sha256((root / directory / name).read_bytes()).hexdigest()
                    == digest
                )

    verify()
    work = root / "author/run.REVEALS.files"
    names = (work / "site.list.512.csv").read_text().splitlines()
    assert len(names) == len(set(names))
    tables = [pd.read_csv(work / name, index_col=0) for name in names]
    parameters = pd.read_csv(work / "av-RPP.all.landclimII.csv", index_col=0)
    crosswalk = pd.read_csv(root / "reference/taxon-name-crosswalk.csv")
    assert parameters.index.tolist() == crosswalk["source"].tolist()
    assert all(
        table.index[2:].tolist() == crosswalk["prepared"].tolist() for table in tables
    )
    present = [i for i, table in enumerate(tables) if table.iloc[2:, 1].sum() > 0]
    assert present == [0, 2, 3, 4, 7, 8]
    owners = [names[i] for i in present]
    assert len(set(owners)) == 6
    counts = np.stack([tables[i].iloc[2:, 1].to_numpy(dtype=float) for i in present])
    radii = [float(cast(float, tables[i].iloc[0, 1])) for i in present]
    repository = Path(
        os.environ.get(
            "BIJUX_LANDCLIM_REPOSITORY",
            os.environ.get("BIJUX_BOKESJON_REPOSITORY", "."),
        )
    )
    metadata = (
        repository
        / "docs/report/publication-replay/landclim-study-inputs/records.jsonl"
    ).read_bytes()
    assert (
        hashlib.sha256(metadata).hexdigest()
        == "9ce0d30784d62b8d9f718994b471eb4c9cc839616a1647015ff91f5902a3828a"
    )
    metadata_rows = [
        {v["column"]: v["raw"] for v in json.loads(line)["values"]}
        for line in metadata.splitlines()
    ]
    for name, radius in zip(owners, radii, strict=True):
        owner = Path(name).stem.removeprefix("LRAready_")
        matching = [row for row in metadata_rows if row.get("csvfilename") == owner]
        assert len(matching) == 1
        assert matching[0]["siteType"] == "bog" and matching[0]["LCGRID_ID"] == "512"
        assert (
            matching[0]["100-350"] == "B" and float(matching[0]["siteradius"]) == radius
        )
    ppe = parameters["alpha"].to_numpy(dtype=float)
    speed = parameters["vg"].to_numpy(dtype=float)
    saved = np.loadtxt(
        root / "reference/512/bootstrap-bin-2.csv", delimiter=",", dtype=int, ndmin=2
    )
    assert saved.shape == (1000, 6)
    positions = {original: index for index, original in enumerate(present)}
    draws = np.array([[positions[int(x)] for x in row] for row in saved], dtype=int)
    deposition = np.stack(
        [publication_deposition(speed, radius, "lake", 3, 100000) for radius in radii]
    )
    mean, variance, closed = bootstrap_cover_variance_with_draws(
        counts, deposition, ppe, draws
    )
    corrected = counts / deposition
    pooled = np.sum(corrected[draws], axis=1)
    q = pooled / pooled.sum(axis=1, keepdims=True)
    qa = q / ppe
    assert qa.shape == closed.shape == (1000, len(ppe)) and np.isfinite(qa).all()
    exact_rows = [[Fraction.from_float(float(v)) for v in row] for row in qa]
    exact_mean, masses = _weighted(exact_rows, [str(i) for i in range(len(qa))])
    assert len(set(masses)) > 1
    omitted, _ = _weighted(exact_rows[:-1], [str(i) for i in range(len(qa) - 1)])
    assert omitted != exact_mean
    exact_closed = np.array(
        [
            [float(value / mass) for value in row]
            for row, mass in zip(exact_rows, masses, strict=True)
        ]
    )
    np.testing.assert_allclose(closed, exact_closed, rtol=3e-15, atol=0)
    np.testing.assert_allclose(
        mean, np.array(exact_mean, dtype=float), rtol=3e-13, atol=1e-15
    )
    # Source spread uses each individually closed draw and the sample denominator 999.
    wrong_denominator_gap = []
    for j in range(len(ppe)):
        column = [Fraction.from_float(float(x)) for x in closed[:, j]]
        total = sum(column, Fraction())
        sample_variance = (
            sum((x * x for x in column), Fraction()) - total * total / 1000
        ) / 999
        assert variance[j] == pytest.approx(float(sample_variance), rel=1e-8, abs=2e-15)
        if sample_variance:
            assert sample_variance != sample_variance * Fraction(999, 1000)
        wrong_denominator_gap.append(
            abs(variance[j] - float(sample_variance * Fraction(999, 1000)))
        )
    assert max(wrong_denominator_gap) > 1e-12
    reference_mean = pd.read_csv(root / "reference/512/regional-cover.csv", index_col=0)
    assert reference_mean.index.tolist() == parameters.index.tolist()
    np.testing.assert_allclose(mean, reference_mean.iloc[:, 1], rtol=1e-10, atol=1e-11)
    verify()
    assert (
        repository
        / "docs/report/publication-replay/landclim-study-inputs/records.jsonl"
    ).read_bytes() == metadata


def test_actual_bokesjon_common_response_pooling(tmp_path: Path) -> None:
    path = os.environ.get("BIJUX_BOKESJON_REPOSITORY")
    if not path:
        pytest.skip("Pinned Bokesjon repository was not selected")
    root = Path(path)
    before = read_contributions(root, sites=("BOKE",))
    samples = before["sites"]["BOKE"]["samples"]
    assert [s["sample_id"] for s in samples] == sample_weighting.OWNERS
    counts = [
        [s["panel_counts"][taxon] for taxon in ("Betula", "Ulmus")] for s in samples
    ]
    # The maintained host run binds the source request, products and deposition axis.
    normalizer = os.environ.get("BIJUX_LRA_NORMALIZATION_CHECKER")
    weighted = _weighted_checker(
        os.environ.get("BIJUX_LRA_WEIGHTED_CHECKER"),
        os.environ.get("BIJUX_LRA_WEIGHTED_NORMALIZATION_CHECKER"),
    )
    if bool(normalizer) != bool(weighted):
        raise ValueError(
            "Both retained normalization checkers must be selected together"
        )
    result = sample_weighting.run(
        root,
        tmp_path / "bokesjon-pooled",
        normalization_checker=Path(normalizer) if normalizer else None,
        weighted_normalization_checker=Path(weighted) if weighted else None,
    )
    if weighted:
        assert "normalization_witness_sha256" in result
    assert result["pooled_betula_percent"] == pytest.approx(51.9470573)
    assert result["equal_sample_betula_percent"] == pytest.approx(53.0649247)
    with (tmp_path / "bokesjon-pooled/pooled/numerical/deposition_factors.csv").open(
        newline=""
    ) as stream:
        factor_rows = list(csv.DictReader(stream))
    assert [row["index"] for row in factor_rows] == ["Betula", "Ulmus"]
    factors = [Fraction.from_float(float(row["K"])) for row in factor_rows]
    request_bytes = (root / sample_weighting.REQUEST).read_bytes()
    assert hashlib.sha256(request_bytes).hexdigest() == sample_weighting.REQUEST_SHA256
    request = json.loads(request_bytes)
    ppe = [
        Fraction.from_float(
            float(
                next(
                    row["ppe"] for row in request["parameters"] if row["taxon"] == taxon
                )
            )
        )
        for taxon in ("Betula", "Ulmus")
    ]
    weights = [
        [Fraction(row[j]) / (factors[j] * ppe[j]) for j in range(2)] for row in counts
    ]
    pooled, masses = _weighted(weights, [str(s["sample_id"]) for s in samples])
    assert len(set(masses)) == 3
    pooled_counts = [sum(row[j] for row in counts) for j in range(2)]
    corrected = [[Fraction(pooled_counts[j]) / (factors[j] * ppe[j]) for j in range(2)]]
    assert _weighted(corrected, ["pooled"])[0] == pooled
    assert float(100 * pooled[0]) == pytest.approx(
        result["pooled_betula_percent"], abs=1e-10
    )
    assert read_contributions(root, sites=("BOKE",)) == before
    assert (root / sample_weighting.REQUEST).read_bytes() == request_bytes
