"""Refuse source identity, measurement and chronology substitutions."""

from copy import deepcopy
import hashlib
import json
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_static_basin.sources import (
    explicit_panel,
    pollen_counts,
    read_bound,
    selected_age,
)


def _object(value: object) -> dict[str, object]:
    """Require a retained JSON object while preserving its mutation identity."""
    assert isinstance(value, dict) and all(isinstance(key, str) for key in value)
    return value


def _array(value: object) -> list[object]:
    """Require a retained JSON array while preserving its mutation identity."""
    assert isinstance(value, list)
    return value


ROOT = Path(__file__).resolve().parents[5]
RAW = ROOT / "data/neotoma/raw/neotoma_pollen_dataset_downloads/part-004.json"


@pytest.fixture(scope="module")
def source_sample() -> dict[str, object]:
    """Provide source sample for the retained source contract."""
    payload = json.loads(RAW.read_bytes())
    dataset = next(
        row["site"]["collectionunit"]["dataset"]
        for row in payload["rows"]
        if row["site"]["collectionunit"]["dataset"]["datasetid"] == 19913
    )
    return _object(dataset["samples"][1])


def test_actual_native_panel_and_named_age(source_sample: dict[str, object]) -> None:
    """Verify actual native panel and named age."""
    prepared = pollen_counts(source_sample)
    counts, reason = explicit_panel(prepared, ["Betula", "Pinus sylvestris"])
    assert reason is None and counts is not None and sum(counts) > 0
    age, reason = selected_age(prepared, 11516)
    assert reason is None and age is not None and age["age"] == 19


def test_source_hash_cannot_admit_changed_bytes(tmp_path: Path) -> None:
    """Verify source hash cannot admit changed bytes."""
    path = tmp_path / "source.json"
    path.write_bytes(b'{"datum":[]}')
    identity = {
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "bytes": path.stat().st_size,
    }
    assert read_bound(tmp_path, "source.json", identity) == path.read_bytes()
    path.write_bytes(b'{"datum":[0]}')
    with pytest.raises(ValueError, match="source identity mismatch"):
        read_bound(tmp_path, "source.json", identity)


def test_percent_pollen_cannot_be_counted(source_sample: dict[str, object]) -> None:
    """Verify percent pollen cannot be counted."""
    changed = deepcopy(source_sample)
    pollen = next(
        d
        for raw in _array(changed["datum"])
        for d in [_object(raw)]
        if d["element"] == d["elementtype"] == "pollen"
    )
    pollen["units"] = "%"
    with pytest.raises(ValueError, match="not NISP"):
        pollen_counts(changed)


def test_fractional_pollen_cannot_be_counted(source_sample: dict[str, object]) -> None:
    """Verify fractional pollen cannot be counted."""
    changed = deepcopy(source_sample)
    pollen = next(
        d
        for raw in _array(changed["datum"])
        for d in [_object(raw)]
        if d["element"] == d["elementtype"] == "pollen"
    )
    pollen["value"] = 0.5
    with pytest.raises(ValueError, match="nonnegative integer"):
        pollen_counts(changed)


def test_missing_panel_row_cannot_be_observed_zero(
    source_sample: dict[str, object],
) -> None:
    """Verify missing panel row cannot be observed zero."""
    prepared = pollen_counts(source_sample)
    del prepared["counts"]["Betula"]
    counts, reason = explicit_panel(prepared, ["Betula", "Pinus sylvestris"])
    assert counts is None and reason == "panel_taxon_not_explicitly_reported"


def test_selected_age_requires_named_calibrated_chronology(
    source_sample: dict[str, object],
) -> None:
    """Verify selected age requires named calibrated chronology."""
    prepared = pollen_counts(source_sample)
    age, reason = selected_age(prepared, 999999)
    assert age is None and reason == "named_calibrated_chronology_missing_or_ambiguous"
    changed = deepcopy(prepared)
    changed["ages"][0]["agetype"] = "Radiocarbon years BP"
    age, reason = selected_age(changed, 11516)
    assert age is None and reason == "named_calibrated_chronology_missing_or_ambiguous"


def test_native_duplicate_pollen_needs_aggregation_decision(
    source_sample: dict[str, object],
) -> None:
    """Verify native duplicate pollen needs aggregation decision."""
    changed = deepcopy(source_sample)
    _array(changed["datum"]).append(
        deepcopy(
            next(
                d
                for raw in _array(changed["datum"])
                for d in [_object(raw)]
                if d["element"] == d["elementtype"] == "pollen"
            )
        )
    )
    with pytest.raises(ValueError, match="aggregation decision"):
        pollen_counts(changed)


def test_authored_protocol_rejects_nonmonotonic_windows() -> None:
    """Verify authored protocol rejects nonmonotonic windows."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_static_basin.reconstruction import (
        validate_protocol,
    )

    with pytest.raises(ValueError, match="strictly increasing"):
        validate_protocol({"age_window_edges_cal_bp": [0, 100, 100]})


def test_metadata_identity_is_not_replaceable(tmp_path: Path) -> None:
    """Verify metadata identity is not replaceable."""
    body = (
        ROOT / "docs/report/publication-replay/landclim-study-inputs/records.jsonl"
    ).read_bytes()
    path = tmp_path / "metadata.jsonl"
    path.write_bytes(body)
    identity = {"sha256": hashlib.sha256(body).hexdigest(), "bytes": len(body)}
    path.write_bytes(body.replace(b'"raw":"Sweden"', b'"raw":"Denmark"', 1))
    assert path.read_bytes() != body
    with pytest.raises(ValueError, match="source identity mismatch"):
        read_bound(tmp_path, "metadata.jsonl", identity)


def test_output_boundary_and_atomic_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify output boundary and atomic failure."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_static_basin import (
        producer,
    )

    root = tmp_path / "repository"
    root.mkdir()
    (root / "pyproject.toml").write_text("[project]\nname='test-producer'\n")
    (root / "artifacts").mkdir()
    output = root / "artifacts" / "account"

    def refuse(*args: object) -> None:
        raise ValueError("controlled scientific acceptance refusal")

    monkeypatch.setattr(producer, "reconstruct", refuse)
    with pytest.raises(ValueError, match="controlled scientific acceptance"):
        producer.publish(root, root, output, "a" * 40)
    assert not output.exists()
    assert len(list((root / "artifacts").glob(".swedish-static-basin-*"))) == 1
    from bijux_pollenomics_dev.ci.report_rebuild.contracts import ReportRebuildError

    with pytest.raises(ReportRebuildError, match="below repository artifacts"):
        producer.publish(root, root, root / "docs", "a" * 40)


def test_cli_candidate_is_bound_to_authored_source_descriptor(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify cli candidate is bound to authored source descriptor."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_static_basin import (
        producer,
    )

    descriptor = (
        tmp_path
        / "docs/report/pollen-reconstruction/swedish-static-basin-scenarios/inputs/source-identities.json"
    )
    descriptor.parent.mkdir(parents=True)
    descriptor.write_text(json.dumps({"producer_source_candidate": "a" * 40}))
    calls = []
    monkeypatch.setattr(producer, "publish", lambda *args: calls.append(args))
    argv = [
        "--repository",
        str(tmp_path),
        "--output",
        str(tmp_path / "artifacts/output"),
    ]
    assert producer.main(argv) == 0
    assert calls[0][-1] == "a" * 40
    with pytest.raises(ValueError, match="source declaration"):
        producer.main(argv + ["--candidate", "b" * 40])
    assert len(calls) == 1


def test_parameter_vectors_use_authenticated_snapshot_after_path_replacement(
    tmp_path: Path,
) -> None:
    """A mutable pathname cannot replace PPE values after source authentication."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.landclim_parameters import (
        parameter_vectors,
    )

    rows = ["Plant taxa/Pollen-morphological types,FSP (m/s),PPE (SD)"]
    rows.extend(f"taxon-{i},0.024,5.106 (0.303)" for i in range(31))
    path = tmp_path / "parameters.csv"
    path.write_text("\n".join(rows) + "\n")
    original = path.read_bytes()
    identity = {"sha256": hashlib.sha256(original).hexdigest(), "bytes": len(original)}
    captured = read_bound(tmp_path, path.name, identity)
    path.write_text(path.read_text().replace("5.106", "9.106"))
    ppe, sd, speed = parameter_vectors(captured, ["taxon-0"])
    assert ppe.tolist() == [5.106]
    assert sd.tolist() == [0.303]
    assert speed.tolist() == [0.024]
    with pytest.raises(ValueError, match="source identity mismatch"):
        read_bound(tmp_path, path.name, identity)


def test_parameter_rows_refuse_duplicate_source_taxa() -> None:
    """A replacement cannot silently overwrite an earlier taxon row."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.landclim_parameters import (
        parameter_rows,
    )

    rows = ["Plant taxa/Pollen-morphological types,FSP (m/s),PPE (SD)"]
    rows.extend(f"taxon-{i},0.024,5.106 (0.303)" for i in range(31))
    rows.append("taxon-0,0.024,9.106 (0.303)")
    with pytest.raises(ValueError, match="ambiguous"):
        parameter_rows(("\n".join(rows) + "\n").encode())


def test_transfer_consumer_interprets_only_bound_parameter_bytes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The transfer mapping consumes the authenticated capture, not the path."""
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.landclim_parameters import (
        PARAMETERS,
        parameter_vectors,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer import (
        reconstruction,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_parameter_transfer.sources import (
        DECLARATION,
        PROTOCOL,
    )

    path = tmp_path / PARAMETERS
    path.parent.mkdir(parents=True)
    rows = ["Plant taxa/Pollen-morphological types,FSP (m/s),PPE (SD)"]
    rows.extend(f"taxon-{i},0.024,5.106 (0.303)" for i in range(31))
    original = ("\n".join(rows) + "\n").encode()
    path.write_bytes(original)
    identities = {
        str(PARAMETERS): {
            "sha256": hashlib.sha256(original).hexdigest(),
            "bytes": len(original),
        }
    }
    for relative in (DECLARATION, PROTOCOL):
        declaration = tmp_path / relative
        declaration.parent.mkdir(parents=True, exist_ok=True)
        declaration.write_bytes(b"declared")
    scenario = {
        "native_source_population": {
            "1": {"all_native_pollen_NISP_sum": 3, "native_samples": 1}
        },
        "profiles": [{"nonliteral_mappings": {}}],
    }
    physical = {
        "cores": [{"metadata_code": "A", "native_dataset_id": 1, "chronology_id": 1}]
    }
    sample = {
        "sample_id": 1,
        "analysis_unit_id": 1,
        "depth": 1,
        "ages": [],
        "counts": {"taxon-0": 3},
        "reported_all_pollen_NISP_sum": 3,
    }
    basins = {"A": {"fields": {"siteradius": 100, "siteType": "lake"}}}
    monkeypatch.setattr(
        reconstruction,
        "load_scope",
        lambda *_args: (
            scenario,
            physical,
            {1: {"samples": [sample]}},
            basins,
            identities,
        ),
    )
    monkeypatch.setattr(reconstruction, "validate_protocol", lambda *_args: None)

    class Captured(Exception):
        pass

    def capture_then_replace(
        repository: Path, relative: str, identity: dict[str, object]
    ) -> bytes:
        payload = read_bound(repository, relative, identity)
        path.write_bytes(original.replace(b"5.106", b"9.106"))
        return payload

    actual_vectors = parameter_vectors

    def check_vectors(payload: bytes, taxa: list[str]) -> tuple[object, object, object]:
        assert payload == original
        ppe, sd, speed = actual_vectors(payload, taxa)
        assert ppe.tolist() == [5.106]
        raise Captured

    monkeypatch.setattr(reconstruction, "read_bound", capture_then_replace)
    monkeypatch.setattr(reconstruction, "parameter_vectors", check_vectors)
    with pytest.raises(Captured):
        reconstruction.reconstruct(tmp_path, "a" * 40)
