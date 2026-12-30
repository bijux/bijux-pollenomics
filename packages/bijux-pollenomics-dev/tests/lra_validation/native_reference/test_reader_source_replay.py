"""Verify retained comparison scope without rerunning captured native vectors."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.native_reference.annulus_capture import (
    AnnulusCapture,
)
from bijux_pollenomics_dev.lra_validation.native_reference.source_replay import (
    build_source_replay,
)
from bijux_pollenomics_dev.source_completion.method_certification.native_r_comparison import (
    _consumer_inputs,
)

ROOT = Path(__file__).resolve().parents[5]


def _consumer_declaration(profile: str = "annulus") -> dict[str, Any]:
    """Declare own code/data strings with the real role classes and no retained payload."""
    code = sorted(
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/source_layout_adoption.py",
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/capture.py",
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/command_receipt.py",
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/outputs/json_values.py",
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/covariance_precision.py",
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/uncertainty/joint_site_draws.py",
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/uncertainty/joint_aliquot_covariance.py",
            "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/uncertainty/two_taxon_counting.py",
            "packages/bijux-pollenomics-lra/tests/reference/lra_oracle/r_support.R",
            "packages/bijux-pollenomics-lra/tests/reference/lra_oracle/source_domains.R",
            *[f"packages/constructed/input_{index:03d}.py" for index in range(115)],
        }
    )
    data = sorted(
        {
            "configs/ci/report-ownership.json",
            "configs/ci/report-capture-projections/lra-uncertainty-source-layout.json",
            "configs/ci/report-capture-projections/native-finite-generated-source.json",
            "configs/ci/source-retention/index.json",
            "data/atlas/source-view-capture/capture.json",
            "data/atlas/source-view-capture/source-transport.json",
            f"data/method-certification/native-r-{profile}/capture/capture.json",
            f"data/method-certification/native-r-{profile}/capture/oracle/C0000.csv",
            *(
                [
                    "data/method-certification/native-r-finite-covariance/source-transport.json"
                ]
                if profile == "finite-covariance"
                else []
            ),
            *[
                f"data/constructed/input_{index:03d}.json"
                for index in range(281 if profile == "finite-covariance" else 282)
            ],
        }
    )
    assert (len(code), len(data)) == (125, 290)
    return {
        "owner_id": "method-certification/current-r-oracle/report-products",
        "role": "generated_owner",
        "paths": [
            "docs/report/method-certification/current-r-oracle/report.json",
            "docs/report/method-certification/current-r-oracle/source-replay.json",
        ],
        "producer_paths": code,
        "producer_inputs": data,
    }


@pytest.fixture
def reader() -> ModuleType:
    path = (
        ROOT
        / "docs/report/method-certification/current-r-oracle/verify_source_replay.py"
    )
    spec = importlib.util.spec_from_file_location("reader_source_replay", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(params=["annulus", "count-domain", "finite-covariance"])
def records(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    reader: ModuleType,
    request: pytest.FixtureRequest,
) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    repository = tmp_path / "repository"
    profile = request.param
    owner = _consumer_declaration(profile)
    profile = request.param
    owner["producer_inputs"] = [
        name.replace("native-r-annulus/", f"native-r-{profile}/")
        for name in owner["producer_inputs"]
    ]
    for name in owner["producer_paths"] + owner["producer_inputs"]:
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    (repository / "configs/ci/report-ownership.json").write_text(
        json.dumps({"owners": [owner]})
    )
    capture = AnnulusCapture(
        repository / "capture",
        repository / "archives",
        "a" * 40,
        "b" * 64,
        (),
        {},
        {},
        {"clean_execution": False},
    )
    monkeypatch.setattr(
        reader, "validated_current_capture", lambda root, *, profile: capture
    )
    # These are serializer contracts and synthetic vector identities, not retained measurements.
    numeric_paths = {
        *[f"oracle/C{index:04d}.csv" for index in range(43)],
        *[
            f"source-domains/{prefix}{index:03d}-{kind}.csv"
            for prefix, size in (("F", 13), ("S", 10))
            for index in range(1, size + 1)
            for kind in ("R", "rings")
        ],
        *[
            f"source-domains/S{index:03d}-{kind}-output.csv"
            for index in (3, 4)
            for kind in ("corrected", "legacy")
        ],
        "oracle/R_case_status.csv",
        "source-domains/R_case_status.csv",
        "source-domains/case_manifest.csv",
        "source-domains/parameters.csv",
    }
    assert len(numeric_paths) == 97
    report: dict[str, Any] = {
        "schema_version": "current-native-r-reference.1",
        "status": "passed",
        "fresh_R_executed": True,
        "release_certificate": False,
        "r_version": "constructed serializer fixture; no native execution",
        "rscript_sha256": "c" * 64,
        "source_lock_sha256": "d" * 64,
        "original_certificate_sha256": "e" * 64,
        "runner_sha256": "f" * 64,
        "current_inputs_sha256": {"captured/science.py": "a" * 64},
        "analysis_inputs_sha256": {"analysis.py": "b" * 64},
        "raw_results_sha256": dict.fromkeys(sorted(numeric_paths), "c" * 64),
        "current_core_attempted": 43,
        "current_core_passed": 43,
        "current_domains_attempted": 23,
        "current_domains_passed": 23,
        "original_R_to_current_R_compared": 48,
        "new_core_cases": [{"id": f"C{index:04d}"} for index in range(25, 43)],
        "original_R_to_current_R_cases": [
            {"id": f"own-{index}"} for index in range(48)
        ],
    }
    replay = build_source_replay(report, capture.source_revision)
    scope = {
        "native_capture_profile": profile,
        "native_capture_source_revision": capture.source_revision,
        "native_capture_manifest_sha256": capture.manifest_sha256,
        "native_capture_source_context": capture.source_context,
        "fresh_R_executed_for_this_comparison": False,
        "current_python_expectations_regenerated_for_this_comparison": False,
        "consumer_inputs": _consumer_inputs(
            repository, capture.manifest_sha256, profile
        ),
        "native_source_acquisition": "retained_public_locked_archive_acquisition",
        "scope": "retained native R capture against original R vectors; current consumer code and data bytes are independently identified, protected captured science inputs match, and neither R nor Python expectations are newly executed",
    }
    report.pop("private_source_custody", None)
    replay.pop("source_revision")
    report["schema_version"] = "retained-native-r-comparison-report.v1"
    replay["schema_version"] = "retained-native-r-comparison-source-replay.v1"
    report.update(copy.deepcopy(scope))
    replay.update(copy.deepcopy(scope))
    return repository, report, replay


def test_retained_consumer_and_case_vector_identity(
    reader: ModuleType, records: tuple[Path, dict[str, Any], dict[str, Any]]
) -> None:
    repository, report, replay = records
    before = copy.deepcopy((report, replay))
    result = reader._require_retained_comparison(repository, report, replay)
    assert result.manifest_sha256 == "b" * 64
    assert (report, replay) == before
    policy = json.loads((repository / "configs/ci/report-ownership.json").read_text())
    (owner,) = policy["owners"]
    expected_source_digest = hashlib.sha256(b"").hexdigest()
    assert report["consumer_inputs"]["code_sha256"] == dict.fromkeys(
        owner["producer_paths"], expected_source_digest
    )
    assert len(report["consumer_inputs"]["data_sha256"]) == 290
    assert replay["retained_numeric_csv"]["file_count"] == 97


@pytest.mark.parametrize(
    "mutation",
    [
        "fresh-r",
        "fresh-python",
        "false-is-int",
        "capture",
        "consumer",
        "case",
        "prospective",
        "paired",
        "csv",
        "head",
        "scope",
        "report-schema",
        "digest-map",
    ],
)
def test_scope_case_vector_corruptions_refuse(
    reader: ModuleType,
    records: tuple[Path, dict[str, Any], dict[str, Any]],
    mutation: str,
) -> None:
    repository, report, replay = records
    if mutation == "fresh-r":
        replay["fresh_R_executed_for_this_comparison"] = True
    elif mutation == "fresh-python":
        report["current_python_expectations_regenerated_for_this_comparison"] = True
    elif mutation == "false-is-int":
        report["fresh_R_executed_for_this_comparison"] = 0
    elif mutation == "capture":
        report["native_capture_manifest_sha256"] = "c" * 64
    elif mutation == "consumer":
        report["consumer_inputs"]["sha256"] = "c" * 64
    elif mutation == "case":
        replay["cases"]["core_passed"] = 42
    elif mutation == "prospective":
        report["new_core_cases"][-1]["id"] = report["new_core_cases"][0]["id"]
    elif mutation == "paired":
        report["original_R_to_current_R_cases"].pop()
    elif mutation == "csv":
        report["raw_results_sha256"].pop("oracle/C0000.csv")
    elif mutation == "head":
        replay["source_revision"] = "a" * 40
    elif mutation == "scope":
        report["scope"] = "fresh execution"
    elif mutation == "report-schema":
        report["schema_version"] = "current-native-r-reference.1"
    else:
        report["current_inputs_sha256"]["../outside"] = "a" * 64
    with pytest.raises(ValueError):
        reader._require_retained_comparison(repository, report, replay)


def test_consumer_physical_byte_drift_refuses(
    reader: ModuleType, records: tuple[Path, dict[str, Any], dict[str, Any]]
) -> None:
    repository, report, replay = records
    name = next(iter(report["consumer_inputs"]["code_sha256"]))
    (repository / name).write_text("changed consumer source")
    with pytest.raises(ValueError):
        reader._require_retained_comparison(repository, report, replay)


def test_mapped_schema_cannot_take_legacy_path(
    reader: ModuleType,
    records: tuple[Path, dict[str, Any], dict[str, Any]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, report, replay = records
    replay["schema_version"] = "native-r-source-replay.v1"
    (tmp_path / "report.json").write_text(json.dumps(report))
    (tmp_path / "source-replay.json").write_text(json.dumps(replay))
    monkeypatch.setattr(reader, "HERE", tmp_path)
    monkeypatch.setattr(reader, "ROOT", repository)
    with pytest.raises(ValueError, match="schema"):
        reader.main()


def test_both_mapped_tags_reset_cannot_bypass_consumer_scope(
    reader: ModuleType,
    records: tuple[Path, dict[str, Any], dict[str, Any]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, report, replay = records
    report["schema_version"] = "current-native-r-reference.1"
    replay["schema_version"] = "native-r-source-replay.v1"
    (tmp_path / "report.json").write_text(json.dumps(report))
    (tmp_path / "source-replay.json").write_text(json.dumps(replay))
    monkeypatch.setattr(reader, "HERE", tmp_path)
    monkeypatch.setattr(reader, "ROOT", repository)
    with pytest.raises(ValueError, match="schema"):
        reader.main()


@pytest.mark.parametrize("selected", ["report", "replay"])
def test_dirty_capture_false_is_not_integer_zero(
    reader: ModuleType,
    records: tuple[Path, dict[str, Any], dict[str, Any]],
    selected: str,
) -> None:
    repository, report, replay = records
    target = report if selected == "report" else replay
    target["native_capture_source_context"]["clean_execution"] = 0
    with pytest.raises(ValueError, match="dirty source context"):
        reader._require_retained_comparison(repository, report, replay)


@pytest.mark.parametrize("profile", [None, False, "unknown", ""])
def test_missing_or_invalid_native_capture_profile_refuses(
    reader: ModuleType,
    records: tuple[Path, dict[str, Any], dict[str, Any]],
    profile: object,
) -> None:
    repository, report, replay = records
    report["native_capture_profile"] = profile
    with pytest.raises(ValueError, match="profile"):
        reader._require_retained_comparison(repository, report, replay)


def test_report_and_replay_capture_profiles_must_agree(
    reader: ModuleType, records: tuple[Path, dict[str, Any], dict[str, Any]]
) -> None:
    repository, report, replay = records
    replay["native_capture_profile"] = (
        "count-domain" if report["native_capture_profile"] == "annulus" else "annulus"
    )
    with pytest.raises(ValueError, match="scope"):
        reader._require_retained_comparison(repository, report, replay)


def test_reader_uses_authenticated_finite_source_context_and_current_analysis(
    reader: ModuleType, tmp_path: Path
) -> None:
    """Historical source names stay sealed while present analysis code stays byte-bound."""
    source = {f"captured/source-{index}.py": "a" * 64 for index in range(68)}
    analysis = tmp_path / "analysis.py"
    analysis.write_bytes(b"current analysis\n")
    capture = AnnulusCapture(
        tmp_path / "capture",
        tmp_path / "archives",
        "a" * 40,
        "b" * 64,
        (),
        {},
        {},
        {"protected_science_sha256": source},
    )
    replay = {
        "native_capture_profile": "finite-covariance",
        "current_inputs_sha256": dict(source),
        "analysis_inputs_sha256": {"analysis.py": reader.sha256(analysis)},
    }
    reader._require_replay_source_inputs(tmp_path, replay, capture)
    analysis.write_bytes(b"changed analysis\n")
    with pytest.raises(ValueError, match="R replay source changed"):
        reader._require_replay_source_inputs(tmp_path, replay, capture)


@pytest.mark.parametrize("change", ["missing", "extra", "digest"])
def test_reader_refuses_unsealed_finite_source_map(
    reader: ModuleType, tmp_path: Path, change: str
) -> None:
    """The authenticated context authorizes exactly its original 68 source hashes."""
    source = {f"captured/source-{index}.py": "a" * 64 for index in range(68)}
    capture = AnnulusCapture(
        tmp_path / "capture",
        tmp_path / "archives",
        "a" * 40,
        "b" * 64,
        (),
        {},
        {},
        {"protected_science_sha256": source},
    )
    changed = dict(source)
    if change == "missing":
        changed.pop(next(iter(changed)))
    elif change == "extra":
        changed["unknown.py"] = "b" * 64
    else:
        changed[next(iter(changed))] = "b" * 64
    replay = {
        "native_capture_profile": "finite-covariance",
        "current_inputs_sha256": changed,
        "analysis_inputs_sha256": {},
    }
    with pytest.raises(ValueError, match="sealed source hashes"):
        reader._require_replay_source_inputs(tmp_path, replay, capture)


@pytest.mark.parametrize("profile", [None, "annulus", "count-domain"])
def test_reader_keeps_legacy_raw_source_hashes_strict(
    reader: ModuleType, tmp_path: Path, profile: object
) -> None:
    """The source-custody branch cannot relax standalone or older profile checks."""
    path = tmp_path / "source.py"
    path.write_bytes(b"current source\n")
    replay = {
        "native_capture_profile": profile,
        "current_inputs_sha256": {"source.py": "a" * 64},
        "analysis_inputs_sha256": {},
    }
    with pytest.raises(ValueError, match="R replay source changed"):
        reader._require_replay_source_inputs(tmp_path, replay, None)
