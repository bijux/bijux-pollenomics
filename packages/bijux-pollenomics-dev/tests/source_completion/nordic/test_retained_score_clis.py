"""Check fixed scoring routes and retained frozen score replays."""

from __future__ import annotations

import csv
import gzip
import hashlib
import importlib.util
import json
from pathlib import Path
import runpy
import sys
import tempfile
from types import ModuleType, SimpleNamespace

import pytest

from bijux_pollenomics_dev.source_completion import (
    nordic_author_target_pollen as scoring,
)
from bijux_pollenomics_dev.source_completion.nordic import (
    nordic_heldout_scores,
    swedish_author_scores,
    swedish_core_scores,
    swedish_lake_scores,
)
from bijux_pollenomics_dev.source_completion.nordic.score_execution import (
    score_to_artifacts,
)

ROUTES = (
    nordic_heldout_scores,
    swedish_author_scores,
    swedish_lake_scores,
    swedish_core_scores,
)


def _write_json(path: Path, value: dict[str, object]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, sort_keys=True), encoding="utf-8")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_gzip(path: Path, value: dict[str, object]) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(json.dumps(value).encode(), mtime=0))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fixture_repository(tmp_path: Path, route: ModuleType) -> Path:
    repository = tmp_path / "repository"
    (repository / "artifacts").mkdir(parents=True)
    source = repository / route.SOURCE
    source.parent.mkdir(parents=True)
    source.write_text("# fake source; never executed\n", encoding="utf-8")
    prepared = repository / route.PREPARED
    countries = ("DK", "FI", "NO") if route is nordic_heldout_scores else ("SE",)
    axis = [f"taxon-{index}" for index in range(31)]
    produced: dict[str, str] = {}
    predictions: dict[str, str] = {}
    for country in countries:
        profiles: tuple[tuple[str, dict[str, object]], ...] = (
            ("inputs/metadata", {"country": country, "sites": []}),
            ("inputs/training", {"country": country}),
            ("sealed-outcomes/outcomes", {"country": country}),
        )
        for prefix, body in profiles:
            relative = f"{prefix}-{country}.json.gz"
            produced[relative] = _write_gzip(prepared / relative, body)
        relative = f"predictions/predictions-{country}.json.gz"
        predictions[country] = _write_gzip(
            prepared / relative,
            {
                "country": country,
                "axis": axis,
                "predictions": [
                    {"country": country, "target_pollen_counts_read": False}
                ],
                "refusals": [],
            },
        )
    manifest: dict[str, object] = {
        "axis": axis,
        "produced_file_sha256": produced,
        "target_outcomes_in_prediction_inputs": False,
    }
    if route in (swedish_lake_scores, swedish_core_scores):
        protocol_sha = _write_json(
            prepared / "protocol.json",
            {
                "fixed_methods": [
                    "training_mean",
                    "nearest_site",
                    "inverse_distance_squared",
                ]
            },
        )
        manifest["protocol_sha256"] = protocol_sha
    manifest_sha = _write_json(prepared / "input-manifest.json", manifest)
    if route in (swedish_lake_scores, swedish_core_scores):
        _write_json(
            prepared / "prediction-freeze.json",
            {
                "schema_version": (
                    "swedish-lake-pollen-prediction-freeze.v1"
                    if route is swedish_lake_scores
                    else "swedish-neotoma-pollen-prediction-freeze.v1"
                ),
                "prediction_file": "predictions/predictions-SE.json.gz",
                "prediction_sha256": predictions["SE"],
                "prepared_input_manifest_sha256": manifest_sha,
                "protocol_sha256": manifest["protocol_sha256"],
                "training_sha256": produced["inputs/training-SE.json.gz"],
                **(
                    {"metadata_sha256": produced["inputs/metadata-SE.json.gz"]}
                    if route is swedish_lake_scores
                    else {}
                ),
                "target_pollen_counts_read_by_predictor": False,
            },
        )
    return repository


def _fake_source(
    monkeypatch: pytest.MonkeyPatch,
    repository: Path,
    route: ModuleType,
    calls: list[str],
) -> None:
    source = repository / route.SOURCE
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda module: SimpleNamespace(origin=str(source)),
    )

    def fake_run(module: str, *, run_name: str) -> None:
        assert run_name == "__main__"
        expected = [
            str(source),
            "score",
            "--prepared",
            str(repository / route.PREPARED),
            "--predictions",
            str(repository / route.PREPARED / "predictions"),
            "--output",
            str(repository / "artifacts/source-products"),
        ]
        if route in (swedish_lake_scores, swedish_core_scores):
            expected += [
                "--freeze-sha256",
                hashlib.sha256(
                    (
                        repository / route.PREPARED / "prediction-freeze.json"
                    ).read_bytes()
                ).hexdigest(),
                "--retained-hellinger",
            ]
        assert sys.argv == expected
        calls.append(module)
        destination = repository / "artifacts/source-products"
        destination.mkdir()
        for name in (
            "coverage.csv",
            "report.json",
            "scores.csv",
            "site-scores.csv",
            "taxon-diagnostics.csv",
        ):
            (destination / name).write_bytes(b"fixture score output\n")

    monkeypatch.setattr(runpy, "run_module", fake_run)


@pytest.mark.parametrize("route", ROUTES)
def test_only_score_stage_and_fixed_source_pair(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: ModuleType
) -> None:
    repository = fixture_repository(tmp_path, route)
    calls: list[str] = []
    _fake_source(monkeypatch, repository, route, calls)
    old = sys.argv
    assert (
        route.main(
            [
                "--repository",
                str(repository),
                "--output",
                str(repository / "artifacts/source-products"),
            ]
        )
        == 0
    )
    assert sys.argv is old
    assert calls == [
        str(route.SOURCE)
        .removeprefix("packages/bijux-pollenomics-dev/src/")
        .removesuffix(".py")
        .replace("/", ".")
    ]
    assert len(list((repository / "artifacts/source-products").iterdir())) == 5


def test_refuses_crossed_source_and_cohort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    route = swedish_author_scores
    repository = fixture_repository(tmp_path, route)
    monkeypatch.setattr(
        runpy, "run_module", lambda *a, **k: pytest.fail("source entered")
    )
    with pytest.raises(ValueError, match="do not match"):
        score_to_artifacts(
            repository,
            repository / "artifacts/source-products",
            swedish_lake_scores.SOURCE,
            route.PREPARED,
        )


@pytest.mark.parametrize(
    "mode",
    (
        "extra_prediction",
        "wrong_country",
        "changed_metadata",
        "changed_outcome",
        "target_read",
        "freeze_mismatch",
        "protocol_mismatch",
    ),
)
def test_refuses_crossed_or_unfrozen_inputs_before_source(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    route = swedish_lake_scores
    repository = fixture_repository(tmp_path, route)
    prepared = repository / route.PREPARED
    prediction = prepared / "predictions/predictions-SE.json.gz"
    if mode == "extra_prediction":
        (prediction.parent / "predictions-NO.json.gz").write_bytes(b"foreign")
    elif mode in ("wrong_country", "target_read"):
        payload = json.loads(gzip.decompress(prediction.read_bytes()))
        if mode == "wrong_country":
            payload["country"] = "NO"
        else:
            payload["predictions"][0]["target_pollen_counts_read"] = True
        _write_gzip(prediction, payload)
    elif mode == "changed_metadata":
        (prepared / "inputs/metadata-SE.json.gz").write_bytes(b"changed")
    elif mode == "changed_outcome":
        (prepared / "sealed-outcomes/outcomes-SE.json.gz").write_bytes(b"changed")
    elif mode == "freeze_mismatch":
        value = json.loads((prepared / "prediction-freeze.json").read_bytes())
        value["prediction_sha256"] = "0" * 64
        _write_json(prepared / "prediction-freeze.json", value)
    else:
        (prepared / "protocol.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(
        runpy, "run_module", lambda *a, **k: pytest.fail("source entered")
    )
    with pytest.raises(ValueError):
        route.run(repository, repository / "artifacts/source-products")


@pytest.mark.parametrize(
    "mode", ("outside", "existing", "relative", "symlink", "source_origin")
)
def test_destination_and_module_origin_guard(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    route = swedish_core_scores
    repository = fixture_repository(tmp_path, route)
    output = repository / "artifacts/source-products"
    if mode == "outside":
        output = tmp_path / "outside"
    elif mode == "existing":
        output.mkdir()
    elif mode == "relative":
        output = Path("artifacts/source-products")
    elif mode == "symlink":
        output.symlink_to(tmp_path, target_is_directory=True)
    elif mode == "source_origin":
        monkeypatch.setattr(
            importlib.util,
            "find_spec",
            lambda module: SimpleNamespace(origin=str(repository / "foreign.py")),
        )
    monkeypatch.setattr(
        runpy, "run_module", lambda *a, **k: pytest.fail("source entered")
    )
    with pytest.raises(ValueError):
        route.run(repository, output)


def test_source_refusal_restores_argv(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    route = nordic_heldout_scores
    repository = fixture_repository(tmp_path, route)
    monkeypatch.setattr(
        importlib.util,
        "find_spec",
        lambda module: SimpleNamespace(origin=str(repository / route.SOURCE)),
    )
    monkeypatch.setattr(
        runpy,
        "run_module",
        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("source refusal")),
    )
    old = sys.argv
    with pytest.raises(RuntimeError, match="source refusal"):
        route.run(repository, repository / "artifacts/source-products")
    assert sys.argv is old


@pytest.mark.parametrize("route", [swedish_core_scores, swedish_lake_scores])
def test_real_scorer_rejects_each_input_swapped_after_wrapper_validation(
    tmp_path: Path, route: ModuleType
) -> None:
    repository = fixture_repository(tmp_path, route)
    prepared = repository / route.PREPARED
    freeze = (prepared / "prediction-freeze.json").read_bytes()
    digest = hashlib.sha256(freeze).hexdigest()
    metadata = prepared / "inputs/metadata-SE.json.gz"
    metadata.write_bytes(b"replaced after wrapper validated")
    with pytest.raises(ValueError, match="target metadata changed"):
        scoring.score(
            prepared,
            prepared / "predictions",
            repository / "artifacts/result",
            ("SE",),
            expected_freeze_sha256=digest,
        )
    assert not (repository / "artifacts/result").exists()


@pytest.mark.parametrize(
    "filename, message",
    [
        ("prediction-freeze.json", "prediction freeze changed"),
        ("input-manifest.json", "frozen input manifest changed"),
        ("predictions/predictions-SE.json.gz", "frozen prediction changed"),
        ("sealed-outcomes/outcomes-SE.json.gz", "sealed target outcomes changed"),
    ],
)
def test_real_scorer_rejects_mutated_snapshots(
    tmp_path: Path, filename: str, message: str
) -> None:
    repository = fixture_repository(tmp_path, swedish_core_scores)
    prepared = repository / swedish_core_scores.PREPARED
    freeze = (prepared / "prediction-freeze.json").read_bytes()
    digest = hashlib.sha256(freeze).hexdigest()
    (prepared / filename).write_bytes(b"changed")
    with pytest.raises(
        ValueError,
        match=message,
    ):
        scoring.score(
            prepared,
            prepared / "predictions",
            repository / "artifacts/result",
            ("SE",),
            expected_freeze_sha256=digest,
        )
    assert not (repository / "artifacts/result").exists()


def test_metadata_with_null_explicit_pin_is_rejected(tmp_path: Path) -> None:
    route = swedish_core_scores
    repository = fixture_repository(tmp_path, route)
    freeze = repository / route.PREPARED / "prediction-freeze.json"
    value = json.loads(freeze.read_bytes())
    value["metadata_sha256"] = None
    freeze.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="freeze"):
        route.run(repository, repository / "artifacts/source-products")


def test_lake_explicit_pin_is_required(tmp_path: Path) -> None:
    route = swedish_lake_scores
    repository = fixture_repository(tmp_path, route)
    freeze = repository / route.PREPARED / "prediction-freeze.json"
    value = json.loads(freeze.read_bytes())
    del value["metadata_sha256"]
    freeze.write_text(json.dumps(value))
    with pytest.raises(ValueError, match="freeze"):
        route.run(repository, repository / "artifacts/source-products")


@pytest.mark.parametrize(
    "route,module_name",
    [
        (swedish_core_scores, "swedish_neotoma_holdout"),
        (swedish_lake_scores, "swedish_lake_transfer"),
    ],
)
def test_wrapper_to_real_cli_refuses_metadata_swap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, route: ModuleType, module_name: str
) -> None:
    import importlib
    import importlib.util
    import runpy
    from types import SimpleNamespace

    module = importlib.import_module(
        "bijux_pollenomics_dev.source_completion." + module_name
    )
    repository = fixture_repository(tmp_path, route)
    source = repository / route.SOURCE
    monkeypatch.setattr(
        importlib.util, "find_spec", lambda _: SimpleNamespace(origin=str(source))
    )
    fake_freeze = (repository / route.PREPARED / "prediction-freeze.json").read_bytes()
    monkeypatch.setattr(
        scoring,
        "RETAINED_HELLINGER_FREEZES",
        frozenset({hashlib.sha256(fake_freeze).hexdigest()}),
    )

    def swap_and_execute(name: str, *, run_name: str) -> None:
        assert name.endswith(module_name) and run_name == "__main__"
        (repository / route.PREPARED / "inputs/metadata-SE.json.gz").write_bytes(
            b"swapped"
        )
        module.main()

    monkeypatch.setattr(runpy, "run_module", swap_and_execute)
    with pytest.raises(ValueError, match="target metadata changed"):
        route.run(repository, repository / "artifacts/result")
    assert not (repository / "artifacts/result").exists()


@pytest.mark.parametrize(
    "route, sites, rows",
    [(swedish_core_scores, 1, 66), (swedish_lake_scores, 3, 189)],
)
def test_retained_frozen_cohort_scores_through_real_cli(
    route: ModuleType, sites: int, rows: int
) -> None:
    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    prepared = repository / route.PREPARED
    freeze = json.loads((prepared / "prediction-freeze.json").read_bytes())
    with tempfile.TemporaryDirectory(
        prefix="nordic-frozen-replay-", dir=repository / "artifacts"
    ) as workspace:
        output = Path(workspace) / "source-products"
        route.run(repository, output)
        assert {path.name for path in output.iterdir()} == {
            "coverage.csv",
            "report.json",
            "scores.csv",
            "site-scores.csv",
            "taxon-diagnostics.csv",
        }
        for filename in (
            "coverage.csv",
            "report.json",
            "scores.csv",
            "site-scores.csv",
            "taxon-diagnostics.csv",
        ):
            assert (output / filename).read_bytes() == (
                prepared / filename
            ).read_bytes()
        report = json.loads((output / "report.json").read_bytes())
        assert report["score_rows"] == rows
        assert report["site_score_rows"] == 3 * sites
        assert report["taxon_diagnostic_rows"] == 93
        assert report["country_source_denominators"]["SE"]["sites"] == sites
        assert (
            report["input_manifest_sha256"] == freeze["prepared_input_manifest_sha256"]
        )
        assert report["prediction_sha256"]["SE"] == freeze["prediction_sha256"]
        with (output / "scores.csv").open(newline="", encoding="utf-8") as stream:
            scored = list(csv.DictReader(stream))
        assert len(scored) == rows
        assert len({row["site_id"] for row in scored}) == sites
        assert {row["prediction_sha256"] for row in scored} == {
            freeze["prediction_sha256"]
        }
        assert {row["method"] for row in scored} == {
            "training_mean",
            "nearest_site",
            "inverse_distance_squared",
        }


def test_historical_profile_requires_one_of_the_retained_freezes(
    tmp_path: Path,
) -> None:
    for identity in (None, "0" * 64):
        with pytest.raises(ValueError, match="recognized historical freeze"):
            scoring.score(
                tmp_path,
                tmp_path,
                tmp_path / "output",
                ("SE",),
                expected_freeze_sha256=identity,
                retained_hellinger=True,
            )
    assert not (tmp_path / "output").exists()


def test_default_scoring_keeps_stable_hellinger_arithmetic() -> None:
    from inspect import signature
    from math import inf, nextafter

    from bijux_pollenomics.analysis.lra_validation.metrics import hellinger_distance

    assert signature(scoring.score).parameters["retained_hellinger"].default is False
    x = 0.125
    y = nextafter(x, inf)
    predicted = {"a": x, "b": 1 - x}
    observed = {"a": y, "b": 1 - y}
    assert hellinger_distance(predicted, observed) > 0
    assert (
        hellinger_distance(
            predicted, observed, arithmetic_profile="source-compatible-22c6e480"
        )
        == 0
    )


@pytest.mark.parametrize(
    "cohort,site,method",
    [
        ("swedish-lake-transfer", "neotoma:site:28866", "nearest_site"),
        ("swedish-neotoma-holdout", "neotoma:site:28874", "training_mean"),
    ],
)
def test_direct_scoring_of_new_freeze_uses_stable_profile_and_retained_mode_refuses(
    tmp_path: Path, cohort: str, site: str, method: str
) -> None:
    import shutil

    from bijux_pollenomics.analysis.lra_validation.metrics import hellinger_distance

    repository = next(
        parent
        for parent in Path(__file__).resolve().parents
        if (parent / "packages/bijux-pollenomics/pyproject.toml").is_file()
    )
    original = repository / "docs/report/regions/nordic" / cohort
    prepared = tmp_path / "new-freeze"
    shutil.copytree(original, prepared)
    freeze = prepared / "prediction-freeze.json"
    historical_identity = hashlib.sha256(freeze.read_bytes()).hexdigest()
    freeze.write_bytes(freeze.read_bytes() + b" ")
    new_identity = hashlib.sha256(freeze.read_bytes()).hexdigest()

    with pytest.raises(ValueError, match="recognized historical freeze"):
        scoring.score(
            prepared,
            prepared / "predictions",
            tmp_path / "refused",
            ("SE",),
            expected_freeze_sha256=new_identity,
            retained_hellinger=True,
        )
    with pytest.raises(ValueError, match="prediction freeze changed"):
        scoring.score(
            prepared,
            prepared / "predictions",
            tmp_path / "spoofed",
            ("SE",),
            expected_freeze_sha256=historical_identity,
            retained_hellinger=True,
        )
    assert not (tmp_path / "refused").exists()
    assert not (tmp_path / "spoofed").exists()

    output = tmp_path / "stable"
    scoring.score(
        prepared,
        prepared / "predictions",
        output,
        ("SE",),
        expected_freeze_sha256=new_identity,
    )
    predictions = json.loads(
        gzip.decompress((prepared / "predictions/predictions-SE.json.gz").read_bytes())
    )
    outcomes = json.loads(
        gzip.decompress((prepared / "sealed-outcomes/outcomes-SE.json.gz").read_bytes())
    )
    prediction = next(
        row
        for row in predictions["predictions"]
        if row["site_id"] == site and row["bin_id"] == 0 and row["method"] == method
    )
    outcome = outcomes[f"SE:{site}"]["0"]
    observed = {
        name: count / outcome["closed_nisp"]
        for name, count in outcome["counts"].items()
    }
    stable = hellinger_distance(prediction["fractions"], observed)
    old = hellinger_distance(
        prediction["fractions"],
        observed,
        arithmetic_profile="source-compatible-22c6e480",
    )
    assert stable != old
    with (output / "scores.csv").open(newline="", encoding="utf-8") as stream:
        result = next(
            row
            for row in csv.DictReader(stream)
            if row["site_id"] == site
            and row["bin_id"] == "0"
            and row["method"] == method
        )
    assert float(result["hellinger_distance"]) == stable
