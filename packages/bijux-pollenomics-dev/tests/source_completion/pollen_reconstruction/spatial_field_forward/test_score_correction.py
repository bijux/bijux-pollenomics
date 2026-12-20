"""Identity and custody controls for historical spatial score correction."""

from __future__ import annotations

import csv
from decimal import Decimal, localcontext
import hashlib
import io
import json
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.spatial_field_forward import (
    score_correction,
    scoring,
    sources,
)

from .test_producer import publish_control

ROOT = Path(__file__).resolve().parents[6]


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _fixture(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> tuple[Path, Path, Path, Path]:
    """Generate a whole synthetic producer packet and a matching historical table."""
    published = tmp_path / "producer"
    result = publish_control(monkeypatch, published)
    prediction = published / "prediction-freeze.json"
    original = published / "result.json"
    packet = json.loads(prediction.read_bytes())
    protocol_bytes = (ROOT / score_correction.REPORT / "protocol.json").read_bytes()
    protocol = json.loads(protocol_bytes)
    cores = {row["id"]: row for row in protocol["cores"]}
    score_rows: list[dict[str, Any]] = []
    for score in result["scores"]:
        row: dict[str, Any] = {
            "context_id": score["context_id"],
            "core": score["core"],
            "dataset_id": cores[score["core"]]["dataset_id"],
            "chronology_id": cores[score["core"]]["chronology_id"],
            "window_younger_native_bp": score["window"][0],
            "window_older_native_bp": score["window"][1],
            "sample_ids": ";".join(str(x) for x in score["sample_ids"]),
            "family": score["family"],
            "status": score["status"],
        }
        for field, vector in (
            ("predicted", "predicted_fraction"),
            ("observed", "observed_fraction"),
            ("signed_error", "signed_fraction_error"),
        ):
            for index, taxon in enumerate(("Betula", "Ulmus")):
                row[field + "_" + taxon] = score[vector][index]
        for metric, prefix in zip(
            scoring.METRICS, ("mae", "tv", "hellinger"), strict=True
        ):
            row[metric] = score[metric]
            row[prefix + "_lower"], row[prefix + "_upper"] = score["numerical_ranges"][
                metric
            ]
        score_rows.append(row)
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(score_rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(score_rows)
    repo = tmp_path / "repository"
    report = repo / score_correction.REPORT
    report.mkdir(parents=True)
    (report / "protocol.json").write_bytes(protocol_bytes)
    (report / "scores.csv").write_text(output.getvalue())
    account = {
        "source_commit": result["source_commit"],
        "scientific_outputs": [
            {
                "sha256": _sha(prediction.read_bytes()),
                "bytes": prediction.stat().st_size,
            },
            {"sha256": _sha(original.read_bytes()), "bytes": original.stat().st_size},
        ],
    }
    account_bytes = json.dumps(account).encode()
    (report / "result.json").write_bytes(account_bytes)
    assert packet["input_sha256"] == result["input_sha256"]
    for name, value in (
        ("PREDICTION_SHA256", _sha(prediction.read_bytes())),
        ("RESULT_SHA256", _sha(original.read_bytes())),
        ("SCORES_SHA256", _sha((report / "scores.csv").read_bytes())),
        ("PROTOCOL_SHA256", _sha(protocol_bytes)),
        ("ACCOUNT_SHA256", _sha(account_bytes)),
    ):
        monkeypatch.setattr(score_correction, name, value)
    monkeypatch.setattr(score_correction, "_runtime_paths", lambda _: ())
    monkeypatch.setattr(
        sources,
        "load_sources",
        lambda *_: {
            "input_sha256": result["input_sha256"],
            "attribution": result["source_attribution"],
            "policy_urls": result["current_policy_urls"],
        },
    )
    return repo, tmp_path, prediction, original


def test_reconciles_every_synthetic_owner_and_score(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    table, receipt = score_correction.reconcile(repo, store, prediction, original)
    rows = list(csv.DictReader(io.StringIO(table)))
    assert receipt["contexts"] == 18 and receipt["rows"] == len(rows) == 54
    assert len({(r["context_id"], r["family"]) for r in rows}) == 54
    for row in rows:
        for metric, prefix in zip(
            scoring.METRICS, ("mae", "tv", "hellinger"), strict=True
        ):
            assert (
                Decimal(row[prefix + "_lower"])
                <= Decimal(row[metric])
                <= Decimal(row[prefix + "_upper"])
            )
    displayed = json.loads(json.dumps(receipt), parse_float=Decimal)
    with localcontext() as context:
        context.prec = 100
        families = {x["family"]: x for x in displayed["summaries"]["families"]}
        for family in families.values():
            for place in family["places"]:
                selected = [
                    r
                    for r in rows
                    if r["family"] == family["family"] and r["core"] == place["core"]
                ]
                assert len(selected) == 6
                for metric, prefix in zip(
                    scoring.METRICS, ("mae", "tv", "hellinger"), strict=True
                ):
                    lows = [Decimal(r[prefix + "_lower"]) for r in selected]
                    highs = [Decimal(r[prefix + "_upper"]) for r in selected]
                    lower, upper = place["numerical_ranges"][metric]
                    assert lower <= sum(lows) / 6 and sum(highs) / 6 <= upper
            for metric in scoring.METRICS:
                low, high = family["equal_place"]["numerical_ranges"][metric]
                assert (
                    low
                    <= sum(p["numerical_ranges"][metric][0] for p in family["places"])
                    / 3
                )
                assert (
                    sum(p["numerical_ranges"][metric][1] for p in family["places"]) / 3
                    <= high
                )
        for pair in displayed["summaries"]["pairwise"]:
            a, b = (
                families[pair[name]]["equal_place"]
                for name in ("first_family", "second_family")
            )
            for metric, detail in pair["metrics"].items():
                low, high = detail["numerical_difference_range"]
                assert (
                    low
                    <= a["numerical_ranges"][metric][0]
                    - b["numerical_ranges"][metric][1]
                )
                assert (
                    a["numerical_ranges"][metric][1] - b["numerical_ranges"][metric][0]
                    <= high
                )
                if low <= 0 <= high:
                    assert detail["resolution"] == "numerically_unresolved"


def test_refuses_changed_packet_before_scoring(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    prediction.write_bytes(prediction.read_bytes() + b" ")
    with pytest.raises(ValueError, match="input identity differs"):
        score_correction.reconcile(repo, store, prediction, original)


def test_refuses_mutation_during_scorer_call(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    actual = scoring.score_frozen

    def mutate_after_read(*args: Any, **kwargs: Any) -> dict[str, Any]:
        result = actual(*args, **kwargs)
        original.write_bytes(original.read_bytes() + b" ")
        return result

    monkeypatch.setattr(scoring, "score_frozen", mutate_after_read)
    with pytest.raises(ValueError, match="source or owner changed"):
        score_correction.reconcile(repo, store, prediction, original)


def test_refuses_loaded_owner_from_another_checkout(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="another checkout"):
        score_correction._runtime_paths(tmp_path)


def test_refuses_duplicate_key_even_if_new_table_digest_is_declared(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    path = repo / score_correction.REPORT / "scores.csv"
    rows = list(csv.DictReader(io.StringIO(path.read_text())))
    rows[1] = rows[0].copy()
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(output.getvalue())
    monkeypatch.setattr(score_correction, "SCORES_SHA256", _sha(path.read_bytes()))
    with pytest.raises(ValueError, match="unknown or duplicate"):
        score_correction.reconcile(repo, store, prediction, original)


def test_refuses_changed_chronology_even_if_new_table_digest_is_declared(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    path = repo / score_correction.REPORT / "scores.csv"
    rows = list(csv.DictReader(io.StringIO(path.read_text())))
    rows[0]["chronology_id"] = "0"
    output = io.StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    path.write_text(output.getvalue())
    monkeypatch.setattr(score_correction, "SCORES_SHA256", _sha(path.read_bytes()))
    with pytest.raises(ValueError, match="dataset or chronology"):
        score_correction.reconcile(repo, store, prediction, original)


def test_refuses_source_owner_change_across_scoring(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    actual = sources.load_sources
    calls = 0

    def changed_source(*args: Any) -> dict[str, Any]:
        nonlocal calls
        calls += 1
        value = dict(actual(*args))
        if calls == 2:
            value["input_sha256"] = {"changed": "digest"}
        return value

    monkeypatch.setattr(sources, "load_sources", changed_source)
    with pytest.raises(
        ValueError, match="source inputs, attribution or policy differs"
    ):
        score_correction.reconcile(repo, store, prediction, original)
    assert calls == 2


def test_refuses_misbound_original_result_receipt(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    repo, store, prediction, original = _fixture(monkeypatch, tmp_path)
    path = repo / score_correction.REPORT / "result.json"
    receipt = json.loads(path.read_bytes())
    receipt["scientific_outputs"][1]["sha256"] = "0" * 64
    path.write_text(json.dumps(receipt))
    monkeypatch.setattr(score_correction, "ACCOUNT_SHA256", _sha(path.read_bytes()))
    with pytest.raises(ValueError, match="retained source account differs"):
        score_correction.reconcile(repo, store, prediction, original)


def test_printed_zero_subnormal_and_signed_endpoints_remain_outward() -> None:
    """Exact decimal readers see the original binary endpoints inside the display."""
    import math

    tiny = math.nextafter(0.0, math.inf)
    for lower, upper, nonnegative in (
        (0.0, 0.0, True),
        (tiny, tiny, True),
        (-tiny, tiny, False),
        (0.1, 0.1, True),
    ):
        lo, hi = score_correction._display_bounds(lower, upper, nonnegative=nonnegative)
        assert Decimal(str(lo)) <= Decimal.from_float(lower)
        assert Decimal.from_float(upper) <= Decimal(str(hi))
        if nonnegative:
            assert lo >= 0


def test_displayed_zero_crossing_never_becomes_separated() -> None:
    """A comparison whose original binary range crosses zero stays unresolved."""
    rows: list[dict[str, Any]] = []
    for family in ("first", "second", "third"):
        for core in ("BOKE", "BUS", "SOLSOE83"):
            for _ in range(6):
                rows.append(
                    {
                        "family": family,
                        "core": core,
                        "status": "scored",
                        **dict.fromkeys(scoring.METRICS, 0.1),
                        "numerical_ranges": {
                            name: [0.1, 0.1] for name in scoring.METRICS
                        },
                    }
                )
    # Use the real family roster so the maintained aggregator processes each row.
    for row in rows:
        row["family"] = dict(
            zip(
                ("first", "second", "third"),
                sources.FAMILIES,
                strict=True,
            )
        )[row["family"]]
    summary = score_correction._display_summary(
        scoring.summarize(rows, ["BOKE", "BUS", "SOLSOE83"]), rows
    )
    for pair in summary["pairwise"]:
        for detail in pair["metrics"].values():
            low, high = detail["numerical_difference_range"]
            assert low <= 0 <= high
            assert detail["resolution"] == "numerically_unresolved"
