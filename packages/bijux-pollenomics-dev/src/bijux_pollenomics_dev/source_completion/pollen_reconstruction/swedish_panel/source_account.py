"""Source-bound common-panel account over a retained Swedish input snapshot."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.analysis.lra_validation.spatial import SiteCoordinate
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km
from bijux_pollenomics.core.filesystem import read_regular_file

from .sensitivity import maximal_retention_reversals, score_panel

SOURCE_SHA256 = {
    "config.json": "9e330aec087180acb11638f544e773f53b6ffc1444da4e4d9840e53ad1849fd0",
    "prepared/dataset-19913.json": "fad881f64fae9fcf632854068274375f4f842398cfe2255ba71b68e9a6335d79",
    "prepared/dataset-53995.json": "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
    "prepared/dataset-54001.json": "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
}


@dataclass(frozen=True)
class RetainedPanel:
    """Owned, ordered represented input snapshot and fixed nearest-donor roster."""

    ids: tuple[str, ...]
    taxa: tuple[str, ...]
    bins: tuple[str, ...]
    counts: tuple[tuple[tuple[int, ...], ...], ...]
    nearest: tuple[int, ...]
    site_ids: tuple[str, ...]


def load_retained(
    source: Path, *, native_profiles: dict[str, dict[str, Any]] | None = None
) -> RetainedPanel:
    """Capture the prepared peers and reconcile them with supplied native profiles."""
    snapshots = {
        name: read_regular_file(source / name, max_bytes=2_000_000)
        for name in SOURCE_SHA256
    }
    if any(
        hashlib.sha256(snapshots[name]).hexdigest() != digest
        for name, digest in SOURCE_SHA256.items()
    ):
        raise ValueError("retained Swedish input identity differs")
    design = json.loads(snapshots["config.json"])
    ids = sorted(design["sites"])
    axes = design["closed_taxa"]
    bins = [str(value) for value in design["common_age_bin_ids"]]
    if len(ids) != 3 or len(axes) != len(set(axes)) or len(bins) != len(set(bins)):
        raise ValueError("retained panel design is ambiguous")
    if native_profiles is not None and set(native_profiles) != set(ids):
        raise ValueError(
            "native Swedish prepared roster differs from the retained design"
        )
    counts = []
    coordinates = []
    for site in ids:
        profile = json.loads(snapshots[f"prepared/dataset-{site}.json"])
        if native_profiles is not None and profile != native_profiles[site]:
            raise ValueError("retained Swedish profile differs from native preparation")
        declared = design["sites"][site]
        if profile["dataset_id"] != site or any(
            profile[field] != declared[field]
            for field in ("site_id", "record_id", "group_id", "latitude", "longitude")
        ):
            raise ValueError("retained site identity differs from design")
        coordinates.append(SiteCoordinate(declared["latitude"], declared["longitude"]))
        rows = []
        for bin_id in bins:
            row = profile["bins"][bin_id]["counts"]
            if set(row) != set(axes):
                raise ValueError("retained taxon axis differs")
            rows.append([row[taxon] for taxon in axes])
        counts.append(rows)
    if len({design["sites"][site]["group_id"] for site in ids}) != 3:
        raise ValueError("retained site groups are not unique")
    nearest = []
    for target in range(3):
        distances = sorted(
            (distance_km(coordinates[target], coordinates[donor]), donor)
            for donor in range(3)
            if donor != target
        )
        if distances[0][0] == distances[1][0]:
            raise ValueError("nearest donor is not unique")
        nearest.append(distances[0][1])
    return RetainedPanel(
        ids=tuple(ids),
        taxa=tuple(axes),
        bins=tuple(bins),
        counts=tuple(tuple(tuple(row) for row in site) for site in counts),
        nearest=tuple(nearest),
        site_ids=tuple(design["sites"][site]["site_id"] for site in ids),
    )


def named_panels(axes: tuple[str, ...]) -> dict[str, tuple[int, ...]]:
    """Select the full roster and the two declared single-taxon deletions."""
    panels = {"full": tuple(range(len(axes)))}
    for name in ("Quercus", "Betula"):
        if name not in axes:
            raise ValueError("named deletion taxon is absent")
        panels[f"without_{name}"] = tuple(
            i for i, axis in enumerate(axes) if axis != name
        )
    return panels


def describe_panels(inputs: RetainedPanel) -> dict[str, Any]:
    """Report exact selected and full counts for every scored target and bin."""
    ids, axes, bins, counts, nearest = (
        inputs.ids,
        inputs.taxa,
        inputs.bins,
        inputs.counts,
        inputs.nearest,
    )
    site_ids = dict(zip(ids, inputs.site_ids, strict=True))
    results: dict[str, Any] = {}
    for name, panel in named_panels(axes).items():
        score = score_panel(counts, nearest, panel)
        results[name] = {
            "taxa": [axes[i] for i in panel],
            "nearest_mae": str(score.nearest),
            "training_mean_mae": str(score.training_mean),
            "retained": [
                {
                    "dataset_id": site,
                    "site_id": site_ids[site],
                    "bin_id": int(bin_id),
                    "selected_count": score.retained[s][b],
                    "full_count": sum(counts[s][b]),
                    "fraction": str(score.retained_fraction[s][b]),
                }
                for s, site in enumerate(ids)
                for b, bin_id in enumerate(bins)
            ],
        }
    return results


def assess_retained(source: Path) -> dict[str, Any]:
    """Return a fresh, conditional account of the retained prepared peers."""
    inputs = load_retained(source)
    maximum, winners = maximal_retention_reversals(inputs.counts, inputs.nearest)
    return {
        "schema_version": "swedish-common-panel-account.v1",
        "input_sha256": SOURCE_SHA256.copy(),
        "scope": "represented retained counts and named site/bin donors; not source authentication",
        "nearest_donors": {
            site: inputs.ids[inputs.nearest[s]] for s, site in enumerate(inputs.ids)
        },
        "panels": describe_panels(inputs),
        "maximum_retained_grains": maximum,
        "maximal_reversal_panels": [
            [inputs.taxa[i] for i in panel] for panel in winners
        ],
    }
