"""Exercise AADR report decisions through the source and country producers."""

from __future__ import annotations

import csv
from hashlib import md5, sha256
import importlib.util
import io
import json
from pathlib import Path
import shutil

import pytest

from bijux_pollenomics.collection.sources.aadr.materialization.accountability import (
    materialize_aadr_source_accountability,
)
from bijux_pollenomics.reporting import load_country_samples
from bijux_pollenomics.reporting.rendering.record_exports import write_samples_csv

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location(
    "aadr_nordic_entities_replay", HERE / "replay.py"
)
assert SPEC is not None and SPEC.loader is not None
replay = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(replay)

HEADER = "\t".join(
    (
        "Genetic ID",
        "Master ID",
        "Group ID",
        "Locality",
        "Political Entity",
        "Publication abbreviation",
        "Data type",
        "Molecular Sex",
        "Method for Determining Date",
        "Date mean in BP",
        "Date standard deviation in BP",
        "Full Date",
        "Latitude",
        "Longitude",
        "Source note",
    )
)


def _release(root: Path, pair: tuple[tuple[str, str, str, str], ...]) -> Path:
    version = root / "data/aadr/v66"
    panels = (("ho", "v66.HO.aadr.PUB.anno"), ("1240k", "v66.1240K.aadr.PUB.anno"))
    entries = []
    for index, ((panel, filename), (lat, lon, mean, sd)) in enumerate(
        zip(panels, pair, strict=True), 1
    ):
        row = (
            "ID-SE",
            "ID-SE",
            "Sweden_Group",
            "Uppsala",
            "Sweden",
            "fixture",
            "fixture",
            "U",
            "Direct",
            mean,
            sd,
            "110-90 BP" if mean and mean != "bad" else "",
            lat,
            lon,
            f"{panel}\nsecond line",
        )
        buffer = io.StringIO(newline="")
        writer = csv.writer(buffer, delimiter="\t", lineterminator="\n")
        writer.writerow(HEADER.split("\t"))
        writer.writerow(
            (
                "ID-FR",
                "ID-FR",
                "France_Group",
                "Paris",
                "France",
                "fixture",
                "fixture",
                "U",
                "Direct",
                "200",
                "10",
                "210-190 BP",
                "48",
                "2",
                "preceding\nrecord",
            )
        )
        writer.writerow(row)
        payload = buffer.getvalue().encode()
        path = version / panel / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(payload)
        entries.append(
            {
                "dataset_name": panel,
                "filename": filename,
                "file_id": index,
                "md5": md5(payload, usedforsecurity=False).hexdigest(),
                "filesize": len(payload),
            }
        )
    manifest = {
        "source": "AADR",
        "requested_version": "v66",
        "downloaded_files": [
            f"{item['dataset_name']}/{item['filename']}" for item in entries
        ],
        "anno_files": entries,
    }
    (version / "release_manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n"
    )
    materialize_aadr_source_accountability(root / "data", "v66")
    return version


def _country_products(root: Path, version: Path) -> None:
    for country in replay.COUNTRIES.values():
        rows, _ = load_country_samples(version, country)
        directory = root / "docs/report/countries" / country.lower()
        directory.mkdir(parents=True)
        write_samples_csv(directory / f"{country.lower()}_aadr_v66_samples.csv", rows)
        (directory / f"{country.lower()}_aadr_v66_summary.json").write_text(
            json.dumps({"country": country, "total_unique_samples": len(rows)})
        )


@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    ("pair", "expected_status", "expected_reason"),
    [
        (
            (("59", "18", "100", "10"), ("59.0", "18.0000", "100.0", "10.00")),
            "review_required",
            "method_specific_policy_required",
        ),
        (
            (("59", "18", "100", "10"), ("", "", "", "")),
            "review_required",
            "method_specific_policy_required",
        ),
        (
            (("59", "18", "100", "10"), ("59", "18", "101", "10")),
            "conflict",
            "conflict",
        ),
        (
            (("59", "18", "100", "10"), ("59", "18", "100.000000000000000001", "10")),
            "conflict",
            "conflict",
        ),
        (
            (("59", "18", "bad", ""), ("59", "18", "", "")),
            "refused",
            "invalid_numeric_evidence",
        ),
    ],
)
def test_full_release_preserves_semantic_decisions(
    tmp_path: Path,
    pair: tuple[tuple[str, str, str, str], ...],
    expected_status: str,
    expected_reason: str,
    reverse: bool,
) -> None:
    root = tmp_path / "fixture"
    version = _release(root, pair[::-1] if reverse else pair)
    _country_products(root, version)
    # The spatial mode reads the same maintained boundary source as production.
    repository = HERE.parents[2]
    shutil.copytree(repository / "data/boundaries", root / "data/boundaries")
    for spatial in (False, True):
        output = tmp_path / f"out-{spatial}"
        replay.run(root, output, country_support=spatial)
        with (output / "decisions.csv").open(newline="", encoding="utf-8") as stream:
            rows = list(csv.DictReader(stream))
        assert len(rows) == 1
        row = rows[0]
        assert row["coordinate_status"] == "admitted"
        assert row["chronology_status"] == expected_status
        assert row["chronology_reason"] == expected_reason
        assert set(row["source_rows"].split(";")) == {"1240k:2", "ho:2"}
        report = json.loads((output / "report.json").read_bytes())
        assert report["map_admitted"] is False
        assert report["scientifically_admitted"] is False
        sources = {item["path"]: item for item in report["source_inputs"]}
        manifest_path = "data/aadr/v66/release_manifest.json"
        manifest_bytes = (root / manifest_path).read_bytes()
        assert sha256(manifest_bytes).hexdigest() == sources[manifest_path]["sha256"]
        manifest = json.loads(manifest_bytes)
        by_dataset = {item["dataset_name"]: item for item in manifest["anno_files"]}
        assert len(by_dataset) == len(manifest["anno_files"])
        expected = pair[::-1] if reverse else pair
        for reference in row["source_rows"].split(";"):
            dataset, ordinal_text = reference.split(":")
            item = by_dataset[dataset]
            path = f"data/aadr/v66/{dataset}/{item['filename']}"
            content = (root / path).read_bytes()
            assert len(content) == sources[path]["bytes"]
            assert sha256(content).hexdigest() == sources[path]["sha256"]
            with (root / path).open(newline="", encoding="utf-8") as stream:
                reader = csv.DictReader(stream, delimiter="\t")
                raw_rows = list(reader)
                # Both records contain quoted newlines, so the ordinal is not a line number.
                assert reader.line_num == 5
            raw = raw_rows[int(ordinal_text) - 1]
            lat, lon, mean, sd = expected[0 if dataset == "ho" else 1]
            assert raw == dict(
                zip(
                    HEADER.split("\t"),
                    (
                        "ID-SE",
                        "ID-SE",
                        "Sweden_Group",
                        "Uppsala",
                        "Sweden",
                        "fixture",
                        "fixture",
                        "U",
                        "Direct",
                        mean,
                        sd,
                        "110-90 BP" if mean and mean != "bad" else "",
                        lat,
                        lon,
                        f"{dataset}\nsecond line",
                    ),
                    strict=True,
                )
            )
        if spatial:
            assert row["coordinate_groups"] in {"1", "2"}
            assert row["coordinate_reconciliation_status"] in {"exact", "complementary"}


@pytest.mark.parametrize("reverse", [False, True])
def test_distinct_decimal_coordinates_still_refuse_upstream(
    tmp_path: Path, reverse: bool
) -> None:
    pair = (
        ("59", "18", "100", "10"),
        ("59.00000000000000000000001", "18", "100", "10"),
    )
    version = _release(tmp_path, pair[::-1] if reverse else pair)
    with pytest.raises(ValueError, match="conflicting coordinates"):
        load_country_samples(version, "Sweden")


def test_duplicate_dataset_names_refuse_ambiguous_source_references(
    tmp_path: Path,
) -> None:
    version = _release(tmp_path, (("59", "18", "100", "10"), ("59", "18", "100", "10")))
    manifest_path = version / "release_manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    original = next(
        item for item in manifest["anno_files"] if item["dataset_name"] == "ho"
    )
    extra = dict(original, filename="extra.anno", file_id=3)
    shutil.copyfile(
        version / "ho" / original["filename"], version / "ho" / extra["filename"]
    )
    manifest["anno_files"].append(extra)
    manifest["downloaded_files"].append("ho/extra.anno")
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    materialize_aadr_source_accountability(tmp_path / "data", "v66")
    with pytest.raises(ValueError, match="unique unambiguous dataset names"):
        replay.run(tmp_path, tmp_path / "result")
    assert not (tmp_path / "result").exists()


@pytest.mark.parametrize("dataset", ["ho:extra", "ho;extra"])
def test_delimiter_in_dataset_name_refuses_ambiguous_references(
    tmp_path: Path, dataset: str
) -> None:
    version = _release(tmp_path, (("59", "18", "100", "10"), ("59", "18", "100", "10")))
    manifest_path = version / "release_manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    entry = next(
        item for item in manifest["anno_files"] if item["dataset_name"] == "ho"
    )
    (version / "ho").rename(version / dataset)
    manifest["downloaded_files"] = [
        item.replace("ho/", f"{dataset}/", 1) if item.startswith("ho/") else item
        for item in manifest["downloaded_files"]
    ]
    entry["dataset_name"] = dataset
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    materialize_aadr_source_accountability(tmp_path / "data", "v66")
    with pytest.raises(ValueError, match="unique unambiguous dataset names"):
        replay.run(tmp_path, tmp_path / "result")
    assert not (tmp_path / "result").exists()
