"""Compare two observed-pollen series with independent dated site context."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from fractions import Fraction
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.spatial.country_classification.validation import (
    coordinate_refusal_reason,
)
from bijux_pollenomics.core.geospatial.distance import haversine_km

from bijux_pollenomics_dev.source_completion.swedish_model_lineage import (
    EXPECTED_COHORT,
    NAMED_LAKE_RECORDS,
)

PREPARED = Path("docs/report/pollen-reconstruction/swedish-direct-pollen/prepared")
SEAD = Path("data/sead/derived/sweden_archaeology_site_discovery.geojson")
SEAD_SHA256 = "09ad82dfd7f24bdc9e4cd77239bc7e9357334526767a953c3a9cc76a29453686"
LINEAGE = Path("docs/report/countries/sweden/pollen-model-lineage/report.json")
LINEAGE_SHA256 = "59060984df4a798cdadeeb74ceeb8da7e807118175d547c52a4e18ee43a1edd0"
SITES = {"BUS": 53995, "BOKE": 54001}
# Exact prepared profiles bind the named cohort to the retained source bytes;
# changes need review rather than being silently relabelled as the other lake.
PREPARED_SHA256 = {
    "BUS": "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
    "BOKE": "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
}
TAXA = ("Alnus", "Plantago lanceolata")
DENOMINATORS = {
    "all_native_nisp": "native_fraction",
    "closed_16_nisp": "closed_16_fraction",
}
BUS_INVENTORY_POINT = (55.44559, 13.80172)


def _sead_context_features(content: bytes) -> list[dict[str, Any]]:
    """Bind a complete context edition and count each native feature once."""
    if hashlib.sha256(content).hexdigest() != SEAD_SHA256:
        raise ValueError(
            "Swedish SEAD context edition differs from the reviewed source"
        )
    collection = json.loads(content)
    features: list[dict[str, Any]] = collection["features"]
    if collection.get("type") != "FeatureCollection" or not features:
        raise ValueError("Swedish SEAD context requires a nonempty feature collection")
    records: set[str] = set()
    for feature in features:
        properties = feature["properties"]
        record_id = properties.get("record_id")
        site_id = properties.get("site_uuid")
        if not isinstance(record_id, str) or not record_id.strip():
            raise ValueError("Swedish SEAD context is missing a feature identity")
        if record_id in records:
            raise ValueError(
                f"Swedish SEAD context repeats feature identity: {record_id}"
            )
        if not isinstance(site_id, str) or not site_id.strip():
            raise ValueError("Swedish SEAD context is missing a physical site identity")
        records.add(record_id)
    return features


def _overlaps(start: float | None, end: float | None, lower: int, upper: int) -> bool:
    if start is None or end is None or start > end:
        return False
    if start == end:
        return lower <= start < upper
    return start < upper and end > lower


def _direction(before: Fraction, after: Fraction, minimum: Fraction) -> int:
    delta = after - before
    return 1 if delta >= minimum else -1 if delta <= -minimum else 0


def _pollen_status(
    previous: dict[str, dict[str, Any]],
    current: dict[str, dict[str, Any]],
    taxon: str,
    minimum: float,
) -> str:
    signs: list[int] = []
    threshold = Fraction(str(minimum))
    for site in SITES:
        cell_before, cell_after = previous[site], current[site]
        denominator_signs = [
            _direction(
                Fraction(cell_before["taxa"][taxon]["count"], cell_before[denominator]),
                Fraction(cell_after["taxa"][taxon]["count"], cell_after[denominator]),
                threshold,
            )
            for denominator in DENOMINATORS
        ]
        if 0 in denominator_signs or denominator_signs[0] != denominator_signs[1]:
            return "cannot_conclude_denominator_or_effect_threshold"
        signs.append(denominator_signs[0])
    return (
        "descriptive_agreement" if signs[0] == signs[1] else "descriptive_contradiction"
    )


def _weighted_fractions(observations: dict[str, dict[str, Any]]) -> dict[str, Any]:
    """Compare site means with count pooling within each declared composition."""
    denominators = {
        denominator: {
            "pooled_denominator_count": sum(
                observations[site][denominator] for site in SITES
            ),
            "taxa": {
                taxon: {
                    "equal_site_fraction": sum(
                        observations[site]["taxa"][taxon][fraction] for site in SITES
                    )
                    / len(SITES),
                    "pooled_count_fraction": sum(
                        observations[site]["taxa"][taxon]["count"] for site in SITES
                    )
                    / sum(observations[site][denominator] for site in SITES),
                }
                for taxon in TAXA
            },
        }
        for denominator, fraction in DENOMINATORS.items()
    }
    return {
        "site_count": len(SITES),
        "sample_count": sum(observations[site]["sample_count"] for site in SITES),
        "denominators": denominators,
    }


def _exact_weighted_fractions(
    observations: dict[str, Any], taxon: str, denominator: str
) -> tuple[Fraction, Fraction]:
    site_fractions = [
        Fraction(
            observations[site]["taxa"][taxon]["count"], observations[site][denominator]
        )
        for site in SITES
    ]
    pooled = Fraction(
        sum(observations[site]["taxa"][taxon]["count"] for site in SITES),
        sum(observations[site][denominator] for site in SITES),
    )
    return sum(site_fractions, Fraction()) / len(SITES), pooled


def _weighted_transition(
    older: dict[str, Any], younger: dict[str, Any], taxon: str, minimum: float
) -> dict[str, Any]:
    """Keep display deltas as floats while classifying exact count ratios."""
    comparisons = {}
    threshold = Fraction(str(minimum))
    old_observations = older["observations"]
    new_observations = younger["observations"]
    for denominator in DENOMINATORS:
        older_taxon = older["weighted_fractions"]["denominators"][denominator]["taxa"][
            taxon
        ]
        younger_taxon = younger["weighted_fractions"]["denominators"][denominator][
            "taxa"
        ][taxon]
        equal_delta = (
            younger_taxon["equal_site_fraction"] - older_taxon["equal_site_fraction"]
        )
        pooled_delta = (
            younger_taxon["pooled_count_fraction"]
            - older_taxon["pooled_count_fraction"]
        )

        old_equal, old_pooled = _exact_weighted_fractions(
            old_observations, taxon, denominator
        )
        new_equal, new_pooled = _exact_weighted_fractions(
            new_observations, taxon, denominator
        )
        equal_direction = _direction(old_equal, new_equal, threshold)
        pooled_direction = _direction(old_pooled, new_pooled, threshold)
        comparisons[denominator] = {
            "equal_site_delta_fraction": equal_delta,
            "pooled_count_delta_fraction": pooled_delta,
            "equal_site_direction": equal_direction,
            "pooled_count_direction": pooled_direction,
            "direction_class_changed": equal_direction != pooled_direction,
            "opposite_qualified_direction": equal_direction * pooled_direction == -1,
        }
    return comparisons


def _validate_lake_owners_and_lineage(
    prepared: dict[str, dict[str, Any]], lineage: dict[str, Any]
) -> None:
    """Bind the two declared site owners and verify each reported grid overlap."""
    for code, data in prepared.items():
        dataset, site_id, site_name = EXPECTED_COHORT[code]
        if (
            data.get("dataset_id") != str(dataset)
            or data.get("site_id") != str(site_id)
            or data.get("record_id") != f"neotoma-dataset:{dataset}"
            or data.get("group_id") != f"neotoma-site:{site_id}"
            or data.get("collection_unit") != code
            or data.get("site") != site_name
        ):
            raise ValueError(f"Prepared lake identity differs from cohort: {code}")
    if len({data["group_id"] for data in prepared.values()}) != len(prepared):
        raise ValueError("Prepared lakes do not have distinct site owners")
    sites = lineage.get("sites")
    targets = lineage.get("targets")
    if (
        lineage.get("schema_version") != "swedish-pollen-landclim-input-lineage.v1"
        or not isinstance(sites, list)
        or not isinstance(targets, list)
    ):
        raise ValueError("Modeled cover lineage requires named sites and targets")
    if any(not isinstance(site, dict) for site in sites):
        raise ValueError("Modeled cover lineage has invalid site metadata")
    site_by_record = {site.get("landclim_record_id"): site for site in sites}
    expected_records = {
        f"937075:{'ABB' if code == 'ABBO' else code}" for code in EXPECTED_COHORT
    }
    if len(site_by_record) != len(sites) or set(site_by_record) != expected_records:
        raise ValueError("Modeled cover lineage repeats or omits a site owner")
    site_grids: dict[str, int] = {}
    for code in EXPECTED_COHORT:
        record = f"937075:{'ABB' if code == 'ABBO' else code}"
        site = site_by_record.get(record)
        dataset, site_id, site_name = EXPECTED_COHORT[code]
        if (
            not isinstance(site, dict)
            or site.get("neotoma_dataset_id") != dataset
            or site.get("neotoma_site_id") != site_id
            or site.get("site") != site_name
            or type(site.get("landclim_grid_record_id")) is not int
        ):
            raise ValueError(f"Modeled cover lineage has wrong lake owner: {code}")
        if code in prepared and site.get("sample_count_each") != prepared[code].get(
            "sample_count"
        ):
            raise ValueError(f"Modeled cover lineage sample count differs: {code}")
        site_grids[record] = site["landclim_grid_record_id"]
    shared_count = 0
    target_names: set[str] = set()
    for target in targets:
        if not isinstance(target, dict):
            raise ValueError("Modeled cover lineage has invalid target metadata")
        grid = target.get("landclim_grid_record_id")
        records = target.get("shared_input_site_records")
        if type(grid) is not int or not isinstance(records, list):
            raise ValueError("Modeled cover lineage has invalid target grid")
        if any(not isinstance(record, str) for record in records) or len(
            records
        ) != len(set(records)):
            raise ValueError("Modeled cover lineage repeats or misstates site records")
        name = target.get("target")
        if not isinstance(name, str) or not name or name in target_names:
            raise ValueError("Modeled cover lineage repeats or omits a target")
        target_names.add(name)
        expected = {
            record for record, site_grid in site_grids.items() if site_grid == grid
        }
        if set(records) != expected:
            raise ValueError("Modeled cover lineage target/site grid identities differ")
        shared_count += NAMED_LAKE_RECORDS.issubset(records)
    if (
        len(targets) != 6
        or lineage.get("target_count") != len(targets)
        or lineage.get("targets_sharing_bus_boke_grid") != shared_count
        or shared_count != 5
        or {site_grids[record] for record in NAMED_LAKE_RECORDS} != {779}
    ):
        raise ValueError("Modeled cover lineage requires new review")


def publish(repository: Path, output: Path) -> dict[str, Any]:
    """Retain source-supported counts, overlap context and qualified outcomes."""
    repository = repository.resolve()
    paths = [
        repository / PREPARED / f"dataset-{number}.json" for number in SITES.values()
    ]
    paths.extend((repository / SEAD, repository / LINEAGE))
    # One captured buffer supplies parsing, validation and receipt identity.
    # A later source read cannot prove what the comparison actually consumed.
    source_bytes = {path: path.read_bytes() for path in paths}
    prepared = {
        site: json.loads(source_bytes[repository / PREPARED / f"dataset-{number}.json"])
        for site, number in SITES.items()
    }
    if any(data["sample_age_bounds_present"] for data in prepared.values()):
        raise ValueError("Sample-age uncertainty contract changed")
    lineage = json.loads(source_bytes[repository / LINEAGE])
    _validate_lake_owners_and_lineage(prepared, lineage)
    if hashlib.sha256(source_bytes[repository / LINEAGE]).hexdigest() != LINEAGE_SHA256:
        raise ValueError("Modeled cover lineage source bytes require new review")
    for code, path in zip(SITES, paths[: len(SITES)], strict=True):
        if hashlib.sha256(source_bytes[path]).hexdigest() != PREPARED_SHA256[code]:
            raise ValueError(f"Prepared lake source bytes require new review: {code}")
    features = _sead_context_features(source_bytes[repository / SEAD])
    centres = {
        site: (data["latitude"], data["longitude"]) for site, data in prepared.items()
    }
    centres["BUS_inventory"] = BUS_INVENTORY_POINT
    nearby: dict[str, dict[int, list[dict[str, Any]]]] = {
        centre: {10: [], 20: []} for centre in centres
    }
    for feature in features:
        geometry = feature.get("geometry")
        if not geometry or geometry["type"] != "Point":
            continue
        lon, lat = geometry["coordinates"]
        if coordinate_refusal_reason(lon, lat) is not None:
            raise ValueError("Swedish SEAD context point is out of geographic bounds")
        for centre, (centre_lat, centre_lon) in centres.items():
            distance = haversine_km(
                latitude_a=centre_lat,
                longitude_a=centre_lon,
                latitude_b=lat,
                longitude_b=lon,
            )
            if distance <= 20:
                nearby[centre][20].append(feature["properties"])
                if distance <= 10:
                    nearby[centre][10].append(feature["properties"])
    common = set.intersection(*(set(data["bins"]) for data in prepared.values()))
    if common != {str(index) for index in range(-1, 12)}:
        raise ValueError("Common 500-cal-BP bin set changed")
    windows: list[dict[str, Any]] = []
    for index in sorted(map(int, common)):
        lower, upper = index * 500, (index + 1) * 500
        observations: dict[str, dict[str, Any]] = {}
        for site, data in prepared.items():
            cell = data["bins"][str(index)]
            taxa = {
                taxon: {
                    "count": cell["counts"][taxon],
                    "native_fraction": cell["counts"][taxon] / cell["all_nisp_count"],
                    "closed_16_fraction": cell["counts"][taxon]
                    / cell["closed_nisp_count"],
                }
                for taxon in TAXA
            }
            context = {}
            for centre_key, centre_label in (
                (site, "neotoma_point"),
                ("BUS_inventory", "inventory_point"),
            ):
                if centre_key != site and site != "BUS":
                    continue
                for radius in (10, 20):
                    overlapping = [
                        record
                        for record in nearby[centre_key][radius]
                        if _overlaps(
                            record.get("time_start_bp"),
                            record.get("time_end_bp"),
                            lower,
                            upper,
                        )
                    ]
                    context[f"{radius}km_{centre_label}"] = {
                        "dated_feature_count": len(overlapping),
                        "distinct_site_count": len(
                            {record["site_uuid"] for record in overlapping}
                        ),
                    }
            observations[site] = {
                "sample_count": cell["sample_count"],
                "all_native_nisp": cell["all_nisp_count"],
                "closed_16_nisp": cell["closed_nisp_count"],
                "taxa": taxa,
                "sead_chronology_context": context,
            }
        windows.append(
            {
                "bin_index": index,
                "lower_cal_bp": lower,
                "upper_cal_bp_exclusive": upper,
                "observations": observations,
                "weighted_fractions": _weighted_fractions(observations),
                "sead_to_pollen_outcome": "incomparable_no_qualified_ecological_proxy",
                "land_use_outcome": "cannot_conclude_no_independent_vegetation_measurement",
            }
        )
    transitions = [
        {
            "older_bin_index": older["bin_index"],
            "younger_bin_index": younger["bin_index"],
            "taxon": taxon,
            "minimum_change_fraction": minimum,
            "pollen_site_direction_outcome": _pollen_status(
                older["observations"], younger["observations"], taxon, minimum
            ),
            "weighting_sensitivity": _weighted_transition(
                older, younger, taxon, minimum
            ),
            "inference_scope": "descriptive_two_site_pollen_only_no_age_bounds",
        }
        for minimum in (0.005, 0.01)
        for younger, older in zip(windows, windows[1:], strict=False)
        for taxon in TAXA
    ]
    broad_windows: list[dict[str, Any]] = []
    for pair_start in range(0, 12, 2):
        pair = (windows[pair_start + 1], windows[pair_start + 2])
        broad_observations: dict[str, dict[str, Any]] = {}
        for site in SITES:
            native = sum(cell["observations"][site]["all_native_nisp"] for cell in pair)
            closed = sum(cell["observations"][site]["closed_16_nisp"] for cell in pair)
            broad_taxa: dict[str, dict[str, float | int]] = {}
            for taxon in TAXA:
                count = sum(
                    cell["observations"][site]["taxa"][taxon]["count"] for cell in pair
                )
                broad_taxa[taxon] = {
                    "count": count,
                    "native_fraction": count / native,
                    "closed_16_fraction": count / closed,
                }
            broad_observations[site] = {
                "all_native_nisp": native,
                "closed_16_nisp": closed,
                "taxa": broad_taxa,
            }
        broad_windows.append(
            {
                "lower_cal_bp": pair_start * 500,
                "upper_cal_bp_exclusive": (pair_start + 2) * 500,
                "observations": broad_observations,
            }
        )
    broad_transitions = [
        {
            "older_lower_cal_bp": older["lower_cal_bp"],
            "younger_lower_cal_bp": younger["lower_cal_bp"],
            "taxon": taxon,
            "minimum_change_fraction": minimum,
            "pollen_site_direction_outcome": _pollen_status(
                older["observations"], younger["observations"], taxon, minimum
            ),
        }
        for minimum in (0.005, 0.01)
        for younger, older in zip(broad_windows, broad_windows[1:], strict=False)
        for taxon in TAXA
    ]
    weighting_summary = {
        denominator: {
            "matched_transition_count": len(transitions),
            "direction_class_changed_count": sum(
                row["weighting_sensitivity"][denominator]["direction_class_changed"]
                for row in transitions
            ),
            "opposite_qualified_direction_count": sum(
                row["weighting_sensitivity"][denominator][
                    "opposite_qualified_direction"
                ]
                for row in transitions
            ),
        }
        for denominator in DENOMINATORS
    }
    report: dict[str, Any] = {
        "schema_version": "swedish-two-lake-observed-pollen-trajectory.v1",
        "question": "Do BUS and BOKE observed pollen fractions move together across common 500-cal-BP bins, and can dated independent context support a land-use conclusion?",
        "answer": "Some source-local pollen changes may agree or contradict descriptively; dated SEAD site context lacks a qualified comparable ecological measurement, and LandClim grid 779 shares these input sites. No independent land-use or vegetation conclusion follows.",
        "bin_count": len(windows),
        "transition_count": len(transitions),
        "taxa": list(TAXA),
        "country_scope": {
            "SE": "two named Swedish sites; descriptive within-country question only",
            "DK": "not evaluated for this named two-site question",
            "NO": "not evaluated for this named two-site question",
            "FI": "not evaluated for this named two-site question",
        },
        "source_roles": {
            "neotoma": "two independent observed-pollen site series, same exact taxon labels",
            "sead": "independent dated site-location context only, not land-use magnitude",
            "landclim": "model grid 779 with BUS/BOKE input-lineage overlap, excluded from validation outcome",
        },
        "uncertainty": {
            "pollen_sample_age_bounds": "absent in both prepared cohorts",
            "bin_width_years": 500,
            "alternate_aggregation_width_years": 1000,
            "direction_thresholds_fraction": [0.005, 0.01],
            "denominators": ["all_native_nisp", "closed_16_nisp"],
            "sead_radii_km": [10, 20],
            "bus_alternate_centre": {
                "latitude": BUS_INVENTORY_POINT[0],
                "longitude": BUS_INVENTORY_POINT[1],
                "source": "Jenny et al. 2016 supplement Table S2; lake point, not BUS core",
                "url": "https://pure.mpg.de/rest/items/item_2354057/component/file_2357941/content",
            },
            "thresholds_are_sign_sensitivity_not_sampling_confidence_intervals": True,
        },
        "weighting_sensitivity": {
            "equal_site_method": "arithmetic mean of the two site fractions within each common bin",
            "pooled_count_method": "sum of named-taxon counts divided by the sum of the matching denominator counts within each common bin",
            "denominator_count_weights": {
                "all_native_nisp": "all native NISP counts at BUS and BOKE",
                "closed_16_nisp": "closed 16-taxon NISP counts at BUS and BOKE",
            },
            "direction_classes": {
                "1": "increase",
                "0": "below threshold",
                "-1": "decrease",
            },
            "matched_transition_count": len(transitions),
            "matched_denominator_comparison_count": len(transitions)
            * len(DENOMINATORS),
            "by_denominator": weighting_summary,
            "inference_scope": "descriptive_two_site_pollen_only_no_age_bounds",
        },
        "windows": windows,
        "transitions": transitions,
        "alternate_1000_year_windows": broad_windows,
        "alternate_1000_year_transitions": broad_transitions,
        "inputs": [
            {
                "path": str(path.relative_to(repository)),
                "sha256": hashlib.sha256(source_bytes[path]).hexdigest(),
            }
            for path in paths
        ],
    }
    for code, path in zip(SITES, paths[: len(SITES)], strict=True):
        if hashlib.sha256(path.read_bytes()).hexdigest() != PREPARED_SHA256[code]:
            raise ValueError(
                f"Prepared lake source bytes changed during comparison: {code}"
            )
    if (
        hashlib.sha256((repository / LINEAGE).read_bytes()).hexdigest()
        != LINEAGE_SHA256
    ):
        raise ValueError("Modeled cover lineage source bytes changed during comparison")
    output.mkdir(parents=True, exist_ok=True)
    (output / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    csv_rows = []
    for transition in transitions:
        row = {
            key: value
            for key, value in transition.items()
            if key != "weighting_sensitivity"
        }
        for denominator, comparison in transition["weighting_sensitivity"].items():
            row.update(
                {f"{denominator}_{key}": value for key, value in comparison.items()}
            )
        csv_rows.append(row)
    with (output / "transitions.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=list(csv_rows[0]), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(csv_rows)
    return report


def main() -> None:
    """Run the CLI to compare two observed-pollen series with independent dated site context."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = publish(args.repository, args.output)
    print(
        json.dumps(
            {"bins": report["bin_count"], "transitions": report["transition_count"]}
        )
    )


if __name__ == "__main__":
    main()
