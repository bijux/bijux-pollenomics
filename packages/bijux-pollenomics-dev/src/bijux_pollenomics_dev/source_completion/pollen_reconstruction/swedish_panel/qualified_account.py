"""Reconcile the original three Swedish source owners before panel sensitivity."""

from __future__ import annotations

import csv
from hashlib import sha256
from math import isclose
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra_validation.metrics import (
    hellinger_distance,
    score_pollen,
)
from bijux_pollenomics.core.filesystem import read_regular_file

from ...swedish_direct_pollen import _NativePreparation, _prepare_profiles
from ..swedish_frozen_evaluation.sources import RAW_ROOT, AuthorityInputs, read_study
from .count_transfer import hellinger_means
from .sensitivity import certify_retention, score_without_reclosure
from .source_account import (
    SOURCE_SHA256,
    RetainedPanel,
    describe_panels,
    load_retained,
    named_panels,
)

_ARCHIVE = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
_SCORE_SHA256 = "3ac45ac3f764ce3784b0d6afb36fe5217d56d8670cbab19a3bb9e6df8ada439b"
_METHODS = ("nearest_site", "training_mean")
SCHEMA = "swedish-native-common-panel-sensitivity.v1"


def _verify_baseline(
    source: Path, panel: RetainedPanel, native: _NativePreparation
) -> int:
    raw = read_regular_file(source / "scores.csv", max_bytes=2_000_000)
    if sha256(raw).hexdigest() != _SCORE_SHA256:
        raise ValueError(
            "Retained Swedish baseline scores differ from their source pin"
        )
    scored: dict[tuple[str, str, str], dict[str, str]] = {}
    for captured in csv.DictReader(raw.decode().splitlines()):
        method = captured["candidate_id"]
        if method not in _METHODS:
            continue
        key = (captured["target_dataset_id"], captured["bin_id"], method)
        if key in scored:
            raise ValueError("Duplicate retained Swedish baseline score")
        scored[key] = captured
    for b, bin_id in enumerate(panel.bins):
        profiles = [
            dict(zip(panel.taxa, counts[b], strict=True)) for counts in panel.counts
        ]
        compositions = [
            {taxon: count / sum(profile.values()) for taxon, count in profile.items()}
            for profile in profiles
        ]
        for t, target in enumerate(panel.ids):
            donors = [i for i in range(len(panel.ids)) if i != t]
            predicted_mean = {
                taxon: sum(compositions[d][taxon] for d in donors) / 2
                for taxon in panel.taxa
            }
            predictions = (compositions[panel.nearest[t]], predicted_mean)
            expected = native.profiles[target]["bins"][bin_id]
            for method, prediction in zip(_METHODS, predictions, strict=True):
                row = scored.pop((target, bin_id, method), None)
                mae = score_pollen(prediction, profiles[t]).mae_fraction
                h = hellinger_distance(prediction, compositions[t])
                if (
                    row is None
                    or row["target_site_id"] != panel.site_ids[t]
                    or row["status"] != "scored"
                    or row["training_dataset_ids"].split(";")
                    != [panel.ids[d] for d in donors]
                    or int(row["target_sample_count"]) != expected["sample_count"]
                    or int(row["target_closed_nisp_count"])
                    != expected["closed_nisp_count"]
                    or int(row["target_all_nisp_count"]) != expected["all_nisp_count"]
                    or mae is None
                    or not isclose(
                        float(row["mae_fraction"]), mae, abs_tol=1e-14, rel_tol=0
                    )
                    or not isclose(
                        float(row["hellinger_distance"]), h, abs_tol=1e-14, rel_tol=0
                    )
                ):
                    raise ValueError(
                        "Retained Swedish baseline differs on a native held-out bin"
                    )
    if scored:
        raise ValueError(
            "Retained Swedish baseline contains an unknown evaluation identity"
        )
    return len(panel.ids) * len(panel.bins) * len(_METHODS)


def evaluate(repository: Path, authority: AuthorityInputs) -> dict[str, Any]:
    """Validate the native study and derive private exact count-panel evidence."""
    study = read_study(repository, authority, original_roster=True)
    native = _prepare_profiles(repository / RAW_ROOT, study.config)
    if native.source_hashes != study.authority["raw_source_sha256"]:
        raise ValueError(
            "Swedish panel counts differ from their approved source edition"
        )
    source = repository / _ARCHIVE
    panel = load_retained(source, native_profiles=native.profiles)
    if native.taxa != panel.taxa or native.common_bins != set(panel.bins):
        raise ValueError(
            "Swedish panel taxa or common age bins differ from the native design"
        )
    checked_baselines = _verify_baseline(source, panel, native)
    comparisons = describe_panels(panel)
    panels = named_panels(panel.taxa)
    for label, indices in panels.items():
        projected = tuple(
            tuple(tuple(row[i] for i in indices) for row in site)
            for site in panel.counts
        )
        diagnostics = hellinger_means(
            projected, panel.nearest, tuple(panel.taxa[i] for i in indices)
        )
        comparisons[label]["hellinger_binary64"] = dict(
            zip(_METHODS, diagnostics, strict=True)
        )
    masked = score_without_reclosure(
        panel.counts, panel.nearest, panels["without_Quercus"]
    )
    proof = certify_retention(panel.counts, panel.nearest)
    source_census = {dataset: native.sample_roster[dataset] for dataset in panel.ids}
    return {
        "schema_version": SCHEMA,
        "source_use": study.authority,
        "retained_preparation_sha256": SOURCE_SHA256.copy(),
        "retained_baseline_sha256": _SCORE_SHA256,
        "verified_baseline_rows": checked_baselines,
        "taxa": panel.taxa,
        "dataset_owner_sites": dict(zip(panel.ids, panel.site_ids, strict=True)),
        "source_sample_roster": source_census,
        "common_bin_ids": tuple(map(int, panel.bins)),
        "nearest_donors": {
            site: panel.ids[panel.nearest[i]] for i, site in enumerate(panel.ids)
        },
        "panels": comparisons,
        "quercus_loss_masked_without_reclosure": dict(
            zip(_METHODS, map(str, masked), strict=True)
        ),
        "retention_certificate": {
            "mask_axis": "bit i denotes retained taxa[i]; the empty mask is excluded",
            "nonempty_panels": (1 << len(panel.taxa)) - 1,
            "undefined_masks": proof.undefined_masks,
            "frontier_columns": ("panel_mask", "retained_grains", "lower_exact_mae"),
            "frontier": proof.frontier,
            "maximum_retained_grains": proof.maximum_retained,
            "winning_panels": [
                [panel.taxa[i] for i in winner] for winner in proof.winners
            ],
        },
        "scope": {
            "source_ages": "Declared native calibrated BP point ages in half-open 500-year bins; raw age bounds are absent.",
            "missing_counts": "Absent literal rows are represented as zeros only under the frozen study convention.",
            "estimand": "Reclose each target and donor separately over the same panel; equal site, bin and taxon MAE.",
            "uncertainty": "An exact rational MAE certificate on exposed development counts. Hellinger is a binary64 diagnostic.",
            "exclusions": "No ecological absence, original terrestrial sum, independent vegetation accuracy, or panel-frequency probability.",
        },
    }
