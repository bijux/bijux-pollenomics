"""The selected BÖKE sampled curve keeps all owners and source limitations."""

from __future__ import annotations

from copy import deepcopy
from decimal import Decimal
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot import (
    sample_contributions,
    sampled_age_depth,
)


def _document() -> dict[str, Any]:
    return {
        "rows": [
            {
                "site": {
                    "siteid": 28872,
                    "dataset": {"datasetid": 54001},
                    "collectionunit": {
                        "collectionunitid": 39241,
                        "dataset": {
                            "datasetid": 54001,
                            "samples": [
                                {
                                    "sampleid": 1,
                                    "depth": Decimal("1.1"),
                                    "ages": [
                                        {
                                            "chronologyid": 38422,
                                            "agetype": "Calibrated radiocarbon years BP",
                                            "age": Decimal("-2.1"),
                                            "ageyounger": None,
                                            "ageolder": None,
                                        }
                                    ],
                                },
                                {
                                    "sampleid": 2,
                                    "depth": Decimal("2.1"),
                                    "ages": [
                                        {
                                            "chronologyid": 38422,
                                            "agetype": "Calibrated radiocarbon years BP",
                                            "age": Decimal("2.0"),
                                            "ageyounger": None,
                                            "ageolder": None,
                                        }
                                    ],
                                },
                            ],
                        },
                        "chronologies": [
                            {
                                "chronology": {
                                    "chronologyid": 38422,
                                    "chronology": {
                                        "modelagetype": "Calibrated radiocarbon years BP"
                                    },
                                }
                            }
                        ],
                    },
                }
            }
        ]
    }


def test_sampled_curve_detects_inversion_and_ambiguous_depth() -> None:
    document = _document()
    result = sampled_age_depth.summarize(document)
    assert result["source_sample_count"] == 2
    assert result["negative_age_owner_ids"] == [1]
    assert result["adjacent_comparisons"] == 1
    assert result["inversions"] == []
    assert result["order_status"] == "nondecreasing"
    inverse = deepcopy(document)
    inverse["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]["ages"][0][
        "age"
    ] = Decimal("-3")
    changed = sampled_age_depth.summarize(inverse)
    assert changed["order_status"] == "inversion_observed"
    assert changed["inversions"] == [{"shallower_sample_id": 1, "deeper_sample_id": 2}]
    tied = deepcopy(document)
    tied["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]["depth"] = (
        Decimal("1.1")
    )
    changed = sampled_age_depth.summarize(tied)
    assert changed["order_status"] == "ambiguous_depth"
    assert changed["adjacent_comparisons"] is None
    assert changed["inversions"] is None and changed["equal_age_pairs"] is None
    assert len(changed["owners"]) == 2


def test_ordered_samples_allow_an_overshooting_interpolant() -> None:
    result = sampled_age_depth.summarize(_document())
    start, end = [Decimal(owner["point_age_bp"]) for owner in result["owners"]]

    def interpolant(fraction: Decimal) -> Decimal:
        return start + (end - start) * fraction + 40 * fraction * (1 - fraction)

    assert interpolant(Decimal(0)) == start < end == interpolant(Decimal(1))
    assert interpolant(Decimal("0.5")) > end
    assert result["order_status"] == "nondecreasing"
    assert result["continuous_monotonicity"] == "unverified"


def test_sampled_curve_keeps_negative_age_when_depth_unknown() -> None:
    document = _document()
    document["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]["depth"] = (
        None
    )
    result = sampled_age_depth.summarize(document)
    assert len(result["owners"]) == 2
    assert result["negative_age_owner_ids"] == [1]
    assert result["order_status"] == "unknown_support"
    assert result["adjacent_comparisons"] is None
    assert result["inversions"] is None and result["equal_age_pairs"] is None


def test_sampled_curve_allows_equal_ages_without_claiming_strict_order() -> None:
    document = _document()
    sample = document["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]
    sample["ages"][0]["age"] = Decimal("-2.1")
    result = sampled_age_depth.summarize(document)
    assert result["order_status"] == "nondecreasing"
    assert result["equal_age_pairs"] == 1 and result["inversions"] == []


def test_sampled_curve_keeps_ambiguous_selected_age_as_unknown() -> None:
    document = _document()
    sample = document["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][0]
    sample["ages"].append(deepcopy(sample["ages"][0]))
    result = sampled_age_depth.summarize(document)
    assert len(result["owners"]) == 2
    assert result["owners"][0]["selected_age_claim_count"] == 2
    assert result["order_status"] == "unknown_support"
    assert result["adjacent_comparisons"] is None


def test_real_public_boke_sampled_curve_and_default_reader(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = Path(
        os.environ.get("BIJUX_BOKE_SOURCE_ROOT", Path(__file__).resolve().parents[6])
    )
    original = sample_contributions._pinned_bytes

    def boke_only(path: Path, size: int, digest: str) -> bytes:
        assert path.name != sample_contributions.SOURCES["KRAG"][0]
        return original(path, size, digest)

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", boke_only)
    base = sample_contributions.read_contributions(root, sites=("BOKE",))
    result = sample_contributions.read_contributions(
        root, sites=("BOKE",), include_sampled_age_depth=True
    )
    assert "sampled_age_depth" not in base["sites"]["BOKE"]
    curve = result["sites"]["BOKE"]["sampled_age_depth"]
    assert curve["source_sample_count"] == len(curve["owners"]) == 52
    assert curve["adjacent_comparisons"] == 51
    assert curve["order_status"] == "nondecreasing" and curve["inversions"] == []
    assert curve["equal_age_pairs"] == 0
    assert len(curve["negative_age_owner_ids"]) == 2
    assert curve["chronology_id"] == 38422
    assert "not an uncertainty" in curve["scope"]


def test_compiled_sampled_order_consumer() -> None:
    import json
    import subprocess

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sampled_order import (
        check_sampled_order,
    )

    selected = os.environ.get("BIJUX_LRA_BOKE_SAMPLED_ORDER_CHECKER")
    if selected is None:
        pytest.skip("Compiled sampled order checker was not selected")
    checker = Path(selected)
    request = {
        "depthA": 1,
        "depthB": 2,
        "ageA": -2,
        "ageB": 3,
        "denominator": 1,
        "relation": 0,
    }
    for altered in ({"relation": 2}, {"depthB": 1}, {"denominator": 0}):
        response = subprocess.run(
            [str(checker)],
            input=json.dumps(request | altered).encode(),
            capture_output=True,
            timeout=15,
            check=False,
        )
        assert (response.returncode, response.stdout) == (1, b"rejected\n")
    root = Path(
        os.environ.get("BIJUX_BOKE_SOURCE_ROOT", Path(__file__).resolve().parents[6])
    )
    result = sample_contributions.read_contributions(
        root,
        sites=("BOKE",),
        include_sampled_age_depth=True,
        sampled_order_checker=checker,
    )
    curve = result["sites"]["BOKE"]["sampled_age_depth"]
    assert curve["exact_adjacent_check"] == "verified"
    assert curve["source_sample_count"] == 52 and curve["adjacent_comparisons"] == 51
    assert curve["inversions"] == [] and curve["equal_age_pairs"] == 0

    for age in (Decimal("-3"), Decimal("-2.1"), Decimal("2")):
        doc = _document()
        sample = doc["rows"][0]["site"]["collectionunit"]["dataset"]["samples"][1]
        sample["ages"][0]["age"] = age
        assert check_sampled_order(doc, sampled_age_depth.summarize(doc), checker)
    for kind in ("depth", "missing_age", "duplicate_age"):
        doc = _document()
        samples = doc["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
        if kind == "depth":
            samples[1]["depth"] = samples[0]["depth"]
        elif kind == "missing_age":
            samples[0]["ages"] = []
        else:
            samples[0]["ages"].append(deepcopy(samples[0]["ages"][0]))
        account = sampled_age_depth.summarize(doc)
        assert not check_sampled_order(doc, account, checker)
        assert account["adjacent_comparisons"] is None
    doc = _document()
    account = sampled_age_depth.summarize(doc)
    account["owners"][0]["point_age_bp"] = "99"
    with pytest.raises(ValueError, match="source or account"):
        check_sampled_order(doc, account, checker)
    doc = _document()
    account = sampled_age_depth.summarize(doc)
    doc["rows"][0]["site"]["collectionunit"]["chronologies"][0]["chronology"][
        "chronologyid"
    ] = 1
    with pytest.raises(ValueError, match="chronology"):
        check_sampled_order(doc, account, checker)


def test_singleton_order_is_vacuous_without_checker() -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sampled_order import (
        check_sampled_order,
    )

    doc = _document()
    samples = doc["rows"][0]["site"]["collectionunit"]["dataset"]["samples"]
    del samples[1:]
    account = sampled_age_depth.summarize(doc)
    assert account["order_status"] == "nondecreasing"
    assert account["adjacent_comparisons"] == 0
    assert not check_sampled_order(doc, account, Path("absent-checker"))


def test_public_reader_labels_singleton_without_checker_execution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    root = Path(__file__).resolve().parents[6]
    original = sample_contributions._pinned_bytes

    def singleton(path: Path, size: int, digest: str) -> bytes:
        raw = original(path, size, digest)
        document = json.loads(raw)
        site = next(
            row["site"]
            for row in document["rows"]
            if row["site"]["dataset"]["datasetid"] == 54001
        )
        samples = site["collectionunit"]["dataset"]["samples"]
        del samples[1:]
        return json.dumps(document).encode()

    monkeypatch.setattr(sample_contributions, "_pinned_bytes", singleton)
    # Isolate the curve's status; the retained contribution summary requires its
    # own complete source roster and is not satisfied by this synthetic slice.
    monkeypatch.setattr(
        sample_contributions, "summarize_contributions", lambda _native: {"samples": []}
    )
    result = sample_contributions.read_contributions(
        root,
        sites=("BOKE",),
        include_sampled_age_depth=True,
        sampled_order_checker=Path("absent-checker"),
    )
    curve = result["sites"]["BOKE"]["sampled_age_depth"]
    assert curve["source_sample_count"] == 1
    assert curve["adjacent_comparisons"] == 0
    assert curve["exact_adjacent_check"] == "vacuous_no_comparisons"


@pytest.mark.parametrize(
    "field", ["site", "outer_dataset", "core", "inner_dataset", "model", "claim"]
)
def test_sampled_curve_refuses_float_identity_alias(field: str) -> None:
    doc = _document()
    site = doc["rows"][0]["site"]
    core = site["collectionunit"]
    target, key = {
        "site": (site, "siteid"),
        "outer_dataset": (site["dataset"], "datasetid"),
        "core": (core, "collectionunitid"),
        "inner_dataset": (core["dataset"], "datasetid"),
        "model": (core["chronologies"][0]["chronology"], "chronologyid"),
        "claim": (core["dataset"]["samples"][0]["ages"][0], "chronologyid"),
    }[field]
    target[key] = float(target[key])
    with pytest.raises(ValueError, match="identity|source site"):
        sampled_age_depth.summarize(doc)


@pytest.mark.parametrize("kind", ["dataset", "model"])
def test_sampled_curve_refuses_duplicate_numeric_alias(kind: str) -> None:
    doc = _document()
    if kind == "dataset":
        duplicate = deepcopy(doc["rows"][0])
        duplicate["site"]["dataset"]["datasetid"] = 54001.0
        doc["rows"].append(duplicate)
    else:
        models = doc["rows"][0]["site"]["collectionunit"]["chronologies"]
        duplicate = deepcopy(models[0])
        duplicate["chronology"]["chronologyid"] = 38422.0
        models.append(duplicate)
    with pytest.raises(ValueError, match="identity"):
        sampled_age_depth.summarize(doc)
