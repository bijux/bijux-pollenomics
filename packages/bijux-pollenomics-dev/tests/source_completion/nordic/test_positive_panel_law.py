"""Exact finite controls for a declared positive-panel sampling law."""

from __future__ import annotations

from collections import Counter
from fractions import Fraction
import gzip
from itertools import product
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.nordic.positive_panel_law import (
    FixedPanelLaw,
    admitted_composition_mean,
    admitted_weights,
    pooled_iid_law,
)
from bijux_pollenomics_dev.source_completion.nordic.positive_panel_source import (
    DIRECT,
    PREPARED,
    SampleScenario,
    assess_pooled_bin,
    assess_samples,
    retained_samples,
)

from ..neotoma.test_nordic_baseline_contributors import pin_request

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())


@pytest.mark.parametrize("effort", range(1, 5))
def test_full_conditional_law_against_exhaustive_sequences(effort: int) -> None:
    """Check all panel count vectors using independent finite sample enumeration."""
    law = FixedPanelLaw((1, 2, 1), effort, "fixed-iid")
    probabilities: Counter[tuple[int, int]] = Counter()
    for sequence in product(range(3), repeat=effort):
        weight = 1
        for symbol in sequence:
            weight *= law.weights[symbol]
        counts = (sequence.count(1), sequence.count(2))
        probabilities[counts] += weight
    denominator = sum(value for key, value in probabilities.items() if sum(key))
    for counts, multiplicity in probabilities.items():
        expected = Fraction(multiplicity, denominator) if sum(counts) else Fraction()
        assert law.conditional_pmf(counts) == expected
    assert sum(law.conditional_pmf(k) for k in probabilities) == 1
    for panel_total in range(1, effort + 1):
        vectors = [k for k in probabilities if sum(k) == panel_total]
        group = sum(probabilities[k] for k in vectors)
        for counts in vectors:
            assert law.within_panel_pmf(counts) == Fraction(
                probabilities[counts], group
            )
    for index, expected in enumerate(law.conditional_composition_mean()):
        value = sum(
            law.conditional_pmf(k) * Fraction(k[index], sum(k))
            for k in probabilities
            if sum(k)
        )
        assert value == expected


def test_mixture_selection_and_equal_mass_controls() -> None:
    a, b = (
        FixedPanelLaw((1, 9, 0), 1, "fixed-iid"),
        FixedPanelLaw((9, 0, 1), 1, "fixed-iid"),
    )
    priors = [Fraction(1, 2), Fraction(1, 2)]
    assert admitted_weights([a, b], priors) == (Fraction(9, 10), Fraction(1, 10))
    assert admitted_composition_mean([a, b], priors) == (
        Fraction(9, 10),
        Fraction(1, 10),
    )
    same_mass = FixedPanelLaw((1, 0, 9), 1, "fixed-iid")
    assert admitted_weights([a, same_mass], priors) == (Fraction(1, 2), Fraction(1, 2))
    same_panel = FixedPanelLaw((9, 1, 0), 1, "fixed-iid")
    assert admitted_composition_mean([a, same_panel], priors) == (
        Fraction(1),
        Fraction(),
    )
    assert admitted_weights(
        [
            FixedPanelLaw((1, 1, 0), 1, "fixed-iid"),
            FixedPanelLaw((1, 1, 0), 2, "fixed-iid"),
        ],
        priors,
    ) == (Fraction(2, 5), Fraction(3, 5))


def test_zero_admission_and_unsupported_stopping() -> None:
    zero, empty = (
        FixedPanelLaw((1, 0, 0), 5, "fixed-iid"),
        FixedPanelLaw((1, 1, 0), 0, "fixed-iid"),
    )
    assert zero.admission == empty.admission == 0
    full = FixedPanelLaw((0, 1, 1), 2, "fixed-iid")
    assert full.admission == 1
    assert full.conditional_pmf((1, 1)) == Fraction(1, 2)
    with pytest.raises(ValueError, match="immutable"):
        FixedPanelLaw([1, 1], 1, "fixed-iid")  # type: ignore[arg-type]
    with pytest.raises(ValueError, match="invalid panel"):
        full.conditional_pmf((True, 1))
    for law in (zero, empty):
        with pytest.raises(ValueError, match="zero probability"):
            law.conditional_pmf((0, 0))
    with pytest.raises(ValueError, match="zero probability"):
        admitted_weights([zero, empty], [Fraction(1, 2), Fraction(1, 2)])
    with pytest.raises(ValueError, match="fixed-effort"):
        FixedPanelLaw((1, 1), 3, "stop-on-positive")
    # Stopping at the first positive grain guarantees admission; fixed effort
    # of one with the same categorical law admits with probability 1/2.
    assert FixedPanelLaw((1, 1), 1, "fixed-iid").admission == Fraction(1, 2)
    # A maximum-two stopping rule cannot produce two positives, while a fixed
    # two-draw law can; equal admission probabilities do not equate the laws.
    assert FixedPanelLaw((1, 1), 2, "fixed-iid").conditional_pmf((2,)) == Fraction(1, 3)
    stopped = [
        tuple(seq[: seq.index(1) + 1]) if 1 in seq else seq
        for seq in product((0, 1), repeat=2)
    ]
    assert all(seq.count(1) < 2 for seq in stopped)


def test_pooled_law_requires_common_probabilities() -> None:
    a, b = (
        FixedPanelLaw((2, 1, 1), 2, "fixed-iid"),
        FixedPanelLaw((4, 2, 2), 3, "fixed-iid"),
    )
    pooled = pooled_iid_law([a, b], independent_across_samples=True)
    assert pooled.effort == 5
    assert 1 - pooled.admission == (1 - a.admission) * (1 - b.admission)
    with pytest.raises(ValueError, match="independence must be explicitly declared"):
        pooled_iid_law([a, b], independent_across_samples=False)
    with pytest.raises(ValueError, match="same full categorical"):
        pooled_iid_law(
            [a, FixedPanelLaw((1, 1, 2), 3, "fixed-iid")],
            independent_across_samples=True,
        )


def test_retained_sample_roster_and_identity_refusal(tmp_path: Path) -> None:
    taxa, roster = retained_samples(ROOT)
    keys = sorted(roster)[:2]
    assert len(taxa) == 16 and len(keys) == 2
    a = FixedPanelLaw((1, 9, *([0] * 15)), 1, "fixed-iid")
    b = FixedPanelLaw((9, 1, *([0] * 15)), 1, "fixed-iid")
    scenarios = tuple(
        SampleScenario(*key, law, Fraction(1, 2))
        for key, law in zip(keys, (a, b), strict=True)
    )
    result = assess_samples(ROOT, scenarios)
    assert [item["admitted_weight"] for item in result["scenarios"]] == ["9/10", "1/10"]
    assert "hypothetical per-sample" in result["selection_scope"]
    assert "pooled site/bin" in result["selection_scope"]
    assert result["individual_observed_counts"] == "not assessed by this account"
    assert result["represented_candidate_sample_count"] == len(roster)
    assert result["modeled_sample_count"] == 2
    with pytest.raises(ValueError, match="duplicate or outside"):
        assess_samples(ROOT, (scenarios[0], scenarios[0]))
    with pytest.raises(ValueError, match="duplicate or outside"):
        assess_samples(
            ROOT, (SampleScenario("DK", "not-a-source-sample", a, Fraction(1)),)
        )
    for relative in (
        DIRECT,
        PREPARED / "input-manifest.json",
        *(PREPARED / f"inputs/metadata-{c}.json.gz" for c in ("DK", "FI", "NO")),
    ):
        destination = tmp_path / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, destination)
    path = tmp_path / PREPARED / "inputs/metadata-DK.json.gz"
    path.write_bytes(path.read_bytes() + b"changed")
    with pytest.raises(ValueError, match="identity differs"):
        retained_samples(tmp_path)


def test_pooled_candidate_has_explicit_membership_premise() -> None:
    """Bind a candidate site/bin while leaving sample-bin membership unproved."""
    metadata = json.loads(
        gzip.decompress((ROOT / PREPARED / "inputs/metadata-DK.json.gz").read_bytes())
    )
    site = metadata["sites"][0]
    sample1, sample2 = site["candidate_sample_ids"][:2]
    common = FixedPanelLaw((1, 1, *([0] * 15)), 2, "fixed-iid")
    laws = ((sample1, common), (sample2, common))
    report = assess_pooled_bin(
        ROOT,
        country="DK",
        site_id=site["site_id"],
        bin_id=site["candidate_bin_ids"][0],
        sample_laws=laws,
        independent_across_samples=True,
    )
    assert report["admission"] == "15/16"
    assert report["total_effort"] == 4
    assert (
        report["sample_bin_membership"]
        == "membership and completeness not verified; supplied by caller"
    )
    with pytest.raises(ValueError, match="unknown retained"):
        assess_pooled_bin(
            ROOT,
            country="DK",
            site_id=site["site_id"],
            bin_id="not-a-bin",
            sample_laws=laws,
            independent_across_samples=True,
        )
    with pytest.raises(ValueError, match="invalid or duplicated"):
        assess_pooled_bin(
            ROOT,
            country="DK",
            site_id=site["site_id"],
            bin_id=site["candidate_bin_ids"][0],
            sample_laws=((sample1, common), (sample1, common)),
            independent_across_samples=True,
        )
    with pytest.raises(ValueError, match="same full categorical"):
        assess_pooled_bin(
            ROOT,
            country="DK",
            site_id=site["site_id"],
            bin_id=site["candidate_bin_ids"][0],
            independent_across_samples=True,
            sample_laws=(
                (sample1, common),
                (sample2, FixedPanelLaw((1, 0, 1, *([0] * 14)), 2, "fixed-iid")),
            ),
        )


def test_real_direct_scorer_selects_pooled_bins_not_individual_samples(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A zero-panel sample remains in a positive pooled source bin."""
    from bijux_pollenomics_dev.source_completion import nordic_direct_pollen as direct

    monkeypatch.setattr(direct, "COUNTRIES", ("DK",))
    monkeypatch.setattr(direct, "_prepared_relational_file_pins", lambda *args: {})
    samples = [
        {"sample_id": sample, "site_id": "site"}
        for sample in ("outside-only", "panel-positive")
    ]
    ages = [
        {
            "subject_type": "sample",
            "subject_id": sample["sample_id"],
            "comparability_status": "comparable",
            "chronology_claim_id": sample["sample_id"],
            "source_age_value": 0,
        }
        for sample in samples
    ]
    observations = [
        {
            "sample_id": sample,
            "source_element": "pollen",
            "source_element_type": "pollen",
            "source_unit": "NISP",
            "unit_family": "count",
            "detection_status": "reported_value",
            "source_value": 1,
            "source_reported_name": label,
        }
        for sample, label in (
            ("outside-only", "outside the panel"),
            ("panel-positive", direct.TAXA[0]),
        )
    ]
    rows: dict[str, list[dict[str, Any]]] = {
        "samples.json": samples,
        "ages.json": ages,
        "observations.json": observations,
    }
    surfaces = {
        name: {
            "parts": [{"path": filename, "sha256": "fixture"}],
            "row_count": len(rows[filename]),
        }
        for name, filename in (
            ("samples", "samples.json"),
            ("age_claims", "ages.json"),
            ("observations", "observations.json"),
        )
    }
    monkeypatch.setattr(
        direct,
        "_read_source_bytes",
        lambda *args: json.dumps({"surfaces": surfaces}).encode(),
    )
    monkeypatch.setattr(direct, "_read_rows", lambda path, **kwargs: rows[path.name])
    monkeypatch.setattr(direct, "require_neotoma_point_age", lambda *args, **kwargs: 0)
    source_metadata = {
        "sites": [{"candidate_sample_ids": ["outside-only", "panel-positive"]}],
        "selected_age_claim_ids": {
            "outside-only": "outside-only",
            "panel-positive": "panel-positive",
        },
    }
    # The actual aggregator runs with synthetic rows; file custody and age conversion are stubbed.
    aggregate = direct._nordic_target_outcomes
    result = aggregate(tmp_path, "DK", source_metadata)
    outcomes = result["sites"]
    assert outcomes["site:0"]["closed_nisp"] == 1
    assert set(outcomes["site:0"]["sample_ids"]) == {"outside-only", "panel-positive"}
    monkeypatch.setattr(
        direct, "_nordic_target_outcomes", lambda *args, **kwargs: result
    )
    monkeypatch.setattr(direct, "_csv_write", lambda *args: None)
    captured: dict[str, Any] = {}

    def capture(*args: Any, **kwargs: Any) -> None:
        captured["scores"] = args[5]
        captured["coverage"] = args[3]

    monkeypatch.setattr(direct, "_publish_results", capture)
    workdir = tmp_path / "work"
    (workdir / "inputs").mkdir(parents=True)
    metadata = {
        "DK": {
            "country": "DK",
            "sites": [
                {
                    "site_id": "site",
                    "site_name": "example",
                    "group_id": "target",
                    "coordinate": {"latitude": 55.0, "longitude": 10.0},
                    "candidate_bin_ids": ["0"],
                    "candidate_sample_ids": ["outside-only", "panel-positive"],
                    "dataset_details": {},
                }
            ],
        }
    }
    (workdir / "target-metadata.json").write_text(json.dumps(metadata))
    (workdir / "inputs/metadata-DK.json").write_text(json.dumps(metadata["DK"]))
    training = {
        donor: {
            "country": "SE",
            "group_id": donor,
            "site_id": f"site:{donor}",
            "site_name": donor,
            "record_id": f"record:{donor}",
            "dataset_id": f"dataset:{donor}",
            "dataset_name": donor,
            "source_dois": [],
            "contributors": [],
            "sample_count": 1,
            "coordinate": {"latitude": latitude, "longitude": 10.0},
            "bins": {
                "0": {
                    "closed_nisp": 1,
                    "counts": {
                        name: int(name == direct.TAXA[0]) for name in direct.TAXA
                    },
                },
            },
        }
        for donor, latitude in (("donor-a", 56.0), ("donor-b", 57.0))
    }
    (workdir / "inputs/training-DK.json").write_text(json.dumps(training))
    pin_request(workdir)
    direct.predict_country(workdir, "DK")
    direct.score(tmp_path, workdir, tmp_path / "published")
    assert captured["scores"][0]["target_sample_count"] == 2
    assert captured["coverage"][0]["positive_closed_taxon_bins"] == 1
    observations[1]["source_reported_name"] = "another outside taxon"
    result["sites"] = aggregate(tmp_path, "DK", source_metadata)["sites"]
    assert result["sites"]["site:0"]["closed_nisp"] == 0
    with pytest.raises(ValueError, match="no country-held-out targets"):
        direct.score(tmp_path, workdir, tmp_path / "published")


def test_on_demand_account_requires_explicit_sampling(tmp_path: Path) -> None:
    """Exercise the source-bound CLI and refuse an unstated draw law."""
    import subprocess
    import sys

    _, roster = retained_samples(ROOT)
    country, sample_id = next(iter(roster))
    scenario = {
        "country": country,
        "sample_id": sample_id,
        "effort": 2,
        "weights": [1, 1, *([0] * 15)],
        "prior": "1",
    }
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps({"sampling": "fixed-iid", "scenarios": [scenario]}))
    command = [
        sys.executable,
        "-m",
        "bijux_pollenomics_dev.source_completion.nordic.positive_panel_source",
        "--repository",
        str(ROOT),
        "--scenarios",
        str(path),
    ]
    result = subprocess.run(
        command, cwd=ROOT, text=True, capture_output=True, check=True
    )
    assert json.loads(result.stdout)["scenarios"][0]["admission"] == "3/4"
    path.write_text(json.dumps({"scenarios": [scenario]}))
    refused = subprocess.run(
        command, cwd=ROOT, text=True, capture_output=True, check=False
    )
    assert refused.returncode != 0 and refused.stdout == ""
