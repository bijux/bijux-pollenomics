"""Check the represented fold graph against the actual Lean checker."""

from concurrent.futures import ProcessPoolExecutor
import copy
import hashlib
from multiprocessing import active_children, get_context
import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.nordic.spatial_separation import (
    certificate,
    checked_certificate,
)


def test_exact_distance_certificate_and_refusals() -> None:
    """Ties are admitted, while altered cross-fold distances are rejected."""
    checker = os.environ.get("BIJUX_LRA_SPATIAL_SEPARATION_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_SPATIAL_SEPARATION_CHECKER is not configured")
    names = ["a", "b", "c", "d"]
    folds = {"a": 0, "b": 1, "c": 2, "d": 0}
    distances = {
        ("a", "b"): 2.0,
        ("a", "c"): 3.0,
        ("a", "d"): 0.5,
        ("b", "c"): 4.0,
        ("b", "d"): 2.0,
        ("c", "d"): 2.0,
    }
    payload, scale = certificate(names, folds, distances, ["a", "b", "c"])
    assert payload["threshold"] == 2 * scale
    checked_certificate(Path(checker), payload)
    altered = copy.deepcopy(payload)
    altered["edges"][-1]["distance"] -= 1
    with pytest.raises(ValueError, match="not accepted"):
        checked_certificate(Path(checker), altered)
    with pytest.raises(ValueError, match="identical and unique"):
        certificate(names + ["a"], folds, distances, ["a", "b", "c"])
    with pytest.raises(ValueError, match="distinct folds"):
        certificate(names, folds, distances, ["a", "b", "d"])
    with pytest.raises(ValueError, match="each unordered pair"):
        certificate(names, folds, dict(list(distances.items())[:-1]), ["a", "b", "c"])
    with pytest.raises(ValueError, match="at most 128"):
        certificate([str(index) for index in range(129)], {}, {}, [])
    with pytest.raises(ValueError, match="finite and positive"):
        certificate(
            names, folds, distances | {("a", "b"): float("nan")}, ["a", "b", "c"]
        )


def test_trial_identity_tie_and_prediction_receipts() -> None:
    """Reject missing/aliased trials and bind fingerprints to their actual keys."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        _match_trials,
        _prediction_receipt,
        _scores,
    )

    first = {
        "target_site_id": "a",
        "bin_id": 1,
        "candidate": "x",
        "inner_fold": 1,
        "status": "scored",
        "mae_fraction": 0.1,
    }
    second = {
        "target_site_id": "b",
        "bin_id": 1,
        "candidate": "x",
        "inner_fold": 2,
        "status": "scored",
        "mae_fraction": 0.2,
    }
    rows = [first, second]
    _match_trials(rows, rows[::-1], rows, 2)
    with pytest.raises(ValueError, match="identities changed"):
        _match_trials(rows, rows, rows[:1], 2)
    with pytest.raises(ValueError, match="duplicate identity"):
        _match_trials(rows, rows, [first, first], 2)
    with pytest.raises(ValueError, match="canonical integer"):
        _match_trials(rows, rows, [dict(first, bin_id=1.5), second], 2)
    with pytest.raises(ValueError, match="canonical integer"):
        _match_trials(rows, rows, [dict(first, bin_id="01"), second], 2)
    captured = [("a" * 64, 0.1), ("b" * 64, 0.2)]
    receipt = _prediction_receipt(rows, captured)
    assert receipt == _prediction_receipt(rows[::-1], captured[::-1])
    assert receipt != _prediction_receipt(rows, [("b" * 64, 0.1), ("a" * 64, 0.2)])
    with pytest.raises(ValueError, match="score differs"):
        _prediction_receipt(rows, [("a" * 64, 0.2), ("b" * 64, 0.2)])
    tied = [dict(first, candidate=f"candidate-{index}") for index in range(12)]
    with pytest.raises(ValueError, match="tied"):
        _scores(tied)


@pytest.mark.timeout(900)
def test_retained_source_with_compiled_checker() -> None:
    """Replay actual predictions and score identities for both fixed designs."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        CURRENT_REPLAY_MODEL_SHA256,
        CURRENT_REPLAY_SCORE_PINS,
        EXACT_AGE_REPLAY_IMPORT_PINS,
        PINS,
        inspect_source,
    )

    checker = os.environ.get("BIJUX_LRA_SPATIAL_SEPARATION_CHECKER")
    if not checker:
        pytest.skip("BIJUX_LRA_SPATIAL_SEPARATION_CHECKER is not configured")
    root = Path(__file__).resolve().parents[5]
    result = inspect_source(root, Path(checker), parallel_replay=True)
    assert result["source_pins"] == PINS
    assert "historical reference" in result["source_pins_scope"]
    assert result["live_replay_import_pins"] == EXACT_AGE_REPLAY_IMPORT_PINS
    assert result["live_replay_score_pins"] == CURRENT_REPLAY_SCORE_PINS
    assert result["selected_model_file_sha256"] == CURRENT_REPLAY_MODEL_SHA256
    assert "not attestation of already-loaded code" in result["scope"]
    assert result["retained_pollen_deviance_profile"] == "source-compatible-f2c3fd6d"
    countries = result["countries"]
    assert sum(value["trials"] for value in countries.values()) == 40932
    for country in ("DK", "FI", "NO"):
        panel = countries[country]
        assert panel["original_predictions"] == panel["trials"]
        assert panel["new_predictions"] == panel["trials"]
        assert len(panel["original_prediction_receipt"]) == 64
        assert len(panel["new_prediction_receipt"]) == 64
        assert len(panel["original_fold_receipt"]) == 64
        assert len(panel["new_fold_receipt"]) == 64
    panel = countries["NO"]
    assert min(panel["old_scores"], key=panel["old_scores"].get) != min(
        panel["new_scores"], key=panel["new_scores"].get
    )


def test_replay_processes_exit_after_worker_refusal() -> None:
    """A refused fold must propagate without leaving either replay worker active."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        _replay_pair,
    )

    previous_children = set(active_children())
    with (
        pytest.raises(
            ValueError, match="target physical site remains in its training fold"
        ),
        ProcessPoolExecutor(max_workers=2, mp_context=get_context("spawn")) as executor,
    ):
        _replay_pair("DK", [], {}, {}, executor=executor)
    assert set(active_children()) <= previous_children


def test_wrong_checkout_is_refused(tmp_path: Path) -> None:
    """Do not join one checkout's inputs to a different loaded consumer."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        inspect_source,
    )

    with pytest.raises(ValueError, match="loaded consumer owner"):
        inspect_source(tmp_path, tmp_path / "unused-checker")


@pytest.mark.parametrize(
    "relative", ["contracts.py", "spatial/counts.py", "spatial/model.py", "metrics.py"]
)
def test_selected_owner_bytes_are_pinned(
    monkeypatch: pytest.MonkeyPatch, relative: str
) -> None:
    """A changed executed-owner file must fail source admission before the run."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        ANALYSIS,
        PINS,
        _snapshots,
    )

    root = Path(__file__).resolve().parents[5]
    target = (root / (ANALYSIS + relative)).resolve()
    assert ANALYSIS + relative in PINS
    original = Path.read_bytes

    def changed(path: Path) -> bytes:
        value = original(path)
        return value + b"\n" if path.resolve() == target else value

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="producer changed"):
        _snapshots(root)


@pytest.mark.parametrize(
    "relative", ["nordic_direct_pollen.py", "nordic/prediction_scope.py"]
)
def test_current_direct_pollen_producer_bytes_are_pinned(
    monkeypatch: pytest.MonkeyPatch, relative: str
) -> None:
    """A changed current producer cannot inherit a previous source receipt."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        DEV,
        _snapshots,
    )

    root = Path(__file__).resolve().parents[5]
    target = (root / DEV / relative).resolve()
    original = Path.read_bytes

    def changed(path: Path) -> bytes:
        value = original(path)
        return value + b"\n" if path.resolve() == target else value

    monkeypatch.setattr(Path, "read_bytes", changed)
    with pytest.raises(ValueError, match="producer changed"):
        _snapshots(root)


def test_exact_age_replay_pins_match_source_bytes() -> None:
    """Bind the qualified replay to the producer files actually under test."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        EXACT_AGE_REPLAY_IMPORT_PINS,
    )

    root = Path(__file__).resolve().parents[5]
    assert {
        name: hashlib.sha256((root / name).read_bytes()).hexdigest()
        for name in EXACT_AGE_REPLAY_IMPORT_PINS
    } == EXACT_AGE_REPLAY_IMPORT_PINS


def test_replay_refuses_mixed_import_generations() -> None:
    """Keep the exact historical and qualified current import pairs separate."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        CURRENT_REPLAY_IMPORT_PINS,
        CURRENT_REPLAY_MODEL_SHA256,
        CURRENT_REPLAY_SCORE_PINS,
        PINS,
        PREVIOUS_REPLAY_IMPORT_PINS,
        _verify_source_pins,
    )

    live = PINS | CURRENT_REPLAY_SCORE_PINS
    _verify_source_pins(live)
    _verify_source_pins(live | PREVIOUS_REPLAY_IMPORT_PINS)
    _verify_source_pins(live | CURRENT_REPLAY_IMPORT_PINS)
    model = next(name for name in PINS if name.endswith("spatial/model.py"))
    _verify_source_pins(
        live | CURRENT_REPLAY_IMPORT_PINS | {model: CURRENT_REPLAY_MODEL_SHA256}
    )
    with pytest.raises(ValueError, match="producer changed"):
        _verify_source_pins(live | CURRENT_REPLAY_IMPORT_PINS | {model: "0" * 64})
    for imports in (PREVIOUS_REPLAY_IMPORT_PINS, CURRENT_REPLAY_IMPORT_PINS):
        for name, digest in imports.items():
            with pytest.raises(ValueError, match="producer changed"):
                _verify_source_pins(live | {name: digest})
        for name in imports:
            with pytest.raises(ValueError, match="producer changed"):
                _verify_source_pins(live | (imports | {name: "0" * 64}))
    with pytest.raises(ValueError, match="producer changed"):
        _verify_source_pins(PINS | CURRENT_REPLAY_IMPORT_PINS)


def test_replay_refuses_changed_runtime_declarations(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A source-pinned replay still needs the retained imported taxon axis."""
    from bijux_pollenomics_dev.source_completion import nordic_direct_pollen
    from bijux_pollenomics_dev.source_completion import (
        nordic_pollen_development as study,
    )
    from bijux_pollenomics_dev.source_completion.nordic import (
        prediction_scope,
    )
    from bijux_pollenomics_dev.source_completion.nordic import (
        spatial_selection_account as account,
    )

    taxa = prediction_scope.TAXA[::-1]
    for module in (study, nordic_direct_pollen, prediction_scope):
        monkeypatch.setattr(module, "TAXA", taxa)
    with pytest.raises(
        ValueError, match="loaded development replay declarations differ"
    ):
        account._check_owners(Path(__file__).resolve().parents[5])


def test_alternate_loaded_owner_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """Reject a loaded fold owner from outside the selected checkout."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        _check_owners,
        runtime,
    )

    monkeypatch.setattr(runtime, "Fold", lambda *args: None)
    with pytest.raises(ValueError, match="loaded consumer owner"):
        _check_owners(Path(__file__).resolve().parents[5])


def test_checker_mutation_between_countries_is_refused(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """All country certificates must use the same endpoint-checked executable."""
    import csv
    import gzip
    import io

    from bijux_pollenomics_dev.source_completion.nordic import (
        spatial_selection_account as account,
    )

    root = Path(__file__).resolve().parents[5]
    source = gzip.decompress(
        (root / (account.REPORT + "trial-scores.csv.gz")).read_bytes()
    )
    ledger = list(csv.DictReader(io.StringIO(source.decode())))
    checker = tmp_path / "checker"
    checker.write_bytes(b"first")
    calls = 0

    def changed_checker(_path: Path, _certificate: object) -> None:
        nonlocal calls
        calls += 1
        if calls == 2:
            checker.write_bytes(b"second")

    def stub_replay(
        country: str, _profiles: object, folds: dict[str, int]
    ) -> tuple[list[dict[str, object]], list[tuple[str, float]], str]:
        rows: list[dict[str, object]] = []
        captured: list[tuple[str, float]] = []
        for row in ledger:
            if row["outer_country"] != country:
                continue
            item: dict[str, object] = dict(row)
            item["inner_fold"] = folds[row["target_site_id"]] + 1
            item["mae_fraction"] = float(row["mae_fraction"])
            item["training_sites"] = int(row["training_sites"])
            rows.append(item)
            captured.append(("0" * 64, float(row["mae_fraction"])))
        return rows, captured, "0" * 64

    monkeypatch.setattr(account, "checked_certificate", changed_checker)
    monkeypatch.setattr(account, "_run", stub_replay)
    with pytest.raises(ValueError, match="checker changed during replay"):
        account.inspect_source(root, checker)
    assert calls == 3


def test_receipt_qualifies_selected_model_file_not_loaded_code(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Check receipt wording with synthetic replay results, not a checker proof."""
    import csv
    import gzip
    import io

    from bijux_pollenomics_dev.source_completion.nordic import (
        spatial_selection_account as account,
    )

    root = Path(__file__).resolve().parents[5]
    raw = gzip.decompress(
        (root / (account.REPORT + "trial-scores.csv.gz")).read_bytes()
    )
    ledger = list(csv.DictReader(io.StringIO(raw.decode())))
    checker = tmp_path / "checker"
    checker.write_bytes(b"controlled-checker")

    def stub_replay(
        country: str, _profiles: object, folds: dict[str, int]
    ) -> tuple[list[dict[str, object]], list[tuple[str, float]], str]:
        rows: list[dict[str, object]] = []
        captured: list[tuple[str, float]] = []
        for row in ledger:
            if row["outer_country"] != country:
                continue
            item: dict[str, object] = dict(row)
            item["inner_fold"] = folds[row["target_site_id"]] + 1
            item["mae_fraction"] = float(row["mae_fraction"])
            item["training_sites"] = int(row["training_sites"])
            rows.append(item)
            captured.append(("0" * 64, float(row["mae_fraction"])))
        return rows, captured, "0" * 64

    monkeypatch.setattr(account, "checked_certificate", lambda *_args: None)
    monkeypatch.setattr(account, "_run", stub_replay)
    result = account.inspect_source(root, checker)
    assert (
        result["source_pins"][account._REPLAY_MODEL]
        == account.PINS[account._REPLAY_MODEL]
    )
    assert result["selected_model_file_sha256"] == account.CURRENT_REPLAY_MODEL_SHA256
    assert "non-atomic endpoints" in result["scope"]
    assert "not attestation of already-loaded code" in result["scope"]


def test_trial_country_labels_are_bound_to_source_site() -> None:
    """Refuse an altered held-out country or a foreign target-country label."""
    from bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account import (
        _check_row_labels,
    )

    roster = {"site": {"country": "SE", "record_id": "r", "group_id": "g"}}
    row = {"target_site_id": "site", "outer_country": "NO", "target_country": "SE"}
    _check_row_labels(row, "NO", roster)
    with pytest.raises(ValueError, match="outer country"):
        _check_row_labels(dict(row, outer_country="FI"), "NO", roster)
    with pytest.raises(ValueError, match="target country"):
        _check_row_labels(dict(row, target_country="DK"), "NO", roster)
    with pytest.raises(ValueError, match="source site"):
        _check_row_labels(dict(row, target_site_id="foreign"), "NO", roster)
