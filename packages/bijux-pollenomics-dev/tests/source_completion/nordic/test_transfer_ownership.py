"""Challenge the public selected Nordic transfer route with owned frozen inputs."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion import nordic_pollen_transfer as transfer
from bijux_pollenomics_dev.source_completion.nordic import (
    nordic_selected_transfer_replay as replay,
)
from bijux_pollenomics_dev.source_completion.nordic import (
    transfer_decisions,
    transfer_inputs,
)
from bijux_pollenomics_dev.source_completion.nordic.transfer_inputs import (
    digest,
    document,
)
from bijux_pollenomics_dev.source_completion.nordic_direct_pollen import (
    _nordic_target_outcomes,
    _site_coordinate,
)

ROOT = Path(__file__).resolve().parents[5]
TRANSFER = Path("docs/report/regions/nordic/selected-pollen-transfer")


@pytest.fixture(scope="module")
def sources(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, Path, Path]:
    root = tmp_path_factory.mktemp("nordic-transfer")
    repository, inputs, frozen = root / "repository", root / "prepared", root / "frozen"
    development = ROOT / replay.DEVELOPMENT_PACKET
    historical = ROOT / replay.TRANSFER_PACKET
    frozen.mkdir()
    (inputs / "inputs").mkdir(parents=True)
    copies = {
        development / "publication-manifest.json": repository
        / replay.DIRECT
        / "manifest.json",
        development / "prepared/input-manifest.json": inputs / "input-manifest.json",
        ROOT / replay.DEVELOPMENT: repository / replay.DEVELOPMENT,
        ROOT / replay.TRIALS: repository / replay.TRIALS,
        **{
            ROOT / replay.DIRECT / name: repository / replay.DIRECT / name
            for name in (
                "cohort.csv",
                "scores.csv",
                *(f"predictions-{code}.json" for code in replay.COUNTRIES),
            )
        },
    }
    for code in replay.COUNTRIES:
        name = f"metadata-{code}.json"
        copies[historical / name] = inputs / "inputs" / name
        name = f"training-{code}.json"
        copies[development / "prepared/inputs" / name] = inputs / "inputs" / name
        name = f"predictions-{code}.json"
        copies[ROOT / TRANSFER / name] = frozen / name
    relational = ROOT / replay.RELATIONAL
    relational_manifest = document((relational / "manifest.json").read_bytes())
    for name in (
        "manifest.json",
        *(part["path"] for part in relational_manifest["surfaces"]["sites"]["parts"]),
    ):
        copies[relational / name] = repository / replay.RELATIONAL / name
    for source, destination in copies.items():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
    freeze = document((historical / "historical-freeze.json").read_bytes())
    freeze["producer_sha256"] = digest(Path(transfer.__file__).read_bytes())
    (frozen / "freeze.json").write_bytes(transfer._encoded(freeze))
    return repository, inputs, frozen


@pytest.mark.parametrize(
    "control",
    [
        "reorder",
        "duplicate",
        "wrong-winner",
        "wrong-penalty",
        "wrong-quantile",
        "missing-summary",
    ],
)
def test_development_decision_uses_complete_qualified_trial_scores(
    sources: tuple[Path, Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    control: str,
) -> None:
    repository, inputs, _ = sources
    operands = transfer_inputs.admit_inputs(repository, inputs, replay.COUNTRIES)
    original = transfer_inputs.read
    report = document((repository / replay.DEVELOPMENT).read_bytes())
    if control == "reorder":
        report["countries"].reverse()
        report["candidates"].reverse()
        for country in report["countries"]:
            country["candidates"].reverse()
    if control == "duplicate":
        report["countries"].append(deepcopy(report["countries"][0]))
    if control == "wrong-winner":
        report["countries"][0]["selected_candidate"] = "nearest_site"
    if control in {"wrong-penalty", "wrong-quantile"}:
        candidate = next(
            c for c in report["candidates"] if c["id"] == "clr_rbf_q75_ridge_0.1"
        )
        candidate[
            "ridge_penalty"
            if control == "wrong-penalty"
            else "training_pairwise_distance_quantile"
        ] = 0.001
    if control == "missing-summary":
        report["countries"][0]["candidates"].pop()
    monkeypatch.setattr(
        transfer_decisions,
        "read",
        lambda path: (
            json.dumps(report).encode()
            if path == repository / replay.DEVELOPMENT
            else original(path)
        ),
    )
    if control == "reorder":
        selected, _ = transfer._selection(repository, operands)
        assert {code: candidate["id"] for code, candidate in selected.items()} == {
            "DK": "inverse_distance_squared",
            "FI": "clr_rbf_q75_ridge_0.1",
            "NO": "clr_rbf_q50_ridge_0.1",
        }
    else:
        with pytest.raises(ValueError, match="development|ranking|ownership"):
            transfer._selection(repository, operands)


@pytest.mark.parametrize("owner", ["target", "training"])
@pytest.mark.parametrize("control", ["boolean", "projected", "duplicate"])
def test_prepared_transfer_inputs_validate_coordinate_and_multiplicity(
    sources: tuple[Path, Path, Path],
    monkeypatch: pytest.MonkeyPatch,
    owner: str,
    control: str,
) -> None:
    repository, inputs, _ = sources
    name = "metadata-DK.json" if owner == "target" else "training-DK.json"
    captured = transfer_inputs.read_pinned
    body = document(transfer_inputs.read(inputs / "inputs" / name))
    row = body["sites"][0] if owner == "target" else next(iter(body.values()))
    if control == "boolean":
        row["coordinate"]["longitude"] = True
    elif control == "projected":
        row["coordinate"]["crs"] = "EPSG:3857"
    elif owner == "target":
        row["candidate_sample_ids"][1] = row["candidate_sample_ids"][0]
    else:
        rows = list(body.values())
        rows[1]["site_id"] = rows[0]["site_id"]

    def replace_member(path: Path, expected: object) -> bytes:
        """Retain the validator after the authenticated byte reader."""
        return (
            json.dumps(body).encode() if path.name == name else captured(path, expected)
        )

    monkeypatch.setattr(transfer_inputs, "read_pinned", replace_member)
    with pytest.raises(ValueError):
        transfer_inputs.admit_inputs(repository, inputs, replay.COUNTRIES)


@pytest.mark.parametrize(
    "control",
    [
        "unchanged",
        "foreign-coordinate",
        "coordinated-coordinate",
        "foreign-donor-coordinate",
        "missing-method",
    ],
)
def test_predict_admits_the_fixed_geometry_before_fitting(
    sources: tuple[Path, Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    outcomes: dict[str, dict[str, Any]],
    control: str,
) -> None:
    source_repository, source_inputs, source_frozen = sources
    repository, inputs = tmp_path / "repository", tmp_path / "prepared"
    shutil.copytree(source_repository, repository)
    shutil.copytree(source_inputs, inputs)
    prepared_path = inputs / "input-manifest.json"
    prepared = document(prepared_path.read_bytes())
    published_path = repository / replay.DIRECT / "manifest.json"
    published = document(published_path.read_bytes())
    if control in {"foreign-coordinate", "coordinated-coordinate"}:
        metadata_path = inputs / "inputs/metadata-DK.json"
        metadata = document(metadata_path.read_bytes())
        relocated = metadata["sites"][0]["coordinate"]
        relocated["longitude"] += 10
        metadata_path.write_bytes(transfer._encoded(metadata))
        if control == "coordinated-coordinate":
            prediction_path = repository / replay.DIRECT / "predictions-DK.json"
            fixed = document(prediction_path.read_bytes())
            for row in fixed["predictions"]:
                row["target_coordinate_input"] = relocated
            prediction_body = transfer._encoded(fixed)
            prediction_path.write_bytes(prediction_body)
            published["prediction_sha256"]["DK"] = digest(prediction_body)
    elif control == "foreign-donor-coordinate":
        training_path = inputs / "inputs/training-DK.json"
        training = document(training_path.read_bytes())
        donor = next(iter(training.values()))
        donor["coordinate"]["longitude"] += 10
        training_path.write_bytes(transfer._encoded(training))
    elif control == "missing-method":
        prediction_path = repository / replay.DIRECT / "predictions-DK.json"
        fixed = document(prediction_path.read_bytes())
        fixed["predictions"].pop()
        prediction_body = transfer._encoded(fixed)
        prediction_path.write_bytes(prediction_body)
        published["prediction_sha256"]["DK"] = digest(prediction_body)

    member_names = [
        f"inputs/{kind}-{country}.json"
        for country in replay.COUNTRIES
        for kind in ("training", "metadata")
    ]
    prepared["prepared_file_sha256"] = {
        name: digest((inputs / name).read_bytes()) for name in member_names
    }
    prepared_body = transfer._encoded(prepared)
    prepared_path.write_bytes(prepared_body)
    published_body = transfer._encoded({**published, "input_identity": prepared})
    published_path.write_bytes(published_body)
    development_path = repository / replay.DEVELOPMENT
    development = document(development_path.read_bytes())
    envelopes = {
        "input-manifest.json": digest(prepared_body),
        (replay.DIRECT / "manifest.json").as_posix(): digest(published_body),
    }
    for source in development["inputs"]:
        if source["path"] in envelopes:
            source["sha256"] = envelopes[source["path"]]
    development_body = transfer._encoded(development)
    development_path.write_bytes(development_body)
    output = tmp_path / "forecast"

    if control == "unchanged":
        result = transfer.predict(repository, inputs, output)
        assert result["countries"]["DK"]["predicted_site_bins"] == 24
        assert (output / "predictions-DK.json").read_bytes() == (
            source_frozen / "predictions-DK.json"
        ).read_bytes()
        monkeypatch.setattr(
            transfer,
            "_nordic_target_outcomes",
            lambda _root, country, _metadata, **_kwargs: outcomes[country],
        )
        score = transfer.score(
            repository,
            inputs,
            output,
            digest((output / "freeze.json").read_bytes()),
            tmp_path / "scores",
        )
        assert [row["scored_site_bins"] for row in score["countries"]] == [
            24,
            435,
            1084,
        ]
        return

    def forbid_fit(*_args: Any, **_kwargs: Any) -> Any:
        pytest.fail("Unqualified fixed geometry reached a prediction method")

    monkeypatch.setattr(transfer, "predict_spatial_baseline", forbid_fit)
    monkeypatch.setattr(transfer, "fit_spatial_model", forbid_fit)
    expected = {
        "foreign-coordinate": "prepared target geometry",
        "coordinated-coordinate": "differ from native site geometry",
        "foreign-donor-coordinate": "differ from native site geometry",
        "missing-method": "fixed prediction coverage",
    }[control]
    with pytest.raises(ValueError, match=expected):
        transfer.predict(repository, inputs, output)
    assert not output.exists()

    if control == "coordinated-coordinate":
        frozen = tmp_path / "resealed-forecasts"
        shutil.copytree(source_frozen, frozen)
        freeze_path = frozen / "freeze.json"
        freeze = document(freeze_path.read_bytes())
        freeze.update(
            selection_report_sha256=digest(development_body),
            published_fixed_manifest_sha256=digest(published_body),
            prepared_manifest_sha256=digest(prepared_body),
            prepared_file_sha256={
                country: {
                    kind: prepared["prepared_file_sha256"][
                        f"inputs/{kind}-{country}.json"
                    ]
                    for kind in ("metadata", "training")
                }
                for country in replay.COUNTRIES
            },
        )
        freeze_body = transfer._encoded(freeze)
        freeze_path.write_bytes(freeze_body)

        def forbid_outcomes(*_args: Any, **_kwargs: Any) -> Any:
            pytest.fail("A coordinated geometry replacement reached native outcomes")

        monkeypatch.setattr(transfer, "_nordic_target_outcomes", forbid_outcomes)
        scores = tmp_path / "scores"
        with pytest.raises(ValueError, match=expected):
            transfer.score(repository, inputs, frozen, digest(freeze_body), scores)
        assert not scores.exists()


@pytest.mark.parametrize(
    "coordinates,crs", [([True, 55], "EPSG:4326"), ([14, 55], "EPSG:3857")]
)
def test_raw_direct_site_geometry_refuses_invalid_declared_coordinates(
    coordinates: list[int],
    crs: str,
) -> None:
    with pytest.raises(ValueError):
        _site_coordinate(
            json.dumps({"type": "Point", "coordinates": coordinates, "crs": crs})
        )
    assert _site_coordinate('{"type":"Point","coordinates":[14,55]}').longitude == 14


@pytest.mark.parametrize(
    "control",
    [
        "candidate",
        "row-country",
        "read-flag",
        "training",
        "geometry",
        "census",
        "duplicate-refusal",
        "missing-row",
        "fixed-geometry",
    ],
)
def test_resealed_fold_change_fails_before_any_outcome_access(
    sources: tuple[Path, Path, Path],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    control: str,
) -> None:
    repository, inputs, frozen = sources
    freeze = document((frozen / "freeze.json").read_bytes())
    country = "NO" if control == "duplicate-refusal" else "DK"
    name = f"predictions-{country}.json"
    payload = document((frozen / name).read_bytes())
    prediction = payload["predictions"][0]
    if control == "candidate":
        prediction["candidate"] = "other"
    elif control == "row-country":
        prediction["country"] = "FI"
    elif control == "read-flag":
        prediction["target_pollen_counts_read"] = True
    elif control == "training":
        prediction["training_site_ids"][0] = prediction["training_site_ids"][-1]
    elif control == "geometry":
        prediction["target_coordinate_input"] = {"latitude": 60, "longitude": 14}
    elif control == "census":
        freeze["countries"][country]["candidate_site_bins"] += 1
    elif control == "duplicate-refusal":
        payload["refusals"].append(payload["refusals"][0])
        freeze["countries"][country]["refused_site_bins"] += 1
    elif control == "missing-row":
        payload["predictions"].pop()
        freeze["countries"][country]["predicted_site_bins"] -= 1
    payload_body = transfer._encoded(payload)
    freeze["prediction_sha256"][country] = digest(payload_body)
    freeze_body = transfer._encoded(freeze)
    captured = transfer_inputs.read_pinned

    def replace_member(path: Path, expected: object) -> bytes:
        if path == frozen / name:
            assert expected == digest(payload_body)
            return payload_body
        if path == frozen / "freeze.json":
            assert expected == digest(freeze_body)
            return freeze_body
        original = captured(path, expected)
        if control == "fixed-geometry" and path == repository / replay.DIRECT / name:
            fixed = document(original)
            fixed["predictions"][0]["target_coordinate_input"]["longitude"] += 1
            return transfer._encoded(fixed)
        return original

    def forbid_read(*_args: Any, **_kwargs: Any) -> Any:
        pytest.fail("An invalid prediction reached the protected outcome reader")

    monkeypatch.setattr(transfer, "read_pinned", replace_member)
    if control == "fixed-geometry":
        monkeypatch.setattr(transfer_inputs, "read_pinned", replace_member)
    monkeypatch.setattr(transfer, "_nordic_target_outcomes", forbid_read)
    output = tmp_path / "scored"
    with pytest.raises(ValueError, match="Nordic"):
        transfer.score(repository, inputs, frozen, digest(freeze_body), output)
    assert not output.exists()


@pytest.fixture(scope="module")
def outcomes(
    sources: tuple[Path, Path, Path],
) -> dict[str, dict[str, Any]]:
    repository, inputs, _ = sources
    admitted = transfer_inputs.admit_inputs(repository, inputs, replay.COUNTRIES)
    return {
        code: _nordic_target_outcomes(
            ROOT / replay.RELATIONAL,
            code,
            prepared.metadata,
            prepared_file_sha256=admitted.prepared["relational_file_sha256"],
        )
        for code, prepared in admitted.countries.items()
    }


@pytest.mark.parametrize("control", ["missing-unscored", "extra-unscored", "empty"])
def test_failed_score_can_retry_at_same_path_and_preserves_published_bytes(
    sources: tuple[Path, Path, Path],
    outcomes: dict[str, dict[str, Any]],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    control: str,
) -> None:
    repository, inputs, frozen = sources
    changed = deepcopy(outcomes["NO"])
    cells = changed["sites"]
    zero = next(key for key, cell in cells.items() if cell["closed_nisp"] == 0)
    if control == "missing-unscored":
        del cells[zero]
    elif control == "extra-unscored":
        cells[f"{zero}:31"] = cells[zero]
    else:
        for cell in cells.values():
            cell["counts"] = dict.fromkeys(cell["counts"], 0)
            cell["closed_nisp"] = 0
    output = tmp_path / "score"
    freeze_pin = digest((frozen / "freeze.json").read_bytes())
    monkeypatch.setattr(
        transfer,
        "_nordic_target_outcomes",
        lambda _root, code, _metadata, **_kwargs: (
            changed if code == "NO" else outcomes[code]
        ),
    )
    with pytest.raises(ValueError, match="sealed outcome population|no scored sites"):
        transfer.score(repository, inputs, frozen, freeze_pin, output)
    assert not output.exists() and not list(tmp_path.iterdir())
    monkeypatch.setattr(
        transfer,
        "_nordic_target_outcomes",
        lambda _root, code, _metadata, **_kwargs: outcomes[code],
    )
    report = transfer.score(repository, inputs, frozen, freeze_pin, output)
    assert [row["scored_site_bins"] for row in report["countries"]] == [24, 435, 1084]
    published = {path.name: path.read_bytes() for path in output.iterdir()}
    assert (
        published["paired-scores.csv"]
        == (ROOT / TRANSFER / "paired-scores.csv").read_bytes()
    )
    with pytest.raises(ValueError, match="must be absent"):
        transfer.score(repository, inputs, frozen, freeze_pin, output)
    assert {path.name: path.read_bytes() for path in output.iterdir()} == published
