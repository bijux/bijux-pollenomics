"""Freeze selected Nordic pollen predictions before paired outer-country scoring."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from io import StringIO
import json
import os
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory
from typing import Any

from bijux_pollenomics.analysis.lra_validation.baselines import (
    predict_spatial_baseline,
)
from bijux_pollenomics.analysis.lra_validation.contracts import Fold
from bijux_pollenomics.analysis.lra_validation.metrics import (
    HellingerArithmeticProfile,
    hellinger_distance,
    score_pollen,
)
from bijux_pollenomics.analysis.lra_validation.spatial import (
    SpatialConfig,
    fit_spatial_model,
    half_count_composition,
)
from bijux_pollenomics.analysis.lra_validation.spatial.configuration import distance_km

from bijux_pollenomics.core.owned_tree import publish_new_output_tree

from .nordic.nordic_selected_transfer_replay import (
    HISTORICAL_FREEZE_SHA,
    HISTORICAL_MANIFEST_SHA,
    HISTORICAL_SOURCE_SHA,
)
from .nordic.prediction_scope import METHODS
from .nordic.transfer_decisions import select_candidates
from .nordic.transfer_folds import verify_fold, verify_outcomes
from .nordic.transfer_inputs import (
    DIRECT,
    REFUSAL,
    TransferInputs,
    admit_inputs,
    coordinate,
    digest,
    document,
    read_pinned,
)
from .nordic_direct_pollen import (
    COUNTRIES,
    TAXA,
    _nordic_target_outcomes,
    _sha,
)
from .nordic_pollen_development import _quantile

SCORE_FIELDS = (
    "country",
    "target_site_id",
    "target_site_name",
    "bin_id",
    "selected_candidate",
    "target_sample_count",
    "target_closed_nisp",
    "target_all_pollen_nisp",
    "selected_mae_fraction",
    "idw_mae_fraction",
    "fixed_rbf_mae_fraction",
    "selected_hellinger",
    "idw_hellinger",
    "fixed_rbf_hellinger",
    "selected_minus_idw_mae",
    "selected_minus_fixed_rbf_mae",
    "prediction_sha256",
)


def _site_macro(rows_by_site: dict[str, list[dict[str, Any]]], field: str) -> float:
    return mean(
        mean(float(row[field]) for row in rows) for rows in rows_by_site.values()
    )


def _encoded(value: object) -> bytes:
    return (
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    ).encode()


def _destination(output: Path) -> Path:
    destination = output.parent.resolve() / output.name
    if os.path.lexists(destination):
        raise ValueError("Nordic transfer output must be absent before publication")
    return destination


def _publish(output: Path, members: dict[str, bytes]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent, prefix=f".{output.name}.") as staging:
        candidate = Path(staging) / "result"
        candidate.mkdir()
        for name, contents in members.items():
            (candidate / name).write_bytes(contents)
        publish_new_output_tree(final_output_root=output, staging_output_root=candidate)


def _selection(
    repository: Path, sources: TransferInputs
) -> tuple[dict[str, dict[str, Any]], str]:
    return select_candidates(
        repository,
        sources.development_pins(),
        {country: prepared.training for country, prepared in sources.countries.items()},
    )


def predict(repository: Path, inputs: Path, output: Path) -> dict[str, Any]:
    """Read no outer pollen outcomes and seal predictions before scoring."""
    repository, inputs, output = (
        repository.resolve(),
        inputs.resolve(),
        _destination(output),
    )
    sources = admit_inputs(repository, inputs, COUNTRIES)
    selected, development_hash = _selection(repository, sources)
    prediction_hashes: dict[str, str] = {}
    prepared_hashes: dict[str, dict[str, str]] = {}
    counts_by_country: dict[str, dict[str, int]] = {}
    members: dict[str, bytes] = {}
    for country, prepared in sources.countries.items():
        target_sites = prepared.targets
        candidate = selected[country]
        rows: list[dict[str, Any]] = []
        refusals: list[dict[str, Any]] = []
        candidate_bins = sorted(
            {
                bin_id
                for site in target_sites.values()
                for bin_id in site["candidate_bin_ids"]
            },
            key=int,
        )
        for bin_id in candidate_bins:
            targets = [
                site
                for site in target_sites.values()
                if bin_id in site["candidate_bin_ids"]
            ]
            available = prepared.available(bin_id)
            if len(available) < 2:
                refusals.extend(
                    {
                        "target_site_id": target["site_id"],
                        "bin_id": int(bin_id),
                        "reason": REFUSAL,
                    }
                    for target in targets
                )
                continue
            train_groups = tuple(profile["group_id"] for profile in available)
            fold = Fold(
                f"selected-country:{country}:bin:{bin_id}",
                tuple(profile["record_id"] for profile in available),
                tuple(f"target:{target['site_id']}:{bin_id}" for target in targets),
                train_groups,
                tuple(target["group_id"] for target in targets),
            )
            graph = dict.fromkeys(fold.train_record_ids, ())
            coordinates = {
                profile["group_id"]: coordinate(profile["coordinate"])
                for profile in available
            }
            compositions = {
                profile["group_id"]: {
                    taxon: count / profile["bins"][bin_id]["closed_nisp"]
                    for taxon, count in profile["bins"][bin_id]["counts"].items()
                }
                for profile in available
            }
            if any(set(value) != set(TAXA) for value in compositions.values()):
                raise ValueError("Prepared training taxon axis changed")
            model = None
            if candidate["model"] == "clr_wgs84_rbf_ridge":
                pairwise = [
                    distance_km(coordinates[left], coordinates[right])
                    for index, left in enumerate(train_groups)
                    for right in train_groups[index + 1 :]
                ]
                scale = _quantile(
                    pairwise, candidate["training_pairwise_distance_quantile"]
                )
                model = fit_spatial_model(
                    fold,
                    {
                        profile["group_id"]: half_count_composition(
                            profile["bins"][bin_id]["counts"]
                        )
                        for profile in available
                    },
                    coordinates,
                    config=SpatialConfig(
                        scale,
                        candidate["ridge_penalty"],
                        f"nordic-selected:{country}:{bin_id}",
                    ),
                    input_ids=fold.train_record_ids,
                    dependency_graph=graph,
                    predictor_group_ids=train_groups,
                )
            for target in targets:
                point = coordinate(target["coordinate"])
                if model is None:
                    distances = {
                        group: distance_km(coordinate, point)
                        for group, coordinate in coordinates.items()
                    }
                    baseline = predict_spatial_baseline(
                        fold,
                        compositions,
                        method=candidate["model"],
                        input_ids=fold.train_record_ids,
                        dependency_graph=graph,
                        distances_km=distances
                        if candidate["model"] != "training_mean"
                        else None,
                        predictor_group_ids=train_groups,
                    )
                    fractions = dict(baseline.fractions)
                else:
                    predicted = model.predict(
                        target_group_id=target["group_id"],
                        coordinate=point,
                        support_id=model.config.support_id,
                    )
                    fractions = dict(predicted.fractions)
                rows.append(
                    {
                        "country": country,
                        "target_site_id": target["site_id"],
                        "target_site_name": target["site_name"],
                        "bin_id": int(bin_id),
                        "candidate": candidate["id"],
                        "prediction_fractions": fractions,
                        "training_site_ids": sorted(
                            profile["site_id"] for profile in available
                        ),
                        "target_pollen_counts_read": False,
                    }
                )
        expected = sum(len(site["candidate_bin_ids"]) for site in target_sites.values())
        if len(rows) + len(refusals) != expected:
            raise ValueError("Selected country prediction denominator does not close")
        name = f"predictions-{country}.json"
        members[name] = _encoded(
            {
                "schema_version": "nordic-selected-pollen-predictions.v1",
                "country": country,
                "selection": candidate,
                "target_outcomes_read": False,
                "predictions": rows,
                "refusals": refusals,
            }
        )
        prediction_hashes[country] = digest(members[name])
        prepared_hashes[country] = prepared.digests
        counts_by_country[country] = {
            "candidate_site_bins": expected,
            "predicted_site_bins": len(rows),
            "refused_site_bins": len(refusals),
        }
    freeze: dict[str, Any] = {
        "schema_version": "nordic-selected-pollen-freeze.v1",
        "producer_sha256": _sha(Path(__file__).resolve()),
        "selection_report_sha256": development_hash,
        "published_fixed_manifest_sha256": sources.manifest_digests[
            (DIRECT / "manifest.json").as_posix()
        ],
        "prepared_manifest_sha256": sources.manifest_digests["input-manifest.json"],
        "prepared_file_sha256": prepared_hashes,
        "prediction_sha256": prediction_hashes,
        "countries": counts_by_country,
        "target_outcomes_read": False,
    }
    members["freeze.json"] = _encoded(freeze)
    _publish(output, members)
    return freeze


def score(
    repository: Path, inputs: Path, frozen: Path, freeze_sha256: str, output: Path
) -> dict[str, Any]:
    """Open target outcomes only after the caller pins the prediction freeze."""
    repository, inputs, frozen, output = (
        repository.resolve(),
        inputs.resolve(),
        frozen.resolve(),
        _destination(output),
    )
    freeze = document(read_pinned(frozen / "freeze.json", freeze_sha256))
    sources = admit_inputs(repository, inputs, COUNTRIES)
    selected, development_hash = _selection(repository, sources)
    published_manifest_hash = sources.manifest_digests[
        (DIRECT / "manifest.json").as_posix()
    ]
    retained = (
        freeze_sha256 == HISTORICAL_FREEZE_SHA
        and published_manifest_hash == HISTORICAL_MANIFEST_SHA
    )
    expected_producer = (
        HISTORICAL_SOURCE_SHA if retained else _sha(Path(__file__).resolve())
    )
    if (
        freeze["schema_version"] != "nordic-selected-pollen-freeze.v1"
        or freeze["target_outcomes_read"] is not False
        or freeze["producer_sha256"] != expected_producer
        or freeze["selection_report_sha256"] != development_hash
        or freeze["published_fixed_manifest_sha256"]
        != sources.manifest_digests[(DIRECT / "manifest.json").as_posix()]
        or freeze["prepared_manifest_sha256"]
        != sources.manifest_digests["input-manifest.json"]
        or freeze["prepared_file_sha256"]
        != {code: prepared.digests for code, prepared in sources.countries.items()}
        or set(freeze["prediction_sha256"]) != set(COUNTRIES)
        or set(freeze["countries"]) != set(COUNTRIES)
    ):
        raise ValueError("Selected prediction freeze dependencies changed")
    published = sources.published
    arithmetic_profile: HellingerArithmeticProfile = (
        "source-compatible-22c6e480"
        if published_manifest_hash == HISTORICAL_MANIFEST_SHA
        else "stable"
    )
    fixed_body = read_pinned(
        repository / DIRECT / "scores.csv", published["scores_sha256"]
    )
    fixed_rows = list(csv.DictReader(StringIO(fixed_body.decode("utf-8"), newline="")))
    fixed = {
        (row["country"], row["target_site_id"], int(row["bin_id"]), row["method"]): row
        for row in fixed_rows
    }
    if len(fixed) != len(fixed_rows) or {key[0] for key in fixed} - set(COUNTRIES):
        raise ValueError(
            "Published fixed score keys are duplicate or outside the cohort"
        )
    score_rows: list[dict[str, Any]] = []
    summaries: list[dict[str, Any]] = []
    payloads, rosters = {}, {}
    for country, prepared in sources.countries.items():
        name = f"predictions-{country}.json"
        payload = document(
            read_pinned(frozen / name, freeze["prediction_sha256"][country])
        )
        fixed_predictions = document(
            read_pinned(
                repository / DIRECT / name, published["prediction_sha256"][country]
            )
        )
        rosters[country] = verify_fold(
            country,
            prepared,
            selected[country],
            payload,
            fixed_predictions,
            freeze["countries"][country],
        )
        payloads[country] = payload

    relational = repository / "data/neotoma/relational"
    relational_pins = sources.prepared["relational_file_sha256"]
    if not isinstance(relational_pins, dict) or not isinstance(
        relational_pins.get("manifest.json"), str
    ):
        raise ValueError(
            "Nordic sealed outcomes require the prepared relational manifest pin"
        )
    for country, prepared in sources.countries.items():
        payload = payloads[country]
        candidates = rosters[country]
        outcomes = verify_outcomes(
            country,
            candidates,
            _nordic_target_outcomes(
                relational,
                country,
                prepared.metadata,
                prepared_file_sha256=relational_pins,
            ),
        )
        positive = {
            (key.rsplit(":", 1)[0], int(key.rsplit(":", 1)[1]))
            for key, cell in outcomes.items()
            if cell["closed_nisp"] > 0
        }
        predicted_keys: set[tuple[str, int]] = set()
        country_rows: list[dict[str, Any]] = []
        for prediction in payload["predictions"]:
            site_id, bin_id = prediction["target_site_id"], prediction["bin_id"]
            key = (site_id, bin_id)
            predicted_keys.add(key)
            if key not in positive:
                continue
            observed = outcomes[f"{site_id}:{bin_id}"]
            fractions = prediction["prediction_fractions"]
            selected_score = score_pollen(fractions, observed["counts"])
            if selected_score.status != "scored" or selected_score.mae_fraction is None:
                raise ValueError("Selected prediction cannot be scored")
            normalized = {
                taxon: count / observed["closed_nisp"]
                for taxon, count in observed["counts"].items()
            }
            fixed_pair = {}
            for method in ("inverse_distance_squared", "clr_rbf_ridge"):
                row = fixed.get((country, site_id, bin_id, method))
                if row is None or row["status"] != "scored":
                    raise ValueError("Selected prediction lacks matched fixed score")
                if (
                    int(row["target_closed_nisp"]) != observed["closed_nisp"]
                    or int(row["target_all_pollen_nisp"]) != observed["all_pollen_nisp"]
                    or int(row["target_sample_count"])
                    != len(set(observed["sample_ids"]))
                    or row["target_site_name"] != prediction["target_site_name"]
                    or row["prediction_sha256"]
                    != published["prediction_sha256"][country]
                    or row["training_site_ids"]
                    != ";".join(prediction["training_site_ids"])
                ):
                    raise ValueError("Selected and fixed comparison support differ")
                fixed_pair[method] = row
            score_row = {
                "country": country,
                "target_site_id": site_id,
                "target_site_name": prediction["target_site_name"],
                "bin_id": bin_id,
                "selected_candidate": prediction["candidate"],
                "target_sample_count": len(set(observed["sample_ids"])),
                "target_closed_nisp": observed["closed_nisp"],
                "target_all_pollen_nisp": observed["all_pollen_nisp"],
                "selected_mae_fraction": selected_score.mae_fraction,
                "idw_mae_fraction": float(
                    fixed_pair["inverse_distance_squared"]["mae_fraction"]
                ),
                "fixed_rbf_mae_fraction": float(
                    fixed_pair["clr_rbf_ridge"]["mae_fraction"]
                ),
                "selected_hellinger": hellinger_distance(
                    fractions,
                    normalized,
                    arithmetic_profile=arithmetic_profile,
                ),
                "idw_hellinger": float(
                    fixed_pair["inverse_distance_squared"]["hellinger_distance"]
                ),
                "fixed_rbf_hellinger": float(
                    fixed_pair["clr_rbf_ridge"]["hellinger_distance"]
                ),
                "selected_minus_idw_mae": selected_score.mae_fraction
                - float(fixed_pair["inverse_distance_squared"]["mae_fraction"]),
                "selected_minus_fixed_rbf_mae": selected_score.mae_fraction
                - float(fixed_pair["clr_rbf_ridge"]["mae_fraction"]),
                "prediction_sha256": freeze["prediction_sha256"][country],
            }
            country_rows.append(score_row)
            score_rows.append(score_row)
        by_site: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for row in country_rows:
            by_site[row["target_site_id"]].append(row)
        if not by_site:
            raise ValueError("Selected country has no scored sites")
        if {key[1:] for key in fixed if key[0] == country} != {
            (site_id, bin_id, method)
            for site_id, bin_id in positive & predicted_keys
            for method in METHODS
        }:
            raise ValueError(
                "Fixed scores differ from the complete matched country support"
            )

        summaries.append(
            {
                "country": country,
                "selected_candidate": payload["selection"]["id"],
                "candidate_site_bins": len(candidates),
                "positive_closed_site_bins": len(positive),
                "predicted_site_bins": len(predicted_keys),
                "scored_site_bins": len(country_rows),
                "scored_sites": len(by_site),
                "refused_site_bins": len(candidates) - len(country_rows),
                "site_macro_selected_mae": _site_macro(
                    by_site, "selected_mae_fraction"
                ),
                "site_macro_idw_mae": _site_macro(by_site, "idw_mae_fraction"),
                "site_macro_fixed_rbf_mae": _site_macro(
                    by_site, "fixed_rbf_mae_fraction"
                ),
                "site_macro_selected_minus_idw_mae": _site_macro(
                    by_site, "selected_minus_idw_mae"
                ),
                "site_macro_selected_minus_fixed_rbf_mae": _site_macro(
                    by_site, "selected_minus_fixed_rbf_mae"
                ),
                "site_macro_selected_hellinger": _site_macro(
                    by_site, "selected_hellinger"
                ),
                "site_macro_idw_hellinger": _site_macro(by_site, "idw_hellinger"),
                "site_macro_fixed_rbf_hellinger": _site_macro(
                    by_site, "fixed_rbf_hellinger"
                ),
            }
        )
    stream = StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=SCORE_FIELDS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(score_rows)
    scores_body = stream.getvalue().encode()
    report: dict[str, Any] = {
        "schema_version": "nordic-selected-pollen-transfer.v1",
        "prior_exposure": "Country outcomes were inspected before this protocol; paired country results are development evidence, not independent confirmation.",
        "response": "exact 16-label observed-pollen subcomposition",
        "freeze_sha256": freeze_sha256,
        "prediction_sha256": freeze["prediction_sha256"],
        "paired_scores_sha256": digest(scores_body),
        "countries": summaries,
        "lra_or_vegetation_validation": False,
    }
    _publish(
        output, {"paired-scores.csv": scores_body, "report.json": _encoded(report)}
    )
    return report


def main() -> None:
    """Run the CLI to freeze selected Nordic pollen predictions before paired outer-country scoring."""
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("predict", "score"):
        sub = commands.add_parser(name)
        sub.add_argument("--repository", type=Path, required=True)
        sub.add_argument("--inputs", type=Path, required=True)
        sub.add_argument("--output", type=Path, required=True)
        if name == "score":
            sub.add_argument("--frozen", type=Path, required=True)
            sub.add_argument("--freeze-sha256", required=True)
    args = parser.parse_args()
    if args.command == "predict":
        freeze = predict(args.repository, args.inputs, args.output)
        print(
            json.dumps(
                {
                    "prediction_sha256": freeze["prediction_sha256"],
                    "freeze_sha256": _sha(args.output / "freeze.json"),
                }
            )
        )
    else:
        report = score(
            args.repository, args.inputs, args.frozen, args.freeze_sha256, args.output
        )
        print(
            json.dumps(
                {
                    "countries": report["countries"],
                    "freeze_sha256": report["freeze_sha256"],
                }
            )
        )


if __name__ == "__main__":
    main()
