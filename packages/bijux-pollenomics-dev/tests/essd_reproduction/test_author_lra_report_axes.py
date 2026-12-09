"""Author report requires the complete paired ring axis in every table."""

import pytest

from bijux_pollenomics_dev.essd_reproduction.author_lra_report import (
    _require_matching_ring_counts,
)


@pytest.mark.parametrize(
    ("kreg", "kloc", "cover"),
    [(1, 2, 2), (3, 2, 2), (2, 1, 2), (2, 3, 2), (2, 2, 1), (2, 2, 3)],
)
def test_author_ring_counts_refuse_each_mismatch(
    kreg: int, kloc: int, cover: int
) -> None:
    with pytest.raises(ValueError, match="numerical axes"):
        _require_matching_ring_counts(kreg, kloc, cover)


def test_author_ring_counts_accept_aligned_tables() -> None:
    _require_matching_ring_counts(2, 2, 2)


def _synthetic_request(root: object) -> dict[str, object]:
    import hashlib
    import math
    from pathlib import Path

    directory = Path(str(root))
    evidence = []
    for role in (
        "raw_snapshot",
        "chronology",
        "geometry",
        "taxa",
        "parameters",
        "dependency_lock",
        "decision",
    ):
        data = f"synthetic test evidence for {role}\n".encode()
        (directory / f"{role}.txt").write_bytes(data)
        evidence.append(
            {
                "evidence_id": role,
                "role": role,
                "path": f"{role}.txt",
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        )
    taxa = [f"T{i:02d}" for i in range(31)]
    sample = {
        "sample_id": "regional",
        "site_id": "regional",
        "raw_evidence_id": "raw_snapshot",
        "chronology_evidence_id": "chronology",
        "bin_id": "bin",
        "age_type": "calendar_bp",
        "age_support_bp": [[5400, 5600]],
        "coordinate": 1,
        "counts": [1] * 31,
    }
    basin: dict[str, object] = {
        "site_type": "lake",
        "diameter_m": 300,
        "geometry_evidence_id": "geometry",
    }
    rings = [
        {
            "inner_m": inner,
            "outer_m": outer,
            "mean_m": (inner + outer) / 2,
            "ring_area_m2": math.pi * (outer**2 - inner**2),
            "terrestrial_area_m2": math.pi * (outer**2 - inner**2),
            "geometry_evidence_id": "geometry",
        }
        for inner, outer in ((20, 200), (200, 400))
    ]
    return {
        "schema_version": "lra-request.v1",
        "purpose": "exploratory",
        "data_kind": "synthetic",
        "method_profile": "disqover-0.9.14-source-compatible",
        "operation": "lra",
        "pollen_unit": "count",
        "taxa": taxa,
        "regional": {"samples": [sample], "basin": basin},
        "local": {
            "samples": [
                {
                    **sample,
                    "sample_id": "local",
                    "site_id": "local",
                    "counts": [0] + [1] * 30,
                }
            ],
            "basin": {
                "site_type": "lake",
                "diameter_m": 20,
                "geometry_evidence_id": "geometry",
            },
        },
        "rings": rings,
        "parameters": [
            {"taxon": t, "fallspeed_m_s": 0.024, "ppe": 4, "ppe_sd": 0} for t in taxa
        ],
        "configuration": {
            "seed": 7,
            "reveals": {"iterations": 2, "stochastic": False},
            "love": {
                "method": "analytical",
                "max_ring": 2,
                "repeats": 2,
                "stochastic": False,
                "analytical_cover_policy": "source-raw",
            },
        },
        "evidence": evidence,
        "temporal_matching": {
            "rule": "declared_bin_stationarity",
            "decision_evidence_id": "decision",
            "bins": [{"bin_id": "bin", "younger_bp": 5400, "older_bp": 5600}],
        },
        "versions": dict.fromkeys(
            ("taxonomy", "parameters", "geometry", "chronology", "binning"),
            "synthetic-v1",
        ),
        "uncertainty_omissions": [
            "chronology",
            "basin_geometry",
            "parameter_domain",
            "spatial_model",
            "ppe_covariance",
        ],
        "exclusions": [],
    }


def _digest(raw: bytes) -> str:
    import hashlib

    return hashlib.sha256(raw).hexdigest()


def _canonical(value: object) -> bytes:
    import json

    return (
        json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode()


@pytest.mark.parametrize("mode", ["both_extra", "kloc_short", "aligned"])
def test_actual_report_validates_self_consistent_product_ring_axes(
    tmp_path: object, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    import json
    from pathlib import Path
    import shutil

    from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
    from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
    from bijux_pollenomics_dev.essd_reproduction import author_lra_report

    root = Path(str(tmp_path))
    request = _synthetic_request(root)
    cache = root / "cache"
    cache.mkdir()
    product = run_lra_request(request, input_root=root, destination=cache / "product")
    directory = product.directory
    names = (
        ("aux_Kloc.csv", "aux_Kreg.csv")
        if mode == "both_extra"
        else ("aux_Kloc.csv",)
        if mode == "kloc_short"
        else ()
    )
    for name in names:
        path = directory / "numerical/local_love" / name
        lines = path.read_text().splitlines()
        lines = lines + [lines[-1]] if mode == "both_extra" else lines[:-1]
        path.write_text("\n".join(lines) + "\n")
    for checksum in (
        directory / "numerical/local_love/checksums.json",
        directory / "numerical/checksums.json",
    ):
        entries = json.loads(checksum.read_text())
        for name in names:
            content = (directory / "numerical/local_love" / name).read_bytes()
            key = name if checksum.parent.name == "local_love" else "local_love/" + name
            entries[key] = {"sha256": _digest(content), "bytes": len(content)}
        checksum.write_text(json.dumps(entries, indent=2) + "\n")
    manifest_path = directory / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    files = {
        path.relative_to(directory).as_posix(): _digest(path.read_bytes())
        for path in directory.rglob("*")
        if path.is_file() and path != manifest_path
    }
    manifest["files"] = files
    manifest["scientific_identity"]["numerical_files"] = {
        key.removeprefix("numerical/"): value
        for key, value in files.items()
        if key.startswith("numerical/")
        and Path(key).name
        not in {"run_manifest.json", "checksums.json", "sha256_manifest.json"}
    }
    manifest["scientific_content_sha256"] = _digest(
        _canonical(manifest["scientific_identity"])
    )
    manifest_bytes = _canonical(manifest)
    manifest_path.write_bytes(manifest_bytes)
    manifest_sha = _digest(manifest_bytes)
    read_lra_product(directory, expected_manifest_sha256=manifest_sha)
    products = [(directory, manifest_sha)]
    if mode == "aligned":
        for index in range(1, 27):
            other = cache / f"product-{index}"
            shutil.copytree(directory, other)
            variant = dict(manifest)
            variant["synthetic_fixture_index"] = index
            encoded = _canonical(variant)
            (other / "manifest.json").write_bytes(encoded)
            variant_sha = _digest(encoded)
            read_lra_product(other, expected_manifest_sha256=variant_sha)
            products.append((other, variant_sha))
    inputs, predictions = root / "inputs", root / "predictions"
    inputs.mkdir()
    predictions.mkdir()
    (inputs / "experiment.json").write_text("{}")
    (inputs / "source-report.json").write_text(
        json.dumps(
            {
                "schema_version": "author-lra-development-inputs.v1",
                "experiment_sha256": _digest(b"{}"),
                "eligible_sites": list(range(15)),
                "source_manifest_sha256": "synthetic",
                "zero_count_sites": [],
                "total_count": 0,
                "age_support_bp": [0, 1],
                "ring_geometry": {},
            }
        )
    )
    (predictions / "manifest.json").write_text("{}")
    (predictions / "failures.json").write_text("[]")
    for i in range(195):
        item_dir, item_sha = products[i % len(products)]
        receipt = predictions / "batches" / "fold-0" / "items" / str(i) / "receipt.json"
        receipt.parent.mkdir(parents=True)
        receipt.write_text(
            json.dumps(
                {
                    "item_status": "completed",
                    "item_id": str(i),
                    "product": {
                        "directory": str(item_dir),
                        "manifest_sha256": item_sha,
                    },
                    "cache_hit": False,
                }
            )
        )
    # The prediction envelope is unrelated to the numerical table reader under test.
    monkeypatch.setattr(
        author_lra_report,
        "read_withheld_predictions",
        lambda *_args, **_kwargs: (
            None,
            {
                "scientific_payload": {
                    "requested_folds": 15,
                    "requested_predictions": 45,
                    "generated_predictions": 0,
                },
                "scientific_content_sha256": "synthetic",
            },
            list(range(15)),
            [],
            list(range(3)),
        ),
    )
    if mode == "aligned":
        output = author_lra_report.summarize_author_lra(
            inputs, predictions, cache, root / "report"
        )
        summary = json.loads((output / "report.json").read_text())
        assert summary["unique_numerical_products"] == 27
        assert summary["local_cover_ring_rows"] == 54
    else:
        with pytest.raises(ValueError, match="numerical axes"):
            author_lra_report.summarize_author_lra(
                inputs, predictions, cache, root / "report"
            )
        assert not (root / "report").exists()
