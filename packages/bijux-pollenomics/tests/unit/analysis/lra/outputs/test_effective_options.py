"""Exercise effective LOVE options through real publication and readback."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.outputs.reading import _inventory, read_lra_product

from ..support import request_fixture


def _reseal(root: Path) -> None:
    """Re-identify edited bytes so reader tests exercise semantics, not stale pins."""
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    inventory = _inventory(root)
    identity = manifest["scientific_identity"]
    identity["numerical_files"] = {
        key.removeprefix("numerical/"): value
        for key, value in inventory.items()
        if key.startswith("numerical/")
        and Path(key).name
        not in {"run_manifest.json", "checksums.json", "sha256_manifest.json"}
    }
    encoded = (
        json.dumps(identity, sort_keys=True, separators=(",", ":"), allow_nan=False)
        + "\n"
    ).encode()
    manifest["scientific_content_sha256"] = hashlib.sha256(encoded).hexdigest()
    manifest["files"] = inventory
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")


def test_missing_cover_policy_cannot_admit_adjusted_signed_output(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["local"]["samples"][0]["counts"] = [0, 100]
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    read_lra_product(root, expected_manifest_sha256=product.manifest_sha256)
    contract_path = root / "numerical/result_contract.json"
    contract = json.loads(contract_path.read_bytes())
    del contract["analytical_cover_policy"]
    contract_path.write_text(json.dumps(contract) + "\n")
    cover_path = root / "numerical/cover_mean.csv"
    with cover_path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][1:] = ["-0.25", "1.25"]
    with cover_path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    _reseal(root)
    with pytest.raises(LRARefusal, match="policy"):
        read_lra_product(root)


def test_integral_float_ring_limit_has_consistent_execution_and_readback(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["max_ring"] = 1.0
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )


def test_changed_regional_kernel_does_not_pass_saved_product_reader(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "lra")
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    path = product.directory / "numerical/regional_reveals/reconstruction.csv"
    with path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][0] = "unrelated-kernel"
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    _reseal(product.directory)
    with pytest.raises(LRARefusal, match="weight|kernel"):
        read_lra_product(product.directory)


def test_padded_method_is_normalized_before_output_contract(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["method"] = " Analytical "
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )


@pytest.mark.parametrize("profile", ["source-compatible-v1", "unrounded-v1"])
def test_optimized_profiles_keep_executed_options_in_saved_witness(
    tmp_path: Path, profile: str
) -> None:
    from unittest.mock import patch

    from bijux_pollenomics.analysis.lra.engine.discovery import EngineBinding
    from bijux_pollenomics.analysis.lra.execution import service
    from bijux_pollenomics_lra import api

    from ..execution.test_optimized_output_precision import _request

    payload = _request(tmp_path)
    payload["configuration"]["love"]["optimized_output_policy"] = profile
    binding = EngineBinding("bijux-pollenomics-lra", "0", "python-numpy-scipy", api)
    with patch.object(service, "load_engine", return_value=binding):
        product = run_lra_request(
            payload, input_root=tmp_path, destination=tmp_path / "product"
        )
    verified = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    contract_path = product.directory / "numerical/result_contract.json"
    contract = json.loads(contract_path.read_bytes())
    assert contract["effective_options"] == {
        "schema_version": "love-effective-options.v1",
        "method": "optimized",
        "max_ring": 1,
        "distance_weighting": "lsm unstable",
        "analytical_cover_policy": None,
        "optimized_output_policy": profile,
    }
    assert (
        verified.manifest()["scientific_identity"]["engine_scientific_manifest"][
            "parameters"
        ]["optimized_output_policy"]
        == profile
    )
    del contract["optimized_output_policy"]
    contract_path.write_text(json.dumps(contract) + "\n")
    _reseal(product.directory)
    with pytest.raises(LRARefusal, match="policy"):
        read_lra_product(product.directory)


def test_witness_and_engine_manifest_cannot_be_downgraded_or_changed(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    contract_path = root / "numerical/result_contract.json"
    original = json.loads(contract_path.read_bytes())
    witness = original["effective_options"]
    assert witness == {
        "schema_version": "love-effective-options.v1",
        "method": "analytical",
        "max_ring": 1,
        "distance_weighting": "lsm unstable",
        "analytical_cover_policy": "clip-and-renormalize",
        "optimized_output_policy": None,
    }
    for key, value in (
        ("method", "optimized"),
        ("max_ring", True),
        ("distance_weighting", "gpm neutral"),
        ("analytical_cover_policy", "source-raw"),
    ):
        changed = json.loads(json.dumps(original))
        changed["effective_options"][key] = value
        contract_path.write_text(json.dumps(changed) + "\n")
        _reseal(root)
        with pytest.raises(LRARefusal, match="effective options"):
            read_lra_product(root)
    contract_path.write_text(json.dumps(original) + "\n")
    run_path = root / "numerical/run_manifest.json"
    run = json.loads(run_path.read_bytes())
    del run["parameters"]["effective_options_contract"]
    run_path.write_text(json.dumps(run) + "\n")
    downgraded = json.loads(json.dumps(original))
    downgraded["schema_version"] = "1.0.0"
    del downgraded["effective_options"]
    contract_path.write_text(json.dumps(downgraded) + "\n")
    _reseal(root)
    with pytest.raises(LRARefusal, match="run identity"):
        read_lra_product(root)


def test_retained_conditioned_draws_bind_reported_mean(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["retain_samples"] = True
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    result = read_lra_product(
        product.directory,
        expected_manifest_sha256=product.manifest_sha256,
        require_consistent_love_draw_means=True,
    )
    assessment = result.love_draw_mean_assessments[0]
    assert assessment.path == "numerical"
    assert assessment.status == "consistent_retained_draw_means"
    assert assessment.populations[0][:4] == ("ring_1", 2, 2, 0)
    assert assessment.populations[0].mean_absolute_error_bound is not None
    path = product.directory / "numerical/cover_mean.csv"
    with path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][1:] = ["0.123", "0.877"]
    with path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    _reseal(product.directory)
    with pytest.raises(LRARefusal, match="mean"):
        read_lra_product(product.directory)


def test_no_retained_draws_is_explicitly_unverified_and_strictly_refused(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    result = read_lra_product(
        product.directory, expected_manifest_sha256=product.manifest_sha256
    )
    assert result.love_draw_mean_assessments == (
        ("numerical", "unverified_draws_unavailable", ()),
    )
    with pytest.raises(LRARefusal, match="unavailable"):
        read_lra_product(product.directory, require_consistent_love_draw_means=True)
    path = product.directory / "numerical/cover_mean.csv"
    path.write_text("index,Alnus,Betula\n100.0,0.123,0.877\n")
    _reseal(product.directory)
    changed = read_lra_product(product.directory)
    assert changed.love_draw_mean_assessments == (
        ("numerical", "unverified_draws_unavailable", ()),
    )
    with pytest.raises(LRARefusal, match="unavailable"):
        read_lra_product(product.directory, require_consistent_love_draw_means=True)


def test_consumer_conditions_each_draw_before_mean(tmp_path: Path) -> None:
    import numpy as np

    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["retain_samples"] = True
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    archive = root / "numerical/monte_carlo_samples.npz"
    with np.load(archive, allow_pickle=False) as saved:
        entries = {name: saved[name].copy() for name in saved.files}
    entries["raw_cover"] = np.array([[[2.0, 0.0]], [[0.0, 1.0]]])
    entries["cover"] = np.array([[[1.0, 0.0]], [[0.0, 1.0]]])
    np.savez_compressed(archive, **entries)
    mean = root / "numerical/cover_mean.csv"
    mean.write_text("index,Alnus,Betula\n100.0,0.5,0.5\n")
    _reseal(root)
    result = read_lra_product(root, require_consistent_love_draw_means=True)
    assert result.love_draw_mean_assessments[0].populations[0][:4] == (
        "ring_1",
        2,
        2,
        0,
    )
    mean.write_text("index,Alnus,Betula\n100.0,0.6666666666666666,0.3333333333333333\n")
    _reseal(root)
    with pytest.raises(LRARefusal, match="mean"):
        read_lra_product(root)


def test_no_surviving_positive_draw_is_refused(tmp_path: Path) -> None:
    import numpy as np

    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["retain_samples"] = True
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    archive = root / "numerical/monte_carlo_samples.npz"
    with np.load(archive, allow_pickle=False) as saved:
        entries = {name: saved[name].copy() for name in saved.files}
    entries["raw_cover"] = np.array([[[-1.0, 0.0]], [[-2.0, 0.0]]])
    entries["cover"] = np.full((2, 1, 2), np.nan)
    np.savez_compressed(archive, **entries)
    (root / "numerical/aux_cover_draw_status.csv").write_text(
        "draw,ring_1\n0,zero_positive_mass\n1,zero_positive_mass\n"
    )
    (root / "numerical/aux_cover_draw_accounting.csv").write_text(
        "index,ring,radius_m,supported,attempted,valid,zero_positive_mass,nonfinite,failed\n0,ring_1,100.0,True,2,0,2,0,2\n"
    )
    _reseal(root)
    with pytest.raises(LRARefusal, match="no surviving positive"):
        read_lra_product(root)
    (root / "numerical/cover_mean.csv").write_text("index,Alnus,Betula\n100.0,,\n")
    _reseal(root)
    result = read_lra_product(root)
    assert result.love_draw_mean_assessments == (
        ("numerical", "unverified_no_surviving_draws", (("ring_1", 2, 0, 2, None),)),
    )
    with pytest.raises(LRARefusal, match="unavailable"):
        read_lra_product(root, require_consistent_love_draw_means=True)


def test_signed_raw_legacy_output_is_readable_but_not_draw_verified(
    tmp_path: Path,
) -> None:
    payload = request_fixture(tmp_path, "love")
    payload["local"]["samples"][0]["counts"] = [0, 100]
    payload["configuration"]["love"].update(
        analytical_cover_policy="source-raw", retain_samples=True
    )
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    run_path = root / "numerical/run_manifest.json"
    run = json.loads(run_path.read_bytes())
    del run["parameters"]["effective_options_contract"]
    run_path.write_text(json.dumps(run) + "\n")
    scientific = dict(run)
    del scientific["generated_at_utc"]
    (root / "scientific_manifest.json").write_text(json.dumps(scientific) + "\n")
    contract_path = root / "numerical/result_contract.json"
    contract = json.loads(contract_path.read_bytes())
    contract["schema_version"] = "1.0.0"
    del contract["effective_options"]
    contract_path.write_text(json.dumps(contract) + "\n")
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["scientific_identity"]["engine_scientific_manifest"] = scientific
    manifest_path.write_text(json.dumps(manifest) + "\n")
    _reseal(root)
    result = read_lra_product(root)
    assert result.love_draw_mean_assessments == (
        ("numerical", "unverified_profile_not_supported", ()),
    )
    with pytest.raises(LRARefusal, match="unavailable"):
        read_lra_product(product.directory, require_consistent_love_draw_means=True)


def test_mixed_survivor_population_retains_failed_draw_accounting(
    tmp_path: Path,
) -> None:
    import numpy as np

    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["retain_samples"] = True
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    archive = root / "numerical/monte_carlo_samples.npz"
    with np.load(archive, allow_pickle=False) as saved:
        entries = {name: saved[name].copy() for name in saved.files}
    entries["raw_cover"] = np.array([[[2.0, -1.0]], [[-2.0, 0.0]]])
    entries["cover"] = np.array([[[1.0, 0.0]], [[np.nan, np.nan]]])
    np.savez_compressed(archive, **entries)
    (root / "numerical/cover_mean.csv").write_text(
        "index,Alnus,Betula\n100.0,1.0,0.0\n"
    )
    (root / "numerical/aux_cover_draw_status.csv").write_text(
        "draw,ring_1\n0,valid\n1,zero_positive_mass\n"
    )
    account = root / "numerical/aux_cover_draw_accounting.csv"
    account.write_text(
        "index,ring,radius_m,supported,attempted,valid,zero_positive_mass,nonfinite,failed\n0,ring_1,100.0,True,2,1,1,0,1\n"
    )
    _reseal(root)
    result = read_lra_product(root, require_consistent_love_draw_means=True)
    assert result.love_draw_mean_assessments[0].populations[0][:4] == (
        "ring_1",
        2,
        1,
        1,
    )
    account.write_text(account.read_text().replace(",2,1,1,0,1", ",2,2,0,0,0"))
    _reseal(root)
    with pytest.raises(LRARefusal, match="accounting"):
        read_lra_product(root)


@pytest.mark.parametrize(
    ("limit_name", "expected_status"),
    [
        ("_MAX_DRAW_BYTES", "unverified_draw_resource_limit"),
        ("_MAX_DRAW_CELLS", "unverified_draw_work_limit"),
    ],
)
def test_draw_resource_limit_is_explicit_and_strictly_refused(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    limit_name: str,
    expected_status: str,
) -> None:
    from bijux_pollenomics.analysis.lra.outputs import love_draws

    payload = request_fixture(tmp_path, "love")
    payload["configuration"]["love"]["retain_samples"] = True
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    monkeypatch.setattr(love_draws, limit_name, 1)
    result = read_lra_product(product.directory)
    assert result.love_draw_mean_assessments == (("numerical", expected_status, ()),)
    with pytest.raises(LRARefusal, match="unavailable"):
        read_lra_product(product.directory, require_consistent_love_draw_means=True)


def test_series_reader_classifies_malformed_run_identity_map(tmp_path: Path) -> None:
    payload = request_fixture(tmp_path, "series")
    product = run_lra_request(
        payload, input_root=tmp_path, destination=tmp_path / "product"
    )
    root = product.directory
    scientific_path = root / "scientific_manifest.json"
    scientific = json.loads(scientific_path.read_bytes())
    scientific["parameters"]["run_manifest_sha256"] = []
    scientific_path.write_text(json.dumps(scientific) + "\n")
    manifest_path = root / "manifest.json"
    manifest = json.loads(manifest_path.read_bytes())
    manifest["scientific_identity"]["engine_scientific_manifest"] = scientific
    manifest_path.write_text(json.dumps(manifest) + "\n")
    _reseal(root)
    with pytest.raises(LRARefusal, match="series manifest"):
        read_lra_product(root)


def test_large_draw_population_uses_derived_binary64_mean_bound(tmp_path: Path) -> None:
    import numpy as np

    from bijux_pollenomics.analysis.lra.outputs.love_draws import assess_love_draw_means
    from bijux_pollenomics_lra.reconstruction.inputs import _summary_frames

    repeats = 100_000
    raw = np.broadcast_to(np.array([0.35, 0.65]), (repeats, 1, 2)).copy()
    np.savez_compressed(tmp_path / "monte_carlo_samples.npz", raw_cover=raw, cover=raw)
    (tmp_path / "aux_cover_draw_status.csv").write_text(
        "draw,ring_1\n" + "".join(f"{i},valid\n" for i in range(repeats))
    )
    (tmp_path / "aux_cover_draw_accounting.csv").write_text(
        "index,ring,radius_m,supported,attempted,valid,zero_positive_mass,nonfinite,failed\n"
        f"0,ring_1,100.0,True,{repeats},{repeats},0,0,0\n"
    )
    summary = _summary_frames(raw, np.array([100.0]), ["Alnus", "Betula"])["mean"]
    summary.to_csv(tmp_path / "cover_mean.csv", index_label="index")
    payload = {
        "taxa": ["Alnus", "Betula"],
        "rings": [{"mean_m": 100.0, "inner_m": 20.0}],
        "local": {"basin": {"diameter_m": 20.0}},
        "configuration": {"love": {"repeats": repeats, "max_ring": 1}},
    }
    contract = {
        "method": "analytical",
        "analytical_cover_policy": "clip-and-renormalize",
    }
    status, populations = assess_love_draw_means(tmp_path, payload, contract)
    assert status == "consistent_retained_draw_means"
    assert populations[0].valid == repeats
    assert populations[0].mean_absolute_error_bound is not None
    assert populations[0].mean_absolute_error_bound > 0
    mean_path = tmp_path / "cover_mean.csv"
    with mean_path.open(newline="") as stream:
        rows = list(csv.reader(stream))
    rows[1][2] = str(float(rows[1][2]) + 1e-6)
    with mean_path.open("w", newline="") as stream:
        csv.writer(stream).writerows(rows)
    with pytest.raises(ValueError, match="mean"):
        assess_love_draw_means(tmp_path, payload, contract)


def test_unsupported_love_ring_refuses_claimed_raw_or_conditioned_draws(
    tmp_path: Path,
) -> None:
    import numpy as np

    from bijux_pollenomics.analysis.lra.outputs.love_draws import assess_love_draw_means

    missing = np.full((2, 1, 2), np.nan)
    (tmp_path / "aux_cover_draw_status.csv").write_text(
        "draw,ring_1\n0,unsupported\n1,unsupported\n"
    )
    (tmp_path / "aux_cover_draw_accounting.csv").write_text(
        "index,ring,radius_m,supported,attempted,valid,zero_positive_mass,nonfinite,failed\n"
        "0,ring_1,100.0,False,0,0,0,0,0\n"
    )
    (tmp_path / "cover_mean.csv").write_text("ring_id,Alnus,Betula\nring_1,,\n")
    payload = {
        "taxa": ["Alnus", "Betula"],
        "rings": [{"mean_m": 100.0, "inner_m": 10.0}],
        "local": {"basin": {"diameter_m": 20.0}},
        "configuration": {"love": {"repeats": 2, "max_ring": 1}},
    }
    contract = {
        "method": "analytical",
        "analytical_cover_policy": "clip-and-renormalize",
    }
    archive = tmp_path / "monte_carlo_samples.npz"
    np.savez_compressed(archive, raw_cover=missing, cover=missing)
    _, populations = assess_love_draw_means(tmp_path, payload, contract)
    assert populations[0].attempted == 0
    for key in ("raw_cover", "cover"):
        claimed = missing.copy()
        claimed[0, 0, 0] = 0.25
        arrays = {"raw_cover": missing, "cover": missing}
        arrays[key] = claimed
        np.savez_compressed(archive, **arrays)
        with pytest.raises(ValueError, match="Unsupported LOVE ring"):
            assess_love_draw_means(tmp_path, payload, contract)


def test_love_draw_status_must_match_source_support(tmp_path: Path) -> None:
    import numpy as np

    from bijux_pollenomics.analysis.lra.outputs.love_draws import assess_love_draw_means

    draws = np.full((1, 1, 1), np.nan)
    np.savez_compressed(
        tmp_path / "monte_carlo_samples.npz", raw_cover=draws, cover=draws
    )
    (tmp_path / "aux_cover_draw_status.csv").write_text("draw,ring_1\n0,unsupported\n")
    (tmp_path / "aux_cover_draw_accounting.csv").write_text(
        "index,ring,radius_m,supported,attempted,valid,zero_positive_mass,nonfinite,failed\n"
        "0,ring_1,100.0,False,0,0,0,0,0\n"
    )
    (tmp_path / "cover_mean.csv").write_text("ring_id,Alnus\nring_1,\n")
    payload = {
        "taxa": ["Alnus"],
        "rings": [{"mean_m": 100.0, "inner_m": 10.0}],
        "local": {"basin": {"diameter_m": 20.0}},
        "configuration": {"love": {"repeats": 1, "max_ring": 1}},
    }
    contract = {
        "method": "analytical",
        "analytical_cover_policy": "clip-and-renormalize",
    }
    assert assess_love_draw_means(tmp_path, payload, contract)[1][0].attempted == 0
    payload["configuration"]["love"]["analytical_deposition_profile"] = (
        "ordered-radial-partition-v1"
    )
    with pytest.raises(ValueError, match="contradicts source ring support"):
        assess_love_draw_means(tmp_path, payload, contract)
    del payload["local"]
    assert assess_love_draw_means(tmp_path, payload, contract) == (
        "unverified_source_support_unavailable",
        (),
    )
