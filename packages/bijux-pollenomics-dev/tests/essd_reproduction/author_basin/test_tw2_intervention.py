"""Conditionally contrast author-example lake and bog deposition."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.reconstruction.publication import (
    bootstrap_cover_variance_with_draws,
)

RECEIPT = "947a0b65ea9237a285fefcb2a71e9d6cc3e02fd5493e77dad5f64c3e09d639f7"
METADATA = "9ce0d30784d62b8d9f718994b471eb4c9cc839616a1647015ff91f5902a3828a"


def check_metadata(
    owners: list[str], radii: list[float], rows: list[dict[str, str]]
) -> None:
    """Bind exactly one declared bog metadata row per filename and radius."""
    if len(owners) != 6 or len(set(owners)) != 6 or len(radii) != 6:
        raise ValueError("invalid owner axis")
    for owner, radius in zip(owners, radii, strict=True):
        matches = [row for row in rows if row.get("csvfilename") == owner]
        if len(matches) != 1:
            raise ValueError("metadata filename is absent or ambiguous")
        row = matches[0]
        if (
            row.get("siteType") != "bog"
            or row.get("LCGRID_ID") != "512"
            or row.get("100-350") != "B"
            or float(row["siteradius"]) != radius
        ):
            raise ValueError("metadata support differs")


def test_metadata_refuses_mismatch_and_ambiguity() -> None:
    owners = [f"site{i}" for i in range(6)]
    rows = [
        {
            "csvfilename": name,
            "siteType": "bog",
            "LCGRID_ID": "512",
            "100-350": "B",
            "siteradius": "10",
        }
        for name in owners
    ]
    check_metadata(owners, [10.0] * 6, rows)
    with pytest.raises(ValueError, match="ambiguous"):
        check_metadata(owners, [10.0] * 6, rows + [rows[0]])
    with pytest.raises(ValueError, match="owner axis"):
        check_metadata(owners[:-1] + owners[:1], [10.0] * 6, rows)
    for field, wrong in (
        ("siteType", "lake"),
        ("100-350", "-"),
        ("LCGRID_ID", "562"),
        ("siteradius", "11"),
    ):
        altered = [dict(row) for row in rows]
        altered[0][field] = wrong
        with pytest.raises(ValueError, match="support"):
            check_metadata(owners, [10.0] * 6, altered)


def test_source_bound_paired_basin_intervention() -> None:
    configured = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not configured:
        pytest.skip("author-reference capsule not provided")
    root = Path(configured)
    receipt_path = root / "reference/receipt.json"
    assert hashlib.sha256(receipt_path.read_bytes()).hexdigest() == RECEIPT
    receipt = json.loads(receipt_path.read_bytes())
    source = root / "author"
    for name, digest in receipt["input_files"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest
    for name, digest in receipt["output_files"].items():
        assert (
            hashlib.sha256((root / "reference" / name).read_bytes()).hexdigest()
            == digest
        )
    repo = Path(
        os.environ.get(
            "BIJUX_LANDCLIM_REPOSITORY", str(Path(__file__).resolve().parents[5])
        )
    )
    metadata = (
        repo / "docs/report/publication-replay/landclim-study-inputs/records.jsonl"
    )
    data = metadata.read_bytes()
    assert hashlib.sha256(data).hexdigest() == METADATA
    records = [json.loads(line) for line in data.splitlines()]
    assert len(records) == 1128
    rows = [
        {item["column"]: item["raw"] for item in record["values"]} for record in records
    ]
    working = source / "run.REVEALS.files"
    names = (working / "site.list.512.csv").read_text().splitlines()
    tables = [pd.read_csv(working / name, index_col=0) for name in names]
    params = pd.read_csv(working / "av-RPP.all.landclimII.csv", index_col=0)
    crosswalk = pd.read_csv(root / "reference/taxon-name-crosswalk.csv")
    assert params.index.tolist() == crosswalk["source"].tolist()
    assert all(
        table.index[2:].tolist() == crosswalk["prepared"].tolist() for table in tables
    )
    present = [i for i, table in enumerate(tables) if table.iloc[2:, 1].sum() > 0]
    assert present == [0, 2, 3, 4, 7, 8]
    owners = [Path(names[i]).stem.removeprefix("LRAready_") for i in present]
    radii = [float(cast(float, tables[i].iloc[0, 1])) for i in present]
    assert all(tables[i].iloc[1, 1] == 2 for i in present)
    check_metadata(owners, radii, rows)
    counts = np.stack([tables[i].iloc[2:, 1].to_numpy(dtype=float) for i in present])
    ppe = params["alpha"].to_numpy(dtype=float)
    speed = params["vg"].to_numpy(dtype=float)
    saved = np.loadtxt(
        root / "reference/512/bootstrap-bin-2.csv", delimiter=",", dtype=int, ndmin=2
    )
    inverse = {site: index for index, site in enumerate(present)}
    assert saved.shape == (1000, 6)
    draws = np.array([[inverse[x] for x in row] for row in saved], dtype=int)
    captured = [array.copy() for array in (counts, ppe, speed, draws)]
    outcomes = {}
    for basin in ("lake", "peatland"):
        deposition = np.stack(
            [
                publication_deposition(speed, radius, basin, 3, 100000)
                for radius in radii
            ]
        )
        assert np.isfinite(deposition).all() and (deposition > 0).all()
        outcomes[basin] = bootstrap_cover_variance_with_draws(
            counts, deposition, ppe, draws
        )
    for actual, original in zip((counts, ppe, speed, draws), captured, strict=True):
        np.testing.assert_array_equal(actual, original)
    lake, bog = outcomes["lake"], outcomes["peatland"]
    reference_mean = pd.read_csv(root / "reference/512/regional-cover.csv", index_col=0)
    reference_se = pd.read_csv(root / "reference/512/regional-se.csv", index_col=0)
    assert (
        reference_mean.index.tolist()
        == params.index.tolist()
        == reference_se.index.tolist()
    )
    np.testing.assert_allclose(
        lake[0], reference_mean.iloc[:, 1], rtol=1e-10, atol=1e-11
    )
    np.testing.assert_allclose(
        np.sqrt(lake[1]), reference_se.iloc[:, 1], rtol=1e-9, atol=5e-8
    )
    mean_diff = (bog[0] - lake[0]) * 100
    se_diff = (np.sqrt(bog[1]) - np.sqrt(lake[1])) * 100
    assert np.abs(mean_diff).sum() == pytest.approx(12.154865751042886, abs=1e-8)
    assert np.abs(se_diff).sum() == pytest.approx(3.4828007687591276, abs=1e-8)
    assert params.index[int(np.argmax(np.abs(mean_diff)))] == "Calluna vulgaris"
    assert np.abs(mean_diff).max() == pytest.approx(4.896417007519806, abs=1e-8)
    assert np.all(np.any(lake[2] != bog[2], axis=1))
    assert hashlib.sha256(receipt_path.read_bytes()).hexdigest() == RECEIPT
    assert hashlib.sha256(metadata.read_bytes()).hexdigest() == METADATA
    for name, digest in receipt["input_files"].items():
        assert hashlib.sha256((source / name).read_bytes()).hexdigest() == digest
    for name, digest in receipt["output_files"].items():
        assert (
            hashlib.sha256((root / "reference" / name).read_bytes()).hexdigest()
            == digest
        )
