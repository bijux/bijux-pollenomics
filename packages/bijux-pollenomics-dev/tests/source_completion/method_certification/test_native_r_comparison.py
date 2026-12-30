"""Keep captured native execution distinct from each comparison rebuild."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.lra_validation.native_reference.annulus_capture import (
    AnnulusCapture,
)
from bijux_pollenomics_dev.source_completion.method_certification import (
    native_r_comparison as producer,
)


def _consumer_declaration(profile: str = "annulus") -> dict[str, Any]:
    """Declare own code/data strings with the real role classes and no retained payload."""
    code = sorted(
        {
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/command_receipt.py",
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/source_layout_adoption.py",
            "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/capture.py",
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
def comparison(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]]:
    """Provide comparison for the retained source contract."""
    repository = tmp_path / "repository"
    repository.mkdir()
    declaration = _consumer_declaration()
    # Exercise the default historical profile independently of the configured
    # current-owner profile; both contracts declare their actual selected packet.
    declaration["producer_inputs"] = [
        name.replace("native-r-finite-covariance/", "native-r-annulus/")
        for name in declaration["producer_inputs"]
    ]
    for name in declaration["producer_paths"] + declaration["producer_inputs"]:
        path = repository / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    (repository / "configs/ci/report-ownership.json").write_text(
        json.dumps({"owners": [declaration]})
    )
    output = repository / "artifacts/owner/producer-output/source-products"
    output.parent.mkdir(parents=True)
    source = AnnulusCapture(
        repository / "capture",
        repository / "public-archives",
        "a" * 40,
        "b" * 64,
        (),
        {},
        {},
        {},
    )
    monkeypatch.setattr(
        producer, "validated_current_capture", lambda _, *, profile="annulus": source
    )
    calls: list[tuple[Path, ...]] = []

    def summarize(*paths: Path) -> dict[str, Any]:
        calls.append(paths)
        paths[3].mkdir()
        (paths[3] / "source-replay.json").write_text(
            json.dumps(
                {
                    "fresh_R_executed": True,
                    "original_R_to_current_R_compared": 48,
                    "source_revision": "d" * 40,
                }
            )
        )
        (paths[3] / "native.csv").write_bytes(b"value\n0.5\n")
        report = {"fresh_R_executed": True, "original_R_to_current_R_compared": 48}
        (paths[3] / "report.json").write_text(json.dumps(report))
        return report

    monkeypatch.setattr(producer, "summarize", summarize)
    return repository, output, source, calls


def test_comparison_uses_capture_and_never_claims_new_r(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
) -> None:
    """Verify comparison uses capture and never claims new r."""
    repository, output, source, calls = comparison
    result = producer.build(repository, output)
    assert calls == [
        (
            repository,
            source.directory,
            repository
            / "docs/report/method-certification/original-r-reference/reference-bundle",
            output.parent.parent / "native-comparison",
            source.source_archives,
        )
    ]
    for name in ("report.json", "source-replay.json"):
        report = json.loads((output / name).read_text())
        assert report["fresh_R_executed"] is True
        assert report["fresh_R_executed_for_this_comparison"] is False
        assert (
            report["current_python_expectations_regenerated_for_this_comparison"]
            is False
        )
        assert "consumer_source_revision" not in report
        assert "source_revision" not in report
        assert len(report["consumer_inputs"]["code_sha256"]) == 125
        assert (
            report["consumer_inputs"]["capture_manifest_sha256"]
            == source.manifest_sha256
        )
        assert "neither R nor Python expectations are newly executed" in report["scope"]
        raw = json.loads(
            (output.parent.parent / "native-comparison/source-replay.json").read_text()
        )
        assert raw["source_revision"] == "d" * 40
        assert "consumer_inputs" not in raw
        assert report["native_capture_source_revision"] == source.source_revision
        assert report["native_capture_manifest_sha256"] == source.manifest_sha256
        assert (
            report["native_source_acquisition"]
            == "retained_public_locked_archive_acquisition"
        )
        assert report["original_R_to_current_R_compared"] == 48
    assert result == json.loads((output / "report.json").read_text())
    assert {p.name for p in output.iterdir()} == {"report.json", "source-replay.json"}
    assert (
        output.parent.parent / "native-comparison/native.csv"
    ).read_bytes() == b"value\n0.5\n"
    assert {
        p.relative_to(output.parent).as_posix()
        for p in output.parent.rglob("*")
        if p.is_file()
    } == {"source-products/report.json", "source-products/source-replay.json"}


@pytest.mark.parametrize("kind", ["directory", "file", "broken-alias"])
def test_existing_output_refuses_before_source_reads(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
    kind: str,
) -> None:
    """Verify existing output refuses before source reads."""
    repository, output, _, calls = comparison
    if kind == "directory":
        output.mkdir()
    elif kind == "file":
        output.write_bytes(b"user product")
    else:
        output.symlink_to(output.with_name("absent"))
    with pytest.raises(ValueError, match="must be absent"):
        producer.build(repository, output)
    assert calls == []


def test_mutated_capture_refuses_before_publication(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify mutated capture refuses before publication."""
    repository, output, before, _ = comparison
    calls = 0

    def validate(_: Path, *, profile: str = "annulus") -> AnnulusCapture:
        nonlocal calls
        calls += 1
        return (
            before
            if calls == 1
            else AnnulusCapture(
                before.directory,
                before.source_archives,
                "c" * 40,
                before.manifest_sha256,
                (),
                {},
                {},
                {},
            )
        )

    monkeypatch.setattr(producer, "validated_current_capture", validate)
    with pytest.raises(ValueError, match="changed during comparison"):
        producer.build(repository, output)
    assert not (output / "report.json").exists()
    assert "native_capture_manifest_sha256" not in json.loads(
        (output.parent.parent / "native-comparison/source-replay.json").read_text()
    )


def test_source_mismatch_preserves_failure_without_rerun(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify source mismatch preserves failure without rerun."""
    repository, output, _, _ = comparison

    def stale(*_: Path) -> dict[str, Any]:
        raise ValueError("Current R/Python input changed")

    monkeypatch.setattr(producer, "summarize", stale)
    with pytest.raises(ValueError, match="input changed"):
        producer.build(repository, output)
    assert not output.exists()


@pytest.mark.parametrize(
    "operation", ["source-route", "sidecar-collision", "parent-alias", "lexical-escape"]
)
def test_owned_destination_confinement_refuses(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    operation: str,
) -> None:
    """Verify owned destination confinement refuses."""
    repository, output, _, calls = comparison
    if operation == "source-route":
        output = repository / "data/producer-output/source-products"
        output.parent.mkdir(parents=True)
    elif operation == "sidecar-collision":
        (output.parent.parent / "native-comparison").mkdir()
    elif operation == "parent-alias":
        parent = output.parent
        moved = parent.with_name("real-producer")
        parent.rename(moved)
        parent.symlink_to(moved, target_is_directory=True)
    else:
        output = repository / "artifacts/../data/producer-output/source-products"
        output.parent.mkdir(parents=True)
    with pytest.raises(ValueError):
        producer.build(repository, output)
    assert calls == []
    assert not output.exists()


def test_consumer_head_stays_raw_while_governed_bytes_are_content_bound(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Verify consumer head stays raw while governed bytes are content bound."""
    repository, _, _, _ = comparison
    outputs: list[Path] = []
    for index, revision in enumerate(("c" * 40, "d" * 40)):

        def retained(*paths: Path, captured_revision: str = revision) -> dict[str, Any]:
            paths[3].mkdir()
            report = {
                "fresh_R_executed": True,
                "private_source_custody": ["raw classification"],
                "original_R_to_current_R_compared": 48,
            }
            (paths[3] / "report.json").write_text(json.dumps(report))
            (paths[3] / "source-replay.json").write_text(
                json.dumps(
                    {"source_revision": captured_revision, "fresh_R_executed": True}
                )
            )
            (paths[3] / "native.csv").write_bytes(b"value\n0.5\n")
            return report

        monkeypatch.setattr(producer, "summarize", retained)
        output = (
            repository / f"artifacts/consumer-{index}/producer-output/source-products"
        )
        output.parent.mkdir(parents=True)
        producer.build(repository, output)
        outputs.append(output)
        raw = json.loads(
            (output.parent.parent / "native-comparison/source-replay.json").read_text()
        )
        assert raw["source_revision"] == revision
        assert "consumer_inputs" not in raw
        assert json.loads(
            (output.parent.parent / "native-comparison/report.json").read_text()
        )["private_source_custody"] == ["raw classification"]
    for name in ("report.json", "source-replay.json"):
        assert (outputs[0] / name).read_bytes() == (outputs[1] / name).read_bytes()
        assert "private_source_custody" not in json.loads(
            (outputs[0] / name).read_text()
        )


@pytest.mark.parametrize(
    "name",
    [
        "data/method-certification/native-r-annulus/capture/oracle/C0000.csv",
        "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/capture.py",
        "configs/ci/report-ownership.json",
    ],
)
def test_protected_consumer_mutation_refuses_publication(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
    name: str,
) -> None:
    """Verify protected consumer mutation refuses publication."""
    repository, output, _, _ = comparison

    def changed(*paths: Path) -> dict[str, Any]:
        paths[3].mkdir()
        (paths[3] / "source-replay.json").write_text(
            json.dumps({"source_revision": "d" * 40})
        )
        path = repository / name
        if name.endswith(".json"):
            policy = json.loads(path.read_text())
            policy["changed"] = True
            path.write_text(json.dumps(policy))
        else:
            path.write_bytes(b"changed protected consumer bytes")
        return {}

    monkeypatch.setattr(producer, "summarize", changed)
    with pytest.raises(ValueError, match="source changed"):
        producer.build(repository, output)
    assert not output.exists()


@pytest.mark.parametrize(
    "condition",
    [
        "own-output",
        "overlap",
        "duplicate",
        "code-count",
        "missing-policy",
        "data-count",
        "alias",
        "escape",
        "layout-code-role",
        "duration-code-role",
        "precision-code-role",
        "json-code-role",
        "layout-data-role",
    ],
)
def test_consumer_contract_refuses_before_comparison(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    condition: str,
) -> None:
    """Verify consumer contract refuses before comparison."""
    repository, output, _, calls = comparison
    policy_path = repository / "configs/ci/report-ownership.json"
    policy = json.loads(policy_path.read_text())
    row = policy["owners"][0]
    if condition == "own-output":
        row["producer_inputs"][1] = row["paths"][0]
    elif condition == "overlap":
        row["producer_inputs"][1] = row["producer_paths"][0]
    elif condition == "duplicate":
        row["producer_paths"][0] = row["producer_paths"][1]
    elif condition == "code-count":
        row["producer_paths"].pop()
    elif condition == "missing-policy":
        row["producer_inputs"].remove("configs/ci/report-ownership.json")
    elif condition == "data-count":
        row["producer_inputs"].pop()
    elif condition == "layout-code-role":
        source = next(iter(producer._LAYOUT_CODE_INPUTS))
        row["producer_paths"][row["producer_paths"].index(source)] = (
            "packages/unrelated.py"
        )
    elif condition == "duration-code-role":
        source = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/lra_validation/native_reference/command_receipt.py"
        row["producer_paths"][row["producer_paths"].index(source)] = (
            "packages/unrelated.py"
        )
    elif condition == "precision-code-role":
        source = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/covariance_precision.py"
        row["producer_paths"][row["producer_paths"].index(source)] = (
            "packages/unrelated.py"
        )
    elif condition == "json-code-role":
        source = "packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/outputs/json_values.py"
        row["producer_paths"][row["producer_paths"].index(source)] = (
            "packages/unrelated.py"
        )
    elif condition == "layout-data-role":
        source = next(iter(producer._LAYOUT_STATIC_DATA))
        row["producer_inputs"][row["producer_inputs"].index(source)] = (
            "data/unrelated.json"
        )
    elif condition == "escape":
        row["producer_inputs"][1] = "../outside"
    else:
        target = (
            repository
            / "data/method-certification/native-r-annulus/capture/oracle/C0000.csv"
        )
        target.unlink()
        target.symlink_to(repository / row["producer_paths"][0])
    policy_path.write_text(json.dumps(policy))
    with pytest.raises(ValueError):
        producer.build(repository, output)
    assert calls == []
    assert not output.exists()


@pytest.mark.parametrize("profile", ["annulus", "count-domain", "finite-covariance"])
def test_selected_capture_profile_binds_consumer_data_and_output(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
    profile: str,
) -> None:
    """Verify selected capture profile binds consumer data and output."""
    repository, output, source, _ = comparison
    policy_path = repository / "configs/ci/report-ownership.json"
    policy = json.loads(policy_path.read_text())
    inputs = _consumer_declaration(profile)["producer_inputs"]
    policy["owners"][0]["producer_inputs"] = inputs
    for name in inputs:
        path = repository / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")
    policy_path.write_text(json.dumps(policy))
    selected_profiles: list[str] = []

    def validate(_: Path, *, profile: str = "annulus") -> AnnulusCapture:
        selected_profiles.append(profile)
        return source

    monkeypatch.setattr(producer, "validated_current_capture", validate)
    if profile == "finite-covariance":
        original: Callable[..., dict[str, Any]] = vars(producer)["summarize"]

        def retained_summary(
            *paths: Path, retained_capture_profile: str
        ) -> dict[str, Any]:
            assert retained_capture_profile == "finite-covariance"
            return original(*paths)

        monkeypatch.setattr(producer, "summarize", retained_summary)
    result = producer.build(repository, output, capture_profile=profile)  # type: ignore[arg-type]
    assert selected_profiles == [profile, profile]
    assert result["native_capture_profile"] == profile
    assert result["consumer_inputs"]["capture_profile"] == profile
    assert (
        f"data/method-certification/native-r-{profile}/capture/capture.json"
        in result["consumer_inputs"]["data_sha256"]
    )


def test_configured_finite_comparison_explicitly_selects_source_authentication(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The configured finite recipe opts in while legacy profiles keep strict defaults."""
    repository, output, _, calls = comparison
    policy_path = repository / "configs/ci/report-ownership.json"
    policy = json.loads(policy_path.read_text())
    declaration = policy["owners"][0]
    declaration["producer_inputs"] = _consumer_declaration("finite-covariance")[
        "producer_inputs"
    ]
    for name in declaration["producer_inputs"]:
        path = repository / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")
    policy_path.write_text(json.dumps(policy))
    original: Callable[..., dict[str, Any]] = vars(producer)["summarize"]
    selectors = []

    def summarize(*paths: Path, retained_capture_profile: str) -> dict[str, Any]:
        selectors.append(retained_capture_profile)
        return original(*paths)

    monkeypatch.setattr(producer, "summarize", summarize)
    result = producer.build(repository, output, capture_profile="finite-covariance")
    assert selectors == ["finite-covariance"]
    assert len(calls) == 1
    assert result["native_capture_profile"] == "finite-covariance"
    assert result["fresh_R_executed_for_this_comparison"] is False


@pytest.mark.parametrize("defect", ["missing_file", "replaced_declaration"])
def test_finite_source_transport_is_required_without_changing_cardinality(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    defect: str,
) -> None:
    """Only finite covariance uses the installed descriptor; its role is mandatory."""
    repository, output, _, calls = comparison
    declaration = _consumer_declaration("finite-covariance")
    for name in declaration["producer_inputs"]:
        path = repository / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")
    descriptor = (
        "data/method-certification/native-r-finite-covariance/source-transport.json"
    )
    if defect == "missing_file":
        (repository / descriptor).unlink()
    else:
        replacement = "data/constructed/other-transport.json"
        (repository / replacement).write_bytes(b"{}")
        inputs = declaration["producer_inputs"]
        inputs[inputs.index(descriptor)] = replacement
    (repository / "configs/ci/report-ownership.json").write_text(
        json.dumps({"owners": [declaration]})
    )
    with pytest.raises(ValueError):
        producer.build(repository, output, capture_profile="finite-covariance")
    assert calls == []


@pytest.mark.parametrize("missing", ["one", "all"])
def test_detached_finite_programs_refuse_before_source_collection_or_copy(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
    missing: str,
) -> None:
    """Refuse before either callback can write a partial evidence/output tree."""
    repository, output, original, calls = comparison
    names = [
        "oracle/oracle.R",
        "source-domains/r_support.R",
        "source-domains/run_source_domains.py",
        "source-domains/source_domains.R",
    ]
    source = replace(original, raw_sha256=dict.fromkeys(names, "a" * 64))
    if missing == "one":
        for name in names[1:]:
            path = source.directory / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"# own native program fixture\n")
    monkeypatch.setattr(
        producer, "validated_current_capture", lambda _, *, profile: source
    )
    source_calls: list[object] = []

    def forbidden(*args: object, **kwargs: object) -> Any:
        source_calls.append((args, kwargs))
        pytest.fail(
            "detached program refusal must precede input collection and comparison/copy"
        )

    monkeypatch.setattr(producer, "_consumer_inputs", forbidden)
    monkeypatch.setattr(producer, "summarize", forbidden)
    with pytest.raises(ValueError, match="detached source programs are unsupported"):
        producer.build(repository, output, capture_profile="finite-covariance")
    assert source_calls == []
    assert calls == []
    assert not output.exists()
    assert not (output.parent.parent / "native-comparison").exists()


@pytest.mark.parametrize("profile", ["annulus", "count-domain"])
def test_complete_legacy_profiles_keep_ordinary_comparison_callbacks(
    comparison: tuple[Path, Path, AnnulusCapture, list[tuple[Path, ...]]],
    monkeypatch: pytest.MonkeyPatch,
    profile: str,
) -> None:
    """The finite-only source boundary does not change legacy validated captures."""
    repository, output, _, calls = comparison
    declaration = _consumer_declaration(profile)
    for name in declaration["producer_inputs"]:
        path = repository / name
        if not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"")
    (repository / "configs/ci/report-ownership.json").write_text(
        json.dumps({"owners": [declaration]})
    )
    collected: list[str] = []
    original = producer._consumer_inputs

    def observed(root: Path, digest: str, selected: Any) -> Any:
        collected.append(selected)
        return original(root, digest, selected)

    monkeypatch.setattr(producer, "_consumer_inputs", observed)
    producer.build(repository, output, capture_profile=profile)  # type: ignore[arg-type]
    assert collected == [profile, profile]
    assert len(calls) == 1
    assert output.is_dir()
