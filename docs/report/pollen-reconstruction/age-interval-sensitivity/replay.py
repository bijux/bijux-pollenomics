"""Replay the ABBO LegacyAge interval-contained direct-pollen sensitivity."""

from __future__ import annotations

import argparse
from contextlib import redirect_stdout
import csv
import hashlib
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as direct
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_scale_epochs import (
    CURRENT,
    compare_epochs,
    read_archived,
    read_epoch,
)
from bijux_pollenomics_dev.source_completion.publication.json_outputs import (
    publish_json_outputs,
)
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import (
    native_site_metadata,
)

HERE = Path(__file__).resolve().parent
ORIGINAL = Path("docs/report/pollen-reconstruction/swedish-direct-pollen")
JOIN = Path(
    "docs/report/source-relations/neotoma/legacyage-chronology/sample-depth-join.csv"
)
RAW = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads/part-004.json")
SOURCE_HASHES = {
    str(JOIN): "00fb70fc6201b07873d2ec13ea59ec6018c656ae5f680f881c055d1a0a4b4ac6",
    str(RAW): "d96046c88b497ba07082120e446fecacad0d9b5533d8960bdbc03811976ea435",
    str(
        RAW.with_name("part-008.json")
    ): "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134",
    str(
        ORIGINAL / "prepared/dataset-19913.json"
    ): "fad881f64fae9fcf632854068274375f4f842398cfe2255ba71b68e9a6335d79",
    str(
        ORIGINAL / "prepared/dataset-53995.json"
    ): "7ff0ce9286983ab726e6fb9bcd95df3cf393ef0df7efde81a79b78d2c3fd92e5",
    str(
        ORIGINAL / "prepared/dataset-54001.json"
    ): "3231eb8ca83f99b3ecdeca8eb8aacc7f60c4bbf2547dca2c0e2c23a98e98b520",
}
SUPPORT_FIELDS = (
    "sample_id",
    "depth_cm",
    "neotoma_age_cal_bp",
    "legacyage_min_cal_bp",
    "legacyage_max_cal_bp",
    "possible_common_bins",
    "contained_common_bin",
    "admission",
    "all_nisp_count",
    "closed_nisp_count",
)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def checked_inputs(repository: Path) -> None:
    for relative, expected in SOURCE_HASHES.items():
        if sha(repository / relative) != expected:
            raise ValueError(f"source bytes changed: {relative}")


def dump(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def prepare(repository: Path, output: Path) -> str:
    """Prepare outcomes without mixing an ABBO target into any prediction fold."""
    if output.exists():
        raise ValueError(f"output must be absent: {output}")
    checked_inputs(repository)
    config = json.loads((HERE / "config.json").read_text(encoding="utf-8"))
    parent_config = json.loads(
        (repository / ORIGINAL / "config.json").read_text(encoding="utf-8")
    )
    bins = config["common_age_bin_ids"]
    if bins != [3, 4, 5, 9] or config["closed_taxa"] != parent_config["closed_taxa"]:
        raise ValueError("declared common support or taxon denominator changed")
    if config["sites"] != parent_config["sites"]:
        raise ValueError("site identity or coordinates changed")

    source_rows = [
        row
        for row in csv.DictReader(
            (repository / JOIN).open(encoding="utf-8", newline="")
        )
        if row["dataset_id"] == "19913"
    ]
    join_rows = {row["sample_id"]: row for row in source_rows}
    if len(source_rows) != 107 or len(join_rows) != 107:
        raise ValueError("ABBO LegacyAge join is incomplete or duplicated")
    records, source_hashes = direct._records(repository / RAW.parent)
    if any(
        source_hashes[part] != SOURCE_HASHES[str(RAW.with_name(part))]
        for part in source_hashes
    ):
        raise ValueError("Swedish interval raw source edition differs")
    source_metadata = {
        dataset: native_site_metadata(dataset, direct.DATASETS[dataset], record["site"])
        for dataset, record in records.items()
    }
    samples = records["19913"]["site"]["collectionunit"]["dataset"]["samples"]
    prior = json.loads(
        (repository / ORIGINAL / "prepared/dataset-19913.json").read_text(
            encoding="utf-8"
        )
    )
    taxa = tuple(config["closed_taxa"])
    profile = {**prior, "bins": {}}
    support: list[dict[str, Any]] = []
    seen: set[str] = set()
    for sample in samples:
        sample_id = f"neotoma:sample:{sample['sampleid']}"
        row = join_rows.get(sample_id)
        if row is None or sample_id in seen:
            raise ValueError(f"unmatched or duplicate ABBO sample: {sample_id}")
        seen.add(sample_id)
        native_age = sample["ages"]
        if len(native_age) != 1 or float(native_age[0]["age"]) != float(
            row["neotoma_age_cal_bp"]
        ):
            raise ValueError(f"native sample age differs: {sample_id}")
        if float(sample["depth"]) != float(row["depth_cm"]):
            raise ValueError(f"sample depth differs: {sample_id}")
        low, high = (
            float(row["legacyage_min_cal_bp"]),
            float(row["legacyage_max_cal_bp"]),
        )
        if not low <= high:
            raise ValueError(f"invalid S5 interval: {sample_id}")
        # S5 endpoints are closed; the study bins are [lower, upper).
        possible = [
            bin_id
            for bin_id in bins
            if low < (bin_id + 1) * 500 and high >= bin_id * 500
        ]
        contained = [
            bin_id
            for bin_id in bins
            if low >= bin_id * 500 and high < (bin_id + 1) * 500
        ]
        if len(contained) > 1:
            raise ValueError(f"sample wholly contained in multiple bins: {sample_id}")
        counts = dict.fromkeys(taxa, 0)
        all_nisp = 0
        names: set[str] = set()
        for datum in sample["datum"]:
            if datum.get("units") != "NISP" or datum.get("elementtype") != "pollen":
                continue
            name, value = datum.get("variablename"), datum.get("value")
            if (
                not isinstance(name, str)
                or type(value) is not int
                or value < 0
                or name in names
            ):
                raise ValueError(f"invalid or duplicate ABBO datum: {sample_id}")
            names.add(name)
            all_nisp += value
            if name in counts:
                counts[name] += value
        if all_nisp <= 0:
            raise ValueError(f"empty ABBO sample: {sample_id}")
        selected = contained[0] if contained else None
        support.append(
            {
                "sample_id": sample_id,
                "depth_cm": row["depth_cm"],
                "neotoma_age_cal_bp": row["neotoma_age_cal_bp"],
                "legacyage_min_cal_bp": row["legacyage_min_cal_bp"],
                "legacyage_max_cal_bp": row["legacyage_max_cal_bp"],
                "possible_common_bins": ";".join(map(str, possible)),
                "contained_common_bin": "" if selected is None else selected,
                "admission": "contained"
                if selected is not None
                else "unresolved_in_common_bins"
                if possible
                else "outside_common_bins",
                "all_nisp_count": all_nisp,
                "closed_nisp_count": sum(counts.values()),
            }
        )
        if selected is not None:
            bucket = profile["bins"].setdefault(
                str(selected),
                {
                    "counts": dict.fromkeys(taxa, 0),
                    "all_nisp_count": 0,
                    "closed_nisp_count": 0,
                    "sample_count": 0,
                },
            )
            for name, value in counts.items():
                bucket["counts"][name] += value
            bucket["all_nisp_count"] += all_nisp
            bucket["closed_nisp_count"] += sum(counts.values())
            bucket["sample_count"] += 1
    if seen != set(join_rows) or set(map(int, profile["bins"])) != set(bins):
        raise ValueError("ABBO sample or selected bin coverage changed")
    if any(x["closed_nisp_count"] <= 0 for x in profile["bins"].values()):
        raise ValueError("selected bin has no closed pollen counts")
    selected_rows = [row for row in support if row["admission"] == "contained"]
    profile.update(
        chronology_id="PANGAEA.933132/S5",
        chronology_name="LegacyAge 1.0 AWI Bacon",
        sample_age_bounds_present=True,
        sample_count=len(selected_rows),
        all_nisp_count=sum(int(row["all_nisp_count"]) for row in selected_rows),
        closed_nisp_count=sum(int(row["closed_nisp_count"]) for row in selected_rows),
        age_min_cal_bp=min(float(row["legacyage_min_cal_bp"]) for row in selected_rows),
        age_max_cal_bp=max(float(row["legacyage_max_cal_bp"]) for row in selected_rows),
        age_support_policy="full S5 reported 95% interval inside one half-open 500-cal-BP bin",
    )
    output.mkdir(parents=True)
    dump(output / "prepared/dataset-19913.json", profile)
    for dataset_id in ("53995", "54001"):
        source = repository / ORIGINAL / f"prepared/dataset-{dataset_id}.json"
        destination = output / "prepared" / source.name
        destination.write_bytes(source.read_bytes())
    with (output / "age-bin-support.csv").open(
        "w", encoding="utf-8", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=SUPPORT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(support)
    dump(
        output / "input-manifest.json",
        {
            "schema_version": "abbo-interval-contained-pollen.v1",
            "source_sha256": SOURCE_HASHES,
            "config_sha256": sha(HERE / "config.json"),
            "source_site_metadata": source_metadata,
            "prepared_profile_sha256": {
                dataset: sha(output / "prepared" / f"dataset-{dataset}.json")
                for dataset in direct.DATASETS
            },
            "producer_sha256": sha(HERE / "replay.py"),
            "age_source": "LegacyAge 1.0 S5 reported 95% bounds, DOI 10.1594/PANGAEA.933132",
            "admitted_abbo_samples": sum(
                row["admission"] == "contained" for row in support
            ),
            "abbo_bins": {
                key: value["sample_count"] for key, value in profile["bins"].items()
            },
        },
    )
    return sha(output / "input-manifest.json")


def score(repository: Path, output: Path, *, verify: bool = False) -> None:
    """Reopen the sealed interval fit and compare it to a current point fit on the same support."""
    point_config_path = repository / ORIGINAL / "config.json"
    interval_config_path = HERE / "config.json"
    point_config = json.loads(point_config_path.read_bytes())
    interval_config = json.loads(interval_config_path.read_bytes())
    predictions = [
        Path("predictions") / f"site-{site['site_id']}.json"
        for site in interval_config["sites"].values()
    ]
    inputs = [Path("input-manifest.json"), Path("age-bin-support.csv")] + [
        Path("prepared") / f"dataset-{dataset}.json" for dataset in direct.DATASETS
    ]
    peers = ("scores.csv", "predictions-scored.csv", "summary.json")
    destination = output / "comparison.json"
    if not verify and (destination.exists() or destination.is_symlink()):
        raise ValueError("Swedish score output already exists; use verify to reopen it")
    for relative in (*inputs, *predictions):
        path = output / relative
        if path.resolve() != path or not path.is_file():
            raise ValueError(
                "Swedish interval preparation or prediction source is absent or not regular"
            )
    pinned = {name.as_posix(): sha(output / name) for name in (*inputs, *predictions)}
    historical = read_archived(repository)
    with TemporaryDirectory(dir=output, prefix=".comparison-") as temporary:
        stage = Path(temporary)
        fresh_interval = stage / "interval"
        prepare(repository, fresh_interval)
        if any(
            sha(fresh_interval / name) != pinned[name.as_posix()] for name in inputs
        ):
            raise ValueError(
                "Swedish interval preparation differs from the authorized source replay"
            )
        (fresh_interval / "predictions").mkdir()
        for path in predictions:
            (fresh_interval / path).write_bytes((output / path).read_bytes())
            if sha(fresh_interval / path) != pinned[path.as_posix()]:
                raise ValueError(
                    "Swedish interval prediction changed during qualification"
                )
        point = stage / "point"
        with redirect_stdout(StringIO()):
            point_manifest_sha256 = direct.prepare(
                repository / RAW.parent, point, point_config_path
            )
            if any(
                sha(point / "prepared" / f"dataset-{dataset}.json")
                != historical["point_score_inputs_sha256"][
                    f"prepared/dataset-{dataset}.json"
                ]
                for dataset in direct.DATASETS
            ):
                raise ValueError(
                    "Current Swedish point preparation differs from its fixed source population"
                )
            for dataset in direct.DATASETS:
                direct.predict(
                    dataset,
                    point,
                    point_config_path,
                    manifest_sha256=point_manifest_sha256,
                )
            direct.score(point, repository=repository)
            direct.score(
                fresh_interval,
                repository=repository,
                config_path=interval_config_path,
                pins=direct.ScoreInputPins(
                    pinned["input-manifest.json"],
                    {
                        dataset: pinned[f"prepared/dataset-{dataset}.json"]
                        for dataset in direct.DATASETS
                    },
                    {
                        dataset: pinned[f"predictions/site-{site['site_id']}.json"]
                        for dataset, site in interval_config["sites"].items()
                    },
                ),
            )
        point_epoch = read_epoch(point, point_config, CURRENT)
        interval_epoch = read_epoch(fresh_interval, interval_config, CURRENT)
        payload: dict[str, object] = {
            "schema_version": "abbo-interval-contained-paired-comparison.v2",
            "executed_scale_policy": CURRENT,
            "prior_exposure": "prior_exposed_development_not_confirmatory",
            "matched_bin_ids": sorted(interval_config["common_age_bin_ids"]),
            "current_point_config_sha256": sha(point_config_path),
            "current_interval_config_sha256": sha(interval_config_path),
            "current_point_manifest_sha256": sha(point / "input-manifest.json"),
            "current_interval_inputs_sha256": pinned,
            "current_point_score_inputs_sha256": point_epoch.hashes,
            "current_interval_score_inputs_sha256": interval_epoch.hashes,
            "interval_score_peers_sha256": {
                name: sha(fresh_interval / name) for name in peers
            },
            "methods": compare_epochs(
                point_epoch, interval_epoch, set(interval_config["common_age_bin_ids"])
            ),
            "historical": historical,
            "interpretation": "Prior-exposed direct-pollen sensitivity on the same support within each executed scale policy. S5 bounds select ABBO samples, with no joint chronology posterior or LRA claim.",
        }
        if {name: sha(output / name) for name in pinned} != pinned:
            raise ValueError(
                "Swedish interval inputs changed before comparison publication"
            )
        if verify:
            expected = (
                json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
            ).encode()
            if destination.read_bytes() != expected or any(
                sha(output / name) != sha(fresh_interval / name) for name in peers
            ):
                raise ValueError(
                    "Saved Swedish comparison or score peers differ from the reopened evidence"
                )
            return
        for name in peers:
            target = output / name
            if target.is_symlink() or (
                target.exists()
                and (not target.is_file() or sha(target) != sha(fresh_interval / name))
            ):
                raise ValueError(
                    "Existing Swedish score peer differs from the verified replay"
                )
        for name in peers:
            target = output / name
            if not target.exists():
                target.hardlink_to(fresh_interval / name)
        publish_json_outputs([(destination, payload)])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("prepare", "predict", "score", "verify"))
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--target-dataset-id", choices=("19913", "53995", "54001"))
    parser.add_argument("--expected-manifest-sha256")
    args = parser.parse_args()
    repository = args.repository.resolve()
    output = args.output.resolve()
    if args.stage == "prepare":
        print(prepare(repository, output))
    elif args.stage == "predict":
        if args.target_dataset_id is None or args.expected_manifest_sha256 is None:
            parser.error(
                "predict requires --target-dataset-id and --expected-manifest-sha256"
            )
        direct.predict(
            args.target_dataset_id,
            output,
            HERE / "config.json",
            manifest_sha256=args.expected_manifest_sha256,
        )
    else:
        score(repository, output, verify=args.stage == "verify")


if __name__ == "__main__":
    main()
