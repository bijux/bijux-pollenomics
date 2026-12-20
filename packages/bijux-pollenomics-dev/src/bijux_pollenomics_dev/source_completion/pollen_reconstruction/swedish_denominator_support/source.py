"""Bind all native Swedish pollen labels to the maintained trajectory."""

from __future__ import annotations

from collections import Counter, defaultdict
from fractions import Fraction
from hashlib import sha256
import inspect
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.collection.sources.neotoma import (
    is_native_pollen,
    require_neotoma_point_age,
    validate_neotoma_selected_download,
)
from bijux_pollenomics_dev.source_completion import (
    swedish_direct_pollen,
    swedish_lake_trajectory,
)

from . import solver

PINS = {
    "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-008.json": "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134",
    "docs/report/countries/sweden/observed-pollen-trajectory/report.json": "7e178e4e45434e5f63720be3b118010d37ae3088f616282fa97ae49c37f45f6b",
    "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-53995.json": "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
    "docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-54001.json": "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
}
SITES = {53995: ("BUS", 28869, 39238, 38418), 54001: ("BOKE", 28872, 39241, 38422)}


def _snapshot(root: Path) -> tuple[dict[str, bytes], dict[str, Any]]:
    raw = {name: (root / name).read_bytes() for name in PINS}
    if any(
        sha256(raw[name]).hexdigest() != expected for name, expected in PINS.items()
    ):
        raise ValueError("Swedish pollen source identity differs")
    return raw, {name: json.loads(data) for name, data in raw.items()}


def _runtime_sources(root: Path) -> dict[str, str]:
    objects = (
        inspect.getmodule(is_native_pollen),
        inspect.getmodule(require_neotoma_point_age),
        inspect.getmodule(validate_neotoma_selected_download),
        swedish_direct_pollen,
        swedish_lake_trajectory,
        solver,
    )
    paths = {Path(__file__).resolve()}
    for module in objects:
        if module is None or module.__file__ is None:
            raise ValueError("Source owner has no runtime file identity")
        paths.add(Path(module.__file__).resolve())
    result = {}
    for path in paths:
        if not path.is_relative_to(root):
            raise ValueError("Runtime owner is outside requested repository")
        result[str(path.relative_to(root))] = sha256(path.read_bytes()).hexdigest()
    return result


def _panel_delta(
    old_count: int, new_count: int, old_denominator: int, new_denominator: int
) -> str | None:
    if old_denominator == 0 or new_denominator == 0:
        return None
    return str(
        Fraction(new_count, new_denominator) - Fraction(old_count, old_denominator)
    )


def inspect_source(
    repository: Path, checker: str, *, selected_labels: tuple[str, ...] | None = None
) -> dict[str, Any]:
    """Reconcile native samples and certify each originally qualifying row.

    No reported datum contributes no reported count under the retained source
    pivot convention; it does not establish biological absence or exact age.
    """
    root = repository.resolve()
    before, decoded = _snapshot(root)
    code_before = _runtime_sources(root)
    raw = decoded[next(iter(PINS))]
    report = decoded[
        "docs/report/countries/sweden/observed-pollen-trajectory/report.json"
    ]
    if report.get("schema_version") != "swedish-two-lake-observed-pollen-trajectory.v1":
        raise ValueError("Trajectory report schema differs")
    if any(type(row["bin_index"]) is not int for row in report["windows"]):
        raise ValueError("Trajectory window identity is not an integer")
    windows = {row["bin_index"]: row for row in report["windows"]}
    if set(windows) != set(range(-1, 12)) or len(windows) != len(report["windows"]):
        raise ValueError("Trajectory window roster differs")
    prepared = {
        did: decoded[
            f"docs/report/pollen-reconstruction/swedish-direct-pollen/prepared/dataset-{did}.json"
        ]
        for did in SITES
    }
    axis = tuple(prepared[53995]["bins"]["0"]["counts"])
    if (
        len(axis) != 16
        or len(set(axis)) != 16
        or not {"Alnus", "Plantago lanceolata"} <= set(axis)
    ):
        raise ValueError("Shared base taxon axis differs")
    counts: dict[tuple[str, int], Counter[str]] = defaultdict(Counter)
    sample_rosters: dict[tuple[str, int], list[tuple[int, int, str]]] = defaultdict(
        list
    )
    seen_datasets: set[int] = set()
    for source_row in raw["rows"]:
        site = source_row["site"]
        did = site.get("dataset", {}).get("datasetid")
        if did not in SITES:
            continue
        if type(did) is not int:
            raise ValueError("Native dataset identity is not an integer")
        label, site_id, collection_id, chronology_id = SITES[did]
        if did in seen_datasets:
            raise ValueError("Duplicate native dataset")
        seen_datasets.add(did)
        validate_neotoma_selected_download(
            source_row,
            expected_dataset_id=did,
            expected_site_id=site_id,
            expected_collection_unit_id=collection_id,
            expected_dataset_type="pollen",
            expected_database="European Pollen Database",
        )
        profile = prepared[did]
        if (
            profile["dataset_id"] != str(did)
            or profile["site_id"] != str(site_id)
            or profile["chronology_id"] != str(chronology_id)
        ):
            raise ValueError("Prepared source owner differs")
        ids: set[int] = set()
        units: set[int] = set()
        for sample in site["collectionunit"]["dataset"]["samples"]:
            sid, unit = sample.get("sampleid"), sample.get("analysisunitid")
            if (
                type(sid) is not int
                or sid <= 0
                or sid in ids
                or type(unit) is not int
                or unit <= 0
                or unit in units
            ):
                raise ValueError("Duplicate or invalid native sample ownership")
            ids.add(sid)
            units.add(unit)
            ages = sample.get("ages")
            if (
                not isinstance(ages, list)
                or len(ages) != 1
                or not isinstance(ages[0], dict)
                or type(ages[0].get("chronologyid")) is not int
                or ages[0].get("chronologyid") != chronology_id
                or ages[0].get("agetype") != "Calibrated radiocarbon years BP"
            ):
                raise ValueError("Native sample chronology differs")
            age = ages[0]
            point = require_neotoma_point_age(
                age.get("age"),
                younger_bp=age.get("ageyounger"),
                older_bp=age.get("ageolder"),
                allow_negative_bp=True,
            )
            if age.get("ageyounger") is not None or age.get("ageolder") is not None:
                raise ValueError("Unexpected native sample age bounds")
            bin_index = int(float(point) // 500)
            if bin_index not in windows:
                continue
            sample_rosters[label, bin_index].append((sid, unit, str(point)))
            names: set[str] = set()
            for datum in sample["datum"]:
                if datum.get("units") != "NISP" or not is_native_pollen(
                    datum.get("element"), datum.get("elementtype")
                ):
                    continue
                name, value = datum.get("variablename"), datum.get("value")
                if (
                    type(name) is not str
                    or not name
                    or name in names
                    or type(value) is not int
                    or value < 0
                ):
                    raise ValueError("Native pollen label is invalid or repeated")
                names.add(name)
                counts[label, bin_index][name] += value
    if seen_datasets != set(SITES):
        raise ValueError("Both native datasets are required")
    for did, (site, _, _, _) in SITES.items():
        for index, window in windows.items():
            p = prepared[did]["bins"].get(str(index))
            if not isinstance(p, dict) or tuple(p["counts"]) != axis:
                raise ValueError("Prepared panel or window identity differs")
            values = counts[site, index]
            obs = window["observations"][site]
            if (
                sum(values.values()) != p["all_nisp_count"]
                or sum(values.values()) != obs["all_native_nisp"]
                or sum(values[taxon] for taxon in axis) != p["closed_nisp_count"]
                or p["closed_nisp_count"] != obs["closed_16_nisp"]
                or len(sample_rosters[site, index]) != p["sample_count"]
                or p["sample_count"] != obs["sample_count"]
                or any(values[taxon] != p["counts"][taxon] for taxon in axis)
                or any(
                    values[taxon] != obs["taxa"][taxon]["count"]
                    for taxon in swedish_lake_trajectory.TAXA
                )
            ):
                raise ValueError("Native and prepared pollen window differ")
    labels = tuple(
        sorted(
            {
                name
                for values in counts.values()
                for name, value in values.items()
                if value > 0
            }
            - set(axis)
        )
    )
    if not labels:
        raise ValueError("No observed additional labels")
    if selected_labels is not None and (
        not isinstance(selected_labels, tuple)
        or any(type(label) is not str for label in selected_labels)
        or len(set(selected_labels)) != len(selected_labels)
        or not set(selected_labels) <= set(labels)
    ):
        raise ValueError("Selected panel must contain distinct represented labels")
    transitions = report["transitions"]
    keys = [
        (
            row["older_bin_index"],
            row["younger_bin_index"],
            row["taxon"],
            str(row["minimum_change_fraction"]),
        )
        for row in transitions
    ]
    expected = {
        (index, index - 1, taxon, threshold)
        for index in range(12)
        for taxon in swedish_lake_trajectory.TAXA
        for threshold in ("0.005", "0.01")
    }
    if len(keys) != 48 or set(keys) != expected:
        raise ValueError("Trajectory transition roster differs")
    results = []
    for row in transitions:
        old, new, taxon = row["older_bin_index"], row["younger_bin_index"], row["taxon"]
        threshold = Fraction(str(row["minimum_change_fraction"]))
        old_obs, new_obs = windows[old]["observations"], windows[new]["observations"]
        original = swedish_lake_trajectory._pollen_status(
            old_obs, new_obs, taxon, float(threshold)
        )
        if original != row["pollen_site_direction_outcome"]:
            raise ValueError("Maintained source decision differs")
        entry: dict[str, Any] = {
            "older_bin_index": old,
            "younger_bin_index": new,
            "taxon": taxon,
            "threshold": str(threshold),
            "original": original,
            "sites": {},
        }
        if selected_labels is not None:
            selected_deltas = {}
            for site in ("BUS", "BOKE"):
                x, y = counts[site, old], counts[site, new]
                xden = old_obs[site]["closed_16_nisp"] + sum(
                    x[name] for name in selected_labels
                )
                yden = new_obs[site]["closed_16_nisp"] + sum(
                    y[name] for name in selected_labels
                )
                selected_deltas[site] = _panel_delta(x[taxon], y[taxon], xden, yden)
            entry["selected_panel_deltas"] = selected_deltas
        if original.startswith("cannot"):
            entry["disposition"] = "not_originally_qualified"
            results.append(entry)
            continue
        for site in ("BUS", "BOKE"):
            older, younger = counts[site, old], counts[site, new]
            a, b = old_obs[site]["closed_16_nisp"], new_obs[site]["closed_16_nisp"]
            old_count, new_count = older[taxon], younger[taxon]
            signed = Fraction(new_count, b) - Fraction(old_count, a)
            if abs(signed) < threshold:
                raise ValueError("Qualified source row lacks baseline threshold")
            rising = signed > 0
            additions = tuple(
                solver.Addition(
                    name,
                    older[name] if rising else younger[name],
                    younger[name] if rising else older[name],
                )
                for name in labels
            )
            decision = solver.certify(
                first=a if rising else b,
                second=b if rising else a,
                old_count=old_count if rising else new_count,
                new_count=new_count if rising else old_count,
                threshold=threshold,
                additions=additions,
                checker=checker,
            )
            site_result: dict[str, Any] = {
                "direction": "increase" if rising else "decrease",
                "passed": decision.passed,
                "witness": decision.witness,
                "endpoint": decision.endpoint,
                "peak_states": decision.stage_peak_states,
                "payload_bytes": decision.payload_bytes,
            }
            if decision.witness is not None:
                choice = set(decision.witness)
                deltas = {}
                for other in ("BUS", "BOKE"):
                    x, y = counts[other, old], counts[other, new]
                    xden = old_obs[other]["closed_16_nisp"] + sum(
                        x[name] for name in choice
                    )
                    yden = new_obs[other]["closed_16_nisp"] + sum(
                        y[name] for name in choice
                    )
                    deltas[other] = str(
                        Fraction(y[taxon], yden) - Fraction(x[taxon], xden)
                    )
                site_result["same_panel_site_deltas"] = deltas
            entry["sites"][site] = site_result
        entry["disposition"] = (
            "universal_on_represented_panels"
            if all(value["passed"] for value in entry["sites"].values())
            else "counterexample_found"
        )
        results.append(entry)
    after, _ = _snapshot(root)
    if after != before or _runtime_sources(root) != code_before:
        raise ValueError("Source or runtime owner changed during analysis")
    return {
        "source_sha256": dict(PINS),
        "runtime_sha256": code_before,
        "base_axis": axis,
        "additional_labels": labels,
        "selected_labels": selected_labels,
        "sample_rosters": {
            f"{site}:{index}": tuple(rows)
            for (site, index), rows in sorted(sample_rosters.items())
        },
        "rows": results,
    }
