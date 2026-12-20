"""Bind conditional sample-law scenarios to the retained Nordic owner roster."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
import gzip
import hashlib
import json
from pathlib import Path
from typing import Any

from .positive_panel_law import (
    FixedPanelLaw,
    admitted_composition_mean,
    admitted_weights,
    pooled_iid_law,
)

DIRECT = Path("docs/report/regions/nordic/direct-pollen/manifest.json")
PREPARED = Path("docs/report/regions/nordic/author-target-pollen")
PREPARED_SHA256 = "86645e8d2f29f60c6c206cb9b594030e7ec01d6b568009eb1e6dec3fc3481500"
COUNTRIES = ("DK", "FI", "NO")


@dataclass(frozen=True)
class SampleScenario:
    """One represented source sample and a caller-declared hypothetical law."""

    country: str
    sample_id: str
    law: FixedPanelLaw
    prior: Fraction


def _json_object(raw: bytes) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate source identity field")
            result[key] = value
        return result

    value = json.loads(raw, object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("source object required")
    return value


def _snapshot(path: Path, expected: str) -> bytes:
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("retained source identity differs")
    return raw


def _retained_roster(
    repository: Path,
) -> tuple[
    tuple[str, ...], dict[tuple[str, str], str], dict[tuple[str, str], tuple[str, ...]]
]:
    """Read pinned metadata and return the represented taxon and sample roster.

    This is byte identity and represented ownership, not proof of physical
    specimen identity, source truth or observed individual sample counts.
    """
    prepared = _json_object(
        _snapshot(repository / PREPARED / "input-manifest.json", PREPARED_SHA256)
    )
    if prepared["schema_version"] != "nordic-author-target-pollen-inputs.v1":
        raise ValueError("unexpected source profile")
    direct = _json_object(
        _snapshot(repository / DIRECT, prepared["direct_manifest_sha256"])
    )
    if direct["schema_version"] != "nordic-direct-pollen-results.v1":
        raise ValueError("unexpected direct pollen profile")
    taxa = tuple(direct["input_identity"]["taxon_axis"])
    if (
        len(taxa) != 16
        or len(set(taxa)) != 16
        or any(type(t) is not str or not t for t in taxa)
    ):
        raise ValueError("unexpected source taxon axis")
    samples: dict[tuple[str, str], str] = {}
    site_bins: dict[tuple[str, str], tuple[str, ...]] = {}
    all_ids: set[str] = set()
    for country in COUNTRIES:
        name = f"inputs/metadata-{country}.json.gz"
        raw = _snapshot(
            repository / PREPARED / name, prepared["produced_file_sha256"][name]
        )
        metadata = _json_object(gzip.decompress(raw))
        if metadata["country"] != country:
            raise ValueError("country owner differs")
        country_count = 0
        sites: set[str] = set()
        for site in metadata["sites"]:
            site_id = site["site_id"]
            if (
                site["country"] != country
                or type(site_id) is not str
                or not site_id
                or site_id in sites
            ):
                raise ValueError("ambiguous represented site owner")
            sites.add(site_id)
            bins = site["candidate_bin_ids"]
            if (
                not isinstance(bins, list)
                or any(type(value) is not str or not value for value in bins)
                or len(set(bins)) != len(bins)
            ):
                raise ValueError("ambiguous represented site bins")
            site_bins[country, site_id] = tuple(bins)
            for sample_id in site["candidate_sample_ids"]:
                if type(sample_id) is not str or not sample_id or sample_id in all_ids:
                    raise ValueError("ambiguous represented sample owner")
                samples[country, sample_id] = site_id
                all_ids.add(sample_id)
                country_count += 1
        if (
            type(metadata["candidate_samples"]) is not int
            or metadata["candidate_samples"] != country_count
        ):
            raise ValueError("candidate sample roster differs")
    return taxa, samples, site_bins


def retained_samples(
    repository: Path,
) -> tuple[tuple[str, ...], dict[tuple[str, str], str]]:
    """Return pinned represented taxon and sample owners, without claiming source truth."""
    taxa, samples, _ = _retained_roster(repository)
    return taxa, samples


def assess_pooled_bin(
    repository: Path,
    *,
    country: str,
    site_id: str,
    bin_id: str,
    sample_laws: tuple[tuple[str, FixedPanelLaw], ...],
    independent_across_samples: bool,
) -> dict[str, Any]:
    """Model a positive pooled bin under caller-declared membership and iid draws."""
    taxa, roster, bins = _retained_roster(repository)
    if (
        (country, site_id) not in bins
        or type(bin_id) is not str
        or bin_id not in bins[country, site_id]
    ):
        raise ValueError("unknown retained site/bin candidate")
    sample_ids = [sample for sample, _ in sample_laws]
    if (
        not sample_ids
        or len(sample_ids) != len(set(sample_ids))
        or any(roster.get((country, sample)) != site_id for sample in sample_ids)
    ):
        raise ValueError("pool sample owners are invalid or duplicated")
    if any(len(law.weights) != len(taxa) + 1 for _, law in sample_laws):
        raise ValueError("sample law must use the represented taxon axis")
    law = pooled_iid_law(
        [item for _, item in sample_laws],
        independent_across_samples=independent_across_samples,
    )
    return {
        "schema_version": "nordic-hypothetical-positive-panel-bin.v1",
        "prepared_manifest_sha256": PREPARED_SHA256,
        "country": country,
        "site_id": site_id,
        "candidate_bin_id": bin_id,
        "caller_declared_sample_ids": sample_ids,
        "sample_bin_membership": "membership and completeness not verified; supplied by caller",
        "assumptions": "common categorical probabilities and independent fixed-effort grains across declared samples",
        "event": "positive pooled closed-panel count; prediction availability and other scoring gates are separate",
        "taxon_axis": taxa,
        "weights_outside_then_taxa": law.weights,
        "total_effort": law.effort,
        "admission": str(law.admission),
        "within_panel_mean": (
            [str(value) for value in law.conditional_composition_mean()]
            if law.admission
            else None
        ),
    }


def assess_samples(
    repository: Path, scenarios: tuple[SampleScenario, ...]
) -> dict[str, Any]:
    """Reweight declared sample scenarios without asserting the source law."""
    taxa, roster = retained_samples(repository)
    keys = [(item.country, item.sample_id) for item in scenarios]
    if len(keys) != len(set(keys)) or any(key not in roster for key in keys):
        raise ValueError("sample scenario is duplicate or outside the retained roster")
    if any(len(item.law.weights) != len(taxa) + 1 for item in scenarios):
        raise ValueError("scenario law must use the represented full taxon axis")
    posterior = admitted_weights(
        [item.law for item in scenarios], [item.prior for item in scenarios]
    )
    return {
        "schema_version": "nordic-hypothetical-positive-panel-samples.v1",
        "prepared_manifest_sha256": PREPARED_SHA256,
        "taxon_axis": taxa,
        "represented_candidate_sample_count": len(roster),
        "modeled_sample_count": len(scenarios),
        "selection_scope": "hypothetical per-sample fixed-iid admission; actual direct-pollen scoring selects positive pooled site/bin counts",
        "individual_observed_counts": "not assessed by this account",
        "admitted_mixture_composition_mean": [
            str(x)
            for x in admitted_composition_mean(
                [item.law for item in scenarios], [item.prior for item in scenarios]
            )
        ],
        "scenarios": [
            {
                "country": item.country,
                "site_id": roster[item.country, item.sample_id],
                "sample_id": item.sample_id,
                "effort": item.law.effort,
                "weights_outside_then_taxa": item.law.weights,
                "prior": str(item.prior),
                "admission": str(item.law.admission),
                "admitted_weight": str(weight),
                "within_panel_mean": (
                    [str(x) for x in item.law.conditional_composition_mean()]
                    if item.law.admission
                    else None
                ),
            }
            for item, weight in zip(scenarios, posterior, strict=True)
        ],
    }


def main() -> None:
    """Print a hypothetical fixed-iid account from explicit scenario inputs."""
    import argparse
    import re

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True, type=Path)
    parser.add_argument("--scenarios", required=True, type=Path)
    args = parser.parse_args()
    document = _json_object(args.scenarios.read_bytes())
    if (
        set(document) != {"sampling", "scenarios"}
        or document["sampling"] != "fixed-iid"
    ):
        raise ValueError("scenario document must explicitly declare fixed-iid sampling")
    raw_scenarios = document["scenarios"]
    if not isinstance(raw_scenarios, list) or not raw_scenarios:
        raise ValueError("scenario list must be nonempty")
    scenarios = []
    for row in raw_scenarios:
        if not isinstance(row, dict) or set(row) != {
            "country",
            "sample_id",
            "effort",
            "weights",
            "prior",
        }:
            raise ValueError("scenario fields differ")
        if (
            type(row["country"]) is not str
            or type(row["sample_id"]) is not str
            or not isinstance(row["weights"], list)
            or type(row["prior"]) is not str
            or len(row["prior"]) > 128
            or re.fullmatch(r"[0-9]+(?:/[1-9][0-9]*)?", row["prior"]) is None
        ):
            raise ValueError("invalid scenario identity, weights or exact prior")
        scenarios.append(
            SampleScenario(
                row["country"],
                row["sample_id"],
                FixedPanelLaw(
                    tuple(row["weights"]), row["effort"], document["sampling"]
                ),
                Fraction(row["prior"]),
            )
        )
    print(json.dumps(assess_samples(args.repository, tuple(scenarios)), indent=2))


if __name__ == "__main__":
    main()
