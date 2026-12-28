"""Exact panel reclosure for synthetic and retained Swedish inputs."""

from __future__ import annotations

from collections import Counter
import csv
from fractions import Fraction
import hashlib
from itertools import combinations, product
import json
import os
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra_validation.metrics import hellinger_distance
from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation.sources import (
    AuthorityInputs,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.delivery import (
    publish,
    verify,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.sensitivity import (
    ZeroDenominator,
    maximal_retention_reversals,
    score_panel,
    score_without_reclosure,
)
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.source_account import (
    SOURCE_SHA256,
    assess_retained,
    load_retained,
)

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "configs").is_dir())
REPORT = ROOT / "docs/report/pollen-reconstruction/swedish-direct-pollen"
PINS = {
    **SOURCE_SHA256,
    "scores.csv": "3ac45ac3f764ce3784b0d6afb36fe5217d56d8670cbab19a3bb9e6df8ada439b",
}


def test_retained_common_panel_exact_search() -> None:
    """Bind represented profiles and reproduce the existing full-panel scores."""
    snapshots = {name: (REPORT / name).read_bytes() for name in PINS}
    for name, value in snapshots.items():
        assert hashlib.sha256(value).hexdigest() == PINS[name]
    config = json.loads(snapshots["config.json"])
    ids = sorted(config["sites"])
    axes = config["closed_taxa"]
    bins = [str(value) for value in config["common_age_bin_ids"]]
    profiles = [json.loads(snapshots[f"prepared/dataset-{site}.json"]) for site in ids]
    counts = []
    coordinates = []
    for site, profile in zip(ids, profiles, strict=True):
        spec = config["sites"][site]
        for field in ("site_id", "record_id", "group_id", "latitude", "longitude"):
            assert profile[field] == spec[field]
        assert profile["dataset_id"] == site
        coordinates.append(SiteCoordinate(spec["latitude"], spec["longitude"]))
        rows = []
        for bin_id in bins:
            row = profile["bins"][bin_id]["counts"]
            assert set(row) == set(axes)
            rows.append([row[taxon] for taxon in axes])
        counts.append(rows)
    nearest = []
    for target in range(3):
        distances = sorted(
            (distance_km(coordinates[target], coordinates[d]), d)
            for d in range(3)
            if d != target
        )
        assert distances[0][0] < distances[1][0]
        nearest.append(distances[0][1])
    full = score_panel(counts, nearest, list(range(len(axes))))
    score_rows = list(csv.DictReader(snapshots["scores.csv"].decode().splitlines()))
    for method, result in (
        ("nearest_site", full.nearest),
        ("training_mean", full.training_mean),
    ):
        method_rows = [row for row in score_rows if row["candidate_id"] == method]
        assert len(method_rows) == len(ids) * len(bins)
        assert float(result) == pytest.approx(
            sum(float(row["mae_fraction"]) for row in method_rows) / len(method_rows),
            abs=1e-14,
            rel=0,
        )
    # Every scored target/bin agrees, not only the aggregated means.
    for bin_index, bin_id in enumerate(bins):
        for target in range(3):
            # A one-bin three-site score is still a macro; compare individual
            # target losses directly from the exact reclosed representations.
            actual = [counts[s][bin_index] for s in range(3)]
            denominators = [sum(row) for row in actual]
            for method in ("nearest_site", "training_mean"):
                donors = [s for s in range(3) if s != target]
                prediction = {
                    name: (
                        actual[nearest[target]][i] / denominators[nearest[target]]
                        if method == "nearest_site"
                        else sum(actual[d][i] / denominators[d] for d in donors) / 2
                    )
                    for i, name in enumerate(axes)
                }
                observed = {
                    name: actual[target][i] / denominators[target]
                    for i, name in enumerate(axes)
                }
                matching = [
                    row
                    for row in score_rows
                    if row["candidate_id"] == method
                    and row["target_dataset_id"] == ids[target]
                    and row["bin_id"] == bin_id
                ]
                assert len(matching) == 1
                mae = sum(
                    abs(prediction[name] - observed[name]) for name in axes
                ) / len(axes)
                assert mae == pytest.approx(
                    float(matching[0]["mae_fraction"]), abs=1e-14, rel=0
                )
                assert hellinger_distance(prediction, observed) == pytest.approx(
                    float(matching[0]["hellinger_distance"]), abs=1e-14, rel=0
                )
    # Both declared single-taxon deletion controls keep common denominators.
    for removed in ("Quercus", "Betula"):
        selected = [i for i, name in enumerate(axes) if name != removed]
        panel_score = score_panel(counts, nearest, selected)
        for s, site in enumerate(panel_score.retained):
            for b, total in enumerate(site):
                assert 0 < total <= sum(counts[s][b])
                assert panel_score.retained_fraction[s][b] == Fraction(
                    total, sum(counts[s][b])
                )
        assert panel_score.nearest > panel_score.training_mean
    selected = [i for i, name in enumerate(axes) if name != "Quercus"]
    assert score_panel(counts, nearest, selected) == score_panel(
        counts, nearest, selected[::-1]
    )
    # Hellinger is evaluated separately on the same reclosed Quercus panel.
    hellinger = {"nearest": 0.0, "training_mean": 0.0}
    for target in range(3):
        donors = [site for site in range(3) if site != target]
        for b in range(len(bins)):
            denominators = [
                sum(counts[site][b][i] for i in selected) for site in range(3)
            ]
            observed = {
                axes[i]: counts[target][b][i] / denominators[target] for i in selected
            }
            near = {
                axes[i]: counts[nearest[target]][b][i] / denominators[nearest[target]]
                for i in selected
            }
            mean = {
                axes[i]: sum(counts[d][b][i] / denominators[d] for d in donors) / 2
                for i in selected
            }
            hellinger["nearest"] += hellinger_distance(near, observed)
            hellinger["training_mean"] += hellinger_distance(mean, observed)
    assert hellinger["nearest"] < hellinger["training_mean"]
    account = assess_retained(REPORT)
    assert account["input_sha256"] == SOURCE_SHA256
    assert account["nearest_donors"] == {
        site: ids[nearest[s]] for s, site in enumerate(ids)
    }
    assert account["maximal_reversal_panels"] == [
        [name for name in axes if name != "Quercus"]
    ]
    for name, panel in (
        ("full", list(range(len(axes)))),
        ("without_Quercus", [i for i, axis in enumerate(axes) if axis != "Quercus"]),
        ("without_Betula", [i for i, axis in enumerate(axes) if axis != "Betula"]),
    ):
        expected = score_panel(counts, nearest, panel)
        represented = account["panels"][name]
        assert represented["nearest_mae"] == str(expected.nearest)
        assert represented["training_mean_mae"] == str(expected.training_mean)
        assert len(represented["retained"]) == len(ids) * len(bins)
        for s, site in enumerate(ids):
            for b, bin_id in enumerate(bins):
                row = represented["retained"][s * len(bins) + b]
                assert row["dataset_id"] == site
                assert row["site_id"] == config["sites"][site]["site_id"]
                assert row["bin_id"] == int(bin_id)
                assert row["selected_count"] == expected.retained[s][b]
                assert row["full_count"] == sum(counts[s][b])
                assert row["fraction"] == str(expected.retained_fraction[s][b])
    assert account["maximum_retained_grains"] == sum(
        sum(site) for site in score_panel(counts, nearest, selected).retained
    )


def test_changed_source_bytes_are_refused(tmp_path: Path) -> None:
    """A self-consistent alternative source is not the pinned source account."""
    for name in SOURCE_SHA256:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPORT / name).read_bytes())
    target = tmp_path / "prepared/dataset-19913.json"
    target.write_bytes(target.read_bytes() + b" ")
    with pytest.raises(ValueError, match="input identity"):
        assess_retained(tmp_path)


def test_small_exhaustive_search_and_invalid_panels() -> None:
    """Check the retention proof against independent subset enumeration."""
    counts = [[[1, 1, 1]], [[1, 1, 2]], [[1, 2, 3]]]
    nearest = [1, 2, 1]
    reversals = []
    for size in range(1, 4):
        for panel in combinations(range(3), size):
            result = score_panel(counts, nearest, panel)
            if result.nearest > result.training_mean:
                reversals.append((sum(sum(site) for site in result.retained), panel))
    if reversals:
        best = max(retained for retained, _ in reversals)
        assert maximal_retention_reversals(counts, nearest) == (
            best,
            tuple(panel for retained, panel in reversals if retained == best),
        )
    else:
        with pytest.raises(ValueError, match="no strict reversal"):
            maximal_retention_reversals(counts, nearest)
    with pytest.raises(ValueError, match="indices"):
        score_panel(counts, nearest, [0, 0])
    with pytest.raises(ValueError, match="donor"):
        score_panel(counts, [0, 2, 1], [0])
    with pytest.raises(ZeroDenominator):
        score_panel([[[1, 0]], [[0, 1]], [[1, 1]]], nearest, [0])
    assert (
        score_panel(counts, nearest, [0]).nearest
        == score_panel(counts, nearest, [0]).training_mean
    )


def test_reversal_requires_strict_full_panel_advantage() -> None:
    """A losing or tied baseline is not already a reversal."""
    nearest = [1, 2, 1]
    tied = [[[1, 1]], [[1, 1]], [[1, 1]]]
    with pytest.raises(ValueError, match="strict nearest-site advantage"):
        maximal_retention_reversals(tied, nearest)
    losing = [[[8, 1, 1]], [[1, 7, 2]], [[2, 1, 7]]]
    assert (
        score_panel(losing, nearest, [0, 1, 2]).nearest
        >= score_panel(losing, nearest, [0, 1, 2]).training_mean
    )
    with pytest.raises(ValueError, match="strict nearest-site advantage"):
        maximal_retention_reversals(losing, nearest)


def test_dropping_loss_without_reclosure_changes_the_comparison() -> None:
    """Dropping a coordinate from a closed loss is a different estimand."""
    counts = [[[9, 1, 0]], [[1, 1, 8]], [[2, 7, 1]]]
    nearest = [1, 2, 1]
    panel = [0, 1]
    actual = score_panel(counts, nearest, panel)
    naive = Fraction()
    for target in range(3):
        donor = nearest[target]
        for i in panel:
            naive += abs(
                Fraction(counts[target][0][i], sum(counts[target][0]))
                - Fraction(counts[donor][0][i], sum(counts[donor][0]))
            )
    assert actual.nearest != naive / (3 * len(panel))


def test_equal_retention_winners_and_higher_retention_zero_panel() -> None:
    """Do not stop at the first winner or treat refused panels as reversals."""
    counts = [[[0, 0, 1, 0]], [[2, 3, 0, 0]], [[3, 3, 2, 0]]]
    nearest = [1, 2, 1]
    best, winners = maximal_retention_reversals(counts, nearest)
    assert set(winners) == {(1, 2), (1, 2, 3)}
    assert all(
        sum(sum(site) for site in score_panel(counts, nearest, p).retained) == best
        for p in winners
    )
    zero_panel = (0, 1)
    assert (
        sum(sum(row[i] for i in zero_panel) for site in counts for row in site) > best
    )
    with pytest.raises(ZeroDenominator):
        score_panel(counts, nearest, zero_panel)


def test_exact_losses_match_direct_fraction_calculation() -> None:
    """The integer common-denominator calculation preserves direct ratio losses."""
    panel = load_retained(REPORT)
    included = tuple(i for i, name in enumerate(panel.taxa) if name != "Quercus")
    losses = [Fraction(), Fraction()]
    for target, b, taxon in product(range(3), range(len(panel.bins)), included):
        profiles = [site[b] for site in panel.counts]
        values = [
            Fraction(row[taxon], sum(row[i] for i in included)) for row in profiles
        ]
        obs = values[target]
        losses[0] += abs(obs - values[panel.nearest[target]])
        donor_a, donor_b = (values[d] for d in range(3) if d != target)
        losses[1] += abs(obs - (donor_a + donor_b) / 2)
    scale = 3 * len(panel.bins) * len(included)
    actual = score_panel(panel.counts, panel.nearest, included)
    assert [actual.nearest, actual.training_mean] == [loss / scale for loss in losses]
    assert actual.nearest > actual.training_mean
    masked_near, masked_mean = score_without_reclosure(
        panel.counts, panel.nearest, included
    )
    assert masked_near < masked_mean


def test_native_profile_check_refuses_equal_total_cell_substitution() -> None:
    """Keeping totals cannot conceal a mismatched prepared taxon cell."""
    panel = load_retained(REPORT)
    profiles = {
        dataset: json.loads((REPORT / f"prepared/dataset-{dataset}.json").read_bytes())
        for dataset in panel.ids
    }
    assert load_retained(REPORT, native_profiles=profiles) == panel
    row = profiles[panel.ids[0]]["bins"][panel.bins[0]]["counts"]
    row["Betula"] -= 1
    row["Quercus"] += 1
    with pytest.raises(ValueError, match="profile differs from native preparation"):
        load_retained(REPORT, native_profiles=profiles)


def test_private_publication_replays_native_census_and_rejects_resealed_result(
    tmp_path: Path,
) -> None:
    """The guarded reader rejects changed rankings even with coherent checksums."""
    keys = ("POLICY", "CAPTURE", "RESPONSES", "DOI_RECORDS")
    evidence = [os.environ.get(f"SWEDISH_PANEL_{key}") for key in keys]
    if any(value is None for value in evidence):
        pytest.skip("retained private Swedish source authority was not supplied")
    policy, capture, responses, doi = (Path(str(value)) for value in evidence)
    authority = AuthorityInputs(policy, capture, responses, doi)
    output = tmp_path / "native-evidence"
    changed_policy = tmp_path / "unqualified-policy.html"
    changed_policy.write_bytes(policy.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="score authority differs"):
        publish(ROOT, AuthorityInputs(changed_policy, capture, responses, doi), output)
    assert not output.exists()
    issued = publish(ROOT, authority, output)
    result = verify(ROOT, authority, output, issued)
    assert result["verified_baseline_rows"] == 78
    roster = result["source_sample_roster"]
    assert {name: sum(map(len, bins.values())) for name, bins in roster.items()} == {
        "19913": 107,
        "53995": 69,
        "54001": 52,
    }
    assert set(result["source_use"]["datasets"]) == set(roster)
    proof = result["retention_certificate"]
    assert proof["nonempty_panels"] == 65_535
    assert len(proof["undefined_masks"]) == 1_351
    assert proof["maximum_retained_grains"] == 75_734
    assert Counter(row[2] for row in proof["frontier"]) == {
        "nearest_site": 8_129,
        "training_mean": 1,
    }
    assert set(result["taxa"]) - set(proof["winning_panels"][0]) == {"Quercus"}
    assert all(len(row["retained"]) == 39 for row in result["panels"].values())
    hellinger = result["panels"]["without_Quercus"]["hellinger_binary64"]
    assert hellinger["nearest_site"] < hellinger["training_mean"]
    report = output / "sensitivity.json"
    manifest = output / "manifest.json"
    with pytest.raises(ValueError, match="trusted digest"):
        verify(ROOT, authority, output, "0" * 64)
    proof["maximum_retained_grains"] += 1
    report.write_text(json.dumps(result))
    resealed = json.loads(manifest.read_bytes())
    resealed["members"][report.name] = hashlib.sha256(report.read_bytes()).hexdigest()
    manifest.write_text(json.dumps(resealed))
    with pytest.raises(ValueError, match="exact native replay"):
        verify(
            ROOT, authority, output, hashlib.sha256(manifest.read_bytes()).hexdigest()
        )
