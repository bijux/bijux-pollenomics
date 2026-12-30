"""Exact finite REVEALS panels on synthetic and retained consumer inputs."""

from __future__ import annotations

from copy import deepcopy
import csv
from fractions import Fraction
import hashlib
import json
from math import lcm
import os
from pathlib import Path
import runpy
import subprocess
from typing import Any, cast

import numpy as np
import pandas as pd
import pytest

from bijux_pollenomics_lra.dispersal.publication import publication_deposition
from bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward import (
    checked_two_taxon_forward,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover


def request(
    names: list[str], counts: list[int], ppe: list[float], deposition: list[float]
) -> dict[str, Any]:
    if len({len(names), len(counts), len(ppe), len(deposition)}) != 1:
        raise ValueError("Panel axes differ")
    factors = [
        (Fraction.from_float(a), Fraction.from_float(b))
        for a, b in zip(ppe, deposition, strict=True)
    ]
    if any(a <= 0 or b <= 0 for a, b in factors) or any(n < 0 for n in counts):
        raise ValueError("Positive responses and nonnegative counts required")
    weights = [Fraction(n) / (a * b) for n, (a, b) in zip(counts, factors, strict=True)]
    scale = lcm(*(w.denominator for w in weights))
    encoded = [int(w * scale) for w in weights]
    total = sum(encoded)
    if not total:
        raise ValueError("Positive total weight required")
    entries = []
    for name, count, (a, b), weight in zip(
        names, counts, factors, encoded, strict=True
    ):
        entries.append(
            {
                "id": name,
                "count": count,
                "ppeNum": a.numerator,
                "ppeDen": a.denominator,
                "depositionNum": b.numerator,
                "depositionDen": b.denominator,
                "weight": weight,
                "shareNum": weight,
                "shareDen": total,
            }
        )
    return {"entries": entries, "scale": scale, "total": total}


def check(payload: dict[str, Any]) -> str:
    checker = os.environ.get("BIJUX_LRA_FINITE_PANEL_CHECKER")
    if checker is None:
        pytest.skip("Compiled finite-panel checker was not selected")
    result = subprocess.run(
        [checker],
        input=json.dumps(payload).encode(),
        capture_output=True,
        timeout=30,
        check=False,
    )
    assert (result.returncode, result.stdout) in (
        (0, b"accepted\n"),
        (1, b"rejected\n"),
        (2, b"resource_limit\n"),
    )
    return result.stdout.decode().strip()


def test_exact_panel_controls_and_bounded_refusal() -> None:
    if not os.environ.get("BIJUX_LRA_FINITE_PANEL_CHECKER"):
        pytest.skip("Compiled finite-panel checker was not selected")
    names = ["birch", "pine", "grass"]
    counts, ppe, dep = [8, 2, 0], [2.0, 1.0, 1.0], [1.0, 2.0, 3.0]
    base = request(names, counts, ppe, dep)
    assert check(base) == "accepted"
    production_rescale = deepcopy(base)
    production_rescale["scale"] *= 3
    production_rescale["total"] *= 2
    for entry in production_rescale["entries"]:
        entry["ppeNum"] *= 3
        entry["ppeDen"] *= 2
        entry["weight"] *= 2
    assert check(production_rescale) == "accepted"
    broken_rescale = deepcopy(production_rescale)
    broken_rescale["entries"][0]["ppeDen"] = 0
    assert check(broken_rescale) == "rejected"
    broken_rescale = deepcopy(production_rescale)
    broken_rescale["entries"][0]["ppeNum"] += 1
    assert check(broken_rescale) == "rejected"
    with pytest.raises(ValueError, match="Panel axes differ"):
        request(names, counts, ppe[:-1], dep)
    with pytest.raises(ValueError, match="Positive responses"):
        request(names, counts, [0.0, *ppe[1:]], dep)
    varied = deepcopy(base)
    for index, entry in enumerate(varied["entries"]):
        represented = Fraction(entry["shareNum"], entry["shareDen"])
        entry["shareNum"] = represented.numerator * (index + 2)
        entry["shareDen"] = represented.denominator * (index + 2)
    assert len({entry["shareDen"] for entry in varied["entries"]}) > 1
    assert (
        sum(
            (
                Fraction(entry["shareNum"], entry["shareDen"])
                for entry in varied["entries"]
            ),
            Fraction(),
        )
        == 1
    )
    assert check(varied) == "accepted"
    changed_denominator = deepcopy(varied)
    changed_denominator["entries"][0]["shareDen"] += 1
    assert check(changed_denominator) == "rejected"
    zero_denominator = deepcopy(varied)
    zero_denominator["entries"][0]["shareDen"] = 0
    assert check(zero_denominator) == "rejected"
    assert check(request(names[::-1], counts[::-1], ppe[::-1], dep[::-1])) == "accepted"
    assert check(request(names, [n * 7 for n in counts], ppe, dep)) == "accepted"
    for change in ("factor", "share", "duplicate", "zero"):
        bad = deepcopy(base)
        if change == "factor":
            bad["entries"][0]["ppeNum"] += 1
        elif change == "share":
            bad["entries"][0]["shareNum"] += 1
        elif change == "duplicate":
            bad["entries"][1]["id"] = bad["entries"][0]["id"]
        else:
            bad["total"] = 0
        assert check(bad) == "rejected"
    oversized = deepcopy(base)
    oversized["entries"] = [deepcopy(base["entries"][0]) for _ in range(65)]
    assert check(oversized) == "resource_limit"
    oversized = deepcopy(base)
    oversized["scale"] = 1 << 4096
    assert check(oversized) == "resource_limit"
    oversized = deepcopy(base)
    oversized["entries"][0]["id"] = "x" * 262145
    assert check(oversized) == "resource_limit"
    synthetic_names = [f"taxon_{i}" for i in range(31)]
    assert (
        check(request(synthetic_names, list(range(31)), [1.0] * 31, [2.0] * 31))
        == "accepted"
    )
    with pytest.raises(ValueError, match="Positive total"):
        request(names, [0, 0, 0], ppe, dep)


def test_inverse_forward_and_multiplicative_bound() -> None:
    base = [Fraction(1, 4), Fraction(3, 4), Fraction(0)]
    factors = [Fraction(1), Fraction(3), Fraction(2)]
    mu = sum((p * r for p, r in zip(base, factors, strict=True)), Fraction())
    altered = [p * r / mu for p, r in zip(base, factors, strict=True)]
    low, high = min(factors), max(factors)
    distance = sum((abs(a - b) for a, b in zip(base, altered, strict=True)), Fraction())
    assert distance <= 2 * (high - mu) * (mu - low) / ((high - low) * mu)
    assert [p * 4 / sum((x * 4 for x in base), Fraction()) for p in base] == base
    assert altered != base
    with_background = [base[0] + Fraction(1, 10), base[1], base[2]]
    assert [x / sum(with_background) for x in with_background] != base

    counts, ppe, deposition = [8, 2], [2.0, 1.0], [1.0, 2.0]
    cover = (reveals_cover(counts, ppe, deposition, round_digits=None) / 100).tolist()
    direct = np.array(counts) / sum(counts)
    common = checked_two_taxon_forward(cover, [0.0, 0.0], [deposition], [1.0], ppe)
    changed = checked_two_taxon_forward(
        cover, [0.0, 0.0], [deposition], [1.0], [1.0, 2.0]
    )
    background = checked_two_taxon_forward(cover, [0.1, 0.0], [deposition], [1.0], ppe)
    np.testing.assert_allclose(common.pollen_fraction, direct, rtol=0, atol=1e-15)
    assert not np.allclose(changed.pollen_fraction, direct)
    assert not np.allclose(background.pollen_fraction, direct)


def test_retained_abborrtjarnen_two_taxon_inverse_forward() -> None:
    if not os.environ.get("BIJUX_LRA_FINITE_PANEL_CHECKER"):
        pytest.skip("Compiled finite-panel checker was not selected")
    root = Path(__file__).resolve().parents[4]
    replay_path = (
        root
        / "reports/science/pollen-reconstruction/abborrtjarnen-panel-support/replay.py"
    )
    replay = runpy.run_path(str(replay_path))
    predictions = replay["_read_bound"](
        "heldout-predictions.json", replay["HELDOUT_PREDICTIONS_SHA"]
    )
    protocol = replay["_read_bound"](
        "heldout-protocol.json", replay["HELDOUT_PROTOCOL_SHA"]
    )
    scores = replay["_read_bound"]("heldout-scores.json", replay["HELDOUT_SCORES_SHA"])
    ledger = replay["_read_bound"]("leave-one-out.json", replay["LOO_SHA"])
    assert len(scores["folds"]) == 105 and len(ledger) == 106
    assert (
        sum(row.get("status") == "one_sample_leave_one_out_undefined" for row in ledger)
        == 1
    )
    names = protocol["panel"]
    assert names == ["Betula", "Pinus sylvestris"] and len(predictions["folds"]) == 105
    product = root / replay["TWO_PRODUCT"]
    replay["read_lra_product"](product, expected_manifest_sha256=replay["TWO_MANIFEST"])
    factors = replay["_factors"](product)
    config = json.loads((product / "request.json").read_bytes())
    productivity = {row["taxon"]: float(row["ppe"]) for row in config["parameters"]}
    ppe = [productivity[name] for name in names]
    deposition = [float(factors[name]) for name in names]
    for fold_index, (row, score) in enumerate(
        zip(predictions["folds"], scores["folds"], strict=True)
    ):
        assert (row["window"], row["train"], row["target"]) == (
            score["window"],
            score["train"],
            score["target"],
        )
        counts = row["train_counts"]
        panel = request(names, counts, ppe, deposition)
        assert check(panel) == "accepted"
        if fold_index == 0:
            varied_panel = deepcopy(panel)
            for index, entry in enumerate(varied_panel["entries"]):
                represented = Fraction(entry["shareNum"], entry["shareDen"])
                entry["shareNum"] = represented.numerator * (index + 2)
                entry["shareDen"] = represented.denominator * (index + 2)
            if len({entry["shareDen"] for entry in varied_panel["entries"]}) < 2:
                pytest.fail(
                    "retained panel did not exercise distinct denominators",
                    pytrace=False,
                )
            assert check(varied_panel) == "accepted"
            if (
                sum(
                    (
                        Fraction(entry["shareNum"], entry["shareDen"])
                        for entry in varied_panel["entries"]
                    ),
                    Fraction(),
                )
                != 1
            ):
                pytest.fail("retained panel failed exact closure", pytrace=False)
        cover, forward, direct = replay["_predict_training"](counts, deposition, ppe)
        np.testing.assert_allclose(cover, row["reveals"], rtol=0, atol=1e-12)
        np.testing.assert_allclose(forward, direct, rtol=0, atol=1e-12)
        np.testing.assert_allclose(forward, row["forward"], rtol=0, atol=1e-12)
        exact = [
            Fraction(entry["shareNum"], entry["shareDen"]) for entry in panel["entries"]
        ]
        forward_exact = [
            value * Fraction.from_float(p) * Fraction.from_float(d)
            for value, p, d in zip(exact, ppe, deposition, strict=True)
        ]
        assert [x / sum(forward_exact) for x in forward_exact] == [
            Fraction(n, sum(counts)) for n in counts
        ]


def test_author_example_31_taxon_one_owner() -> None:
    selected = os.environ.get("BIJUX_LANDCLIM_AUTHOR_REFERENCE")
    if not selected:
        pytest.skip("Pinned author-reference capsule was not selected")
    root = Path(selected)
    receipt_bytes = (root / "reference/receipt.json").read_bytes()
    assert hashlib.sha256(receipt_bytes).hexdigest() == (
        "947a0b65ea9237a285fefcb2a71e9d6cc3e02fd5493e77dad5f64c3e09d639f7"
    )
    receipt = json.loads(receipt_bytes)
    for section, directory in (
        ("input_files", "author"),
        ("output_files", "reference"),
    ):
        for name, digest in receipt[section].items():
            assert (
                hashlib.sha256((root / directory / name).read_bytes()).hexdigest()
                == digest
            )
    work = root / "author/run.REVEALS.files"
    names = (work / "site.list.512.csv").read_text().splitlines()
    tables = [pd.read_csv(work / name, index_col=0) for name in names]
    parameters = pd.read_csv(work / "av-RPP.all.landclimII.csv", index_col=0)
    crosswalk = pd.read_csv(root / "reference/taxon-name-crosswalk.csv")
    assert parameters.index.tolist() == crosswalk["source"].tolist()
    assert len(parameters) == 31 and len(names) == len(set(names))
    table = next(table for table in tables if table.iloc[2:, 1].sum() > 0)
    assert table.index[2:].tolist() == crosswalk["prepared"].tolist()
    raw = table.iloc[2:, 1].to_numpy(dtype=float)
    assert np.isfinite(raw).all() and np.all(raw == np.floor(raw))
    counts = [int(value) for value in raw]
    ppe = parameters["alpha"].to_numpy(dtype=float).tolist()
    fall_speed = parameters["vg"].to_numpy(dtype=float)
    radius = float(cast(float, table.iloc[0, 1]))
    deposition = publication_deposition(fall_speed, radius, "lake", 3, 100000).tolist()
    panel = request(parameters.index.tolist(), counts, ppe, deposition)
    assert check(panel) == "accepted"
    exact = [float(Fraction(e["shareNum"], e["shareDen"])) for e in panel["entries"]]
    np.testing.assert_allclose(
        reveals_cover(counts, ppe, deposition, round_digits=None) / 100,
        exact,
        rtol=3e-13,
        atol=1e-15,
    )
    twice_ppe = [2 * value for value in ppe]
    scaled = request(parameters.index.tolist(), counts, twice_ppe, deposition)
    assert check(scaled) == "accepted"
    assert [Fraction(e["shareNum"], e["shareDen"]) for e in scaled["entries"]] == [
        Fraction(e["shareNum"], e["shareDen"]) for e in panel["entries"]
    ]
    np.testing.assert_allclose(
        reveals_cover(counts, twice_ppe, deposition, round_digits=None) / 100,
        exact,
        rtol=3e-13,
        atol=1e-15,
    )
    assert (root / "reference/receipt.json").read_bytes() == receipt_bytes
    for section, directory in (
        ("input_files", "author"),
        ("output_files", "reference"),
    ):
        for name, digest in receipt[section].items():
            assert (
                hashlib.sha256((root / directory / name).read_bytes()).hexdigest()
                == digest
            )


def test_bokesjon_three_taxon_source_consumer(tmp_path: Path) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
        sample_weighting,
    )

    root = Path(__file__).resolve().parents[4]
    output = tmp_path / "bokesjon"
    result = sample_weighting.run(root, output, three_taxon_panel=True)
    observed = result["ancient_three_taxon_panel"]
    names = observed["taxa"]
    assert names == ["Betula", "Fraxinus", "Ulmus"]
    assert observed["sample_ids"] == [552419, 552422, 552421]
    counts = observed["counts"]
    assert counts == [570, 94, 105]
    with (output / "three-taxon/numerical/deposition_factors.csv").open(
        newline=""
    ) as stream:
        factors = {row["index"]: float(row["K"]) for row in csv.DictReader(stream)}
    config = json.loads((root / sample_weighting.REQUEST).read_bytes())
    ppes = {row["taxon"]: float(row["ppe"]) for row in config["parameters"]}
    panel = request(
        names, counts, [ppes[name] for name in names], [factors[name] for name in names]
    )
    assert check(panel) == "accepted"
    for entry, retained in zip(
        panel["entries"], observed["exact_percent"], strict=True
    ):
        assert 100 * Fraction(entry["shareNum"], entry["shareDen"]) == Fraction(
            retained
        )


def test_common_rational_productivity_scale_preserves_five_taxon_shares() -> None:
    taxa = ["Betula", "Ulmus", "Fraxinus", "Pinus", "Poaceae"]
    counts = [32, 19, 0, 11, 4]
    ppe = [1.0, 0.5, 2.0, 4.0, 0.25]
    deposition = [0.25, 0.5, 0.75, 1.0, 0.125]
    scaled = [1.5 * value for value in ppe]
    original = request(taxa, counts, ppe, deposition)
    changed = request(taxa, counts, scaled, deposition)

    def shares(panel: dict[str, Any]) -> list[Fraction]:
        return [Fraction(row["shareNum"], row["shareDen"]) for row in panel["entries"]]

    assert shares(original) == shares(changed)
    single_reference = request(taxa, counts, [scaled[0], *ppe[1:]], deposition)
    assert shares(single_reference) != shares(original)
    np.testing.assert_allclose(
        reveals_cover(counts, scaled, deposition, round_digits=None) / 100,
        [float(value) for value in shares(original)],
        rtol=3e-13,
        atol=1e-15,
    )
    if os.environ.get("BIJUX_LRA_FINITE_PANEL_CHECKER"):
        assert check(original) == check(changed) == "accepted"
        altered = deepcopy(changed)
        altered["entries"][0]["ppeNum"] = 0
        assert check(altered) == "rejected"
