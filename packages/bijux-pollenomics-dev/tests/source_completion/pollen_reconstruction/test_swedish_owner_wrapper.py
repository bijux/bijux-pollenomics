"""Exercise physical-site custody through the Swedish source wrapper."""

import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import swedish_direct_pollen as producer
from bijux_pollenomics_dev.source_completion.pollen_reconstruction import (
    swedish_direct_pollen as outer,
)
from bijux_pollenomics_dev.source_completion.swedish_owner_roster import SCHEMA


def test_wrapper_withholds_all_site_datasets_and_rejects_overlap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    repository = tmp_path / "repository"
    raw = repository / outer.RAW
    raw.mkdir(parents=True)
    raw_part = raw / "part-001.json"
    family = repository / outer.FAMILY
    family.mkdir(parents=True)
    for path in (outer.ORIGINAL, *outer.ADMISSION_SOURCES):
        target = repository / path
        target.parent.mkdir(parents=True, exist_ok=True)
        source_root = Path(producer.__file__).parent
        shutil.copyfile(source_root / path.relative_to(outer.ORIGINAL.parent), target)
    (repository / "artifacts/control/producer-output").mkdir(parents=True)
    taxa = [f"T{index:02d}" for index in range(16)]
    identities = [
        ("101", "1", 60.0),
        ("102", "1", 60.0),
        ("103", "2", 58.0),
        ("104", "3", 57.0),
    ]
    sites: dict[str, Any] = {}
    records: dict[str, Any] = {}
    for dataset, site, latitude in identities:
        sites[dataset] = {
            "site_id": site,
            "label": "alias" if dataset == "102" else "shared label",
            "record_id": f"neotoma-dataset:{dataset}",
            "group_id": f"neotoma-site:{site}",
            "latitude": latitude,
            "longitude": 15.0,
            "source": {
                "collection_unit_id": dataset,
                "part": "part-001.json",
                "dataset_type": "pollen",
                "database": "European Pollen Database",
            },
        }
        samples = []
        for bin_id in range(13):
            datum = [
                {
                    "units": "NISP",
                    "element": "pollen",
                    "elementtype": "pollen",
                    "variablename": taxon,
                    "value": 1 + int(dataset) % 3,
                }
                for taxon in taxa
            ]
            if dataset == "101":
                datum.append(
                    {
                        "units": "NISP",
                        "element": "pollen",
                        "elementtype": "pollen",
                        "variablename": "excluded",
                        "value": 1,
                    }
                )
            samples.append(
                {
                    "sampleid": int(dataset) * 100 + bin_id,
                    "analysisunitid": int(dataset) * 1000 + bin_id,
                    "ages": [
                        {
                            "agetype": "Calibrated radiocarbon years BP",
                            "age": bin_id * 500 + 1,
                            "chronologyid": 1,
                            "chronologyname": "selected",
                        }
                    ],
                    "datum": datum,
                }
            )
        dataset_metadata = {
            "datasetid": int(dataset),
            "datasettype": "pollen",
            "database": "European Pollen Database",
            "doi": [],
            "datasetpi": [],
        }
        records[dataset] = {
            "site": {
                "siteid": int(site),
                "geography": json.dumps(
                    {
                        "type": "Point",
                        "coordinates": [15.0, latitude],
                        "crs": {"properties": {"name": "EPSG:4326"}},
                    }
                ),
                "dataset": dataset_metadata,
                "collectionunit": {
                    "collectionunitid": int(dataset),
                    "defaultchronology": 1,
                    "chronologies": [
                        {
                            "chronology": {
                                "chronologyid": 1,
                                "chronology": {
                                    "isdefault": True,
                                    "chronologyname": "selected",
                                    "modelagetype": "Calibrated radiocarbon years BP",
                                },
                            }
                        }
                    ],
                    "dataset": {**dataset_metadata, "samples": samples},
                },
            },
        }
    raw_part.write_text(json.dumps({"rows": list(records.values())}))
    config = {
        "owner_roster_schema": SCHEMA,
        "sites": sites,
        "closed_taxa": taxa,
        "common_age_bin_ids": list(range(13)),
        "fixed_clr_rbf": {
            "distance_scale": "median positive pairwise training distance",
            "ridge_penalty": 0.01,
            "training_zero_handling": "add 0.5 to each declared training taxon only",
        },
    }
    (family / "config.json").write_text(json.dumps(config))
    observed: list[tuple[str, tuple[str, ...]]] = []

    def run_stage(
        repo: Path,
        stage: Path,
        command: str,
        target: str | None = None,
        manifest_sha256: str | None = None,
    ) -> None:
        if command == "prepare":
            producer.prepare(
                repo / outer.RAW, stage, repo / outer.FAMILY / "config.json"
            )
        elif command == "predict":
            assert target is not None and manifest_sha256 is not None
            withheld = tuple(
                dataset
                for dataset, spec in sites.items()
                if spec["site_id"] == sites[target]["site_id"]
            )
            assert all(
                not (stage / "prepared" / f"dataset-{dataset}.json").exists()
                for dataset in withheld
            )
            observed.append((target, withheld))
            producer.predict(
                target,
                stage,
                repo / outer.FAMILY / "config.json",
                manifest_sha256=manifest_sha256,
            )
        else:
            assert manifest_sha256 is not None
            producer.score(stage, repository=repo, manifest_sha256=manifest_sha256)

    monkeypatch.setattr(outer, "_run", run_stage)
    destination = repository / "artifacts/control/producer-output/source-products"
    outer.run(repository, destination)
    summary = json.loads((destination / "summary.json").read_bytes())
    assert ("101", ("101", "102")) in observed
    assert ("102", ("101", "102")) in observed
    assert summary["training_mean"]["physical_sites"] == 3
    assert summary["training_mean"]["site_bins"] == 39
    assert summary["training_mean"]["per_site"]["1"]["scored_dataset_bins"] == 26
    first = records["101"]["site"]["collectionunit"]["dataset"]["samples"][0]
    second = records["102"]["site"]["collectionunit"]["dataset"]["samples"][0]
    for field in ("sampleid", "analysisunitid"):
        original = second[field]
        second[field] = first[field]
        raw_part.write_text(json.dumps({"rows": list(records.values())}))
        with pytest.raises(
            ValueError, match="Swedish native sample or analysis-unit identity repeats"
        ):
            producer.prepare(
                raw, tmp_path / f"repeated-{field}", family / "config.json"
            )
        second[field] = original
