"""Read the declared Nordic candidate ranking from its complete development trials."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
import gzip
from io import BytesIO, TextIOWrapper
import math
from pathlib import Path
from statistics import mean
from typing import Any

from bijux_pollenomics_dev.source_completion.nordic_pollen_development import (
    SCORE_FIELDS,
    _candidates,
    _folds,
)

from .nordic_selected_transfer_replay import (
    HISTORICAL_MANIFEST_SHA,
    HISTORICAL_TRIALS_SHA,
)
from .transfer_inputs import DIRECT, digest, document, indexed, read, read_pinned

DEVELOPMENT = Path("docs/report/regions/nordic/pollen-development/report.json")
TRIALS = DEVELOPMENT.with_name("trial-scores.csv.gz")
_SELECTION_RULE = "complete eligible-bin coverage, then lowest site-macro MAE, Hellinger and candidate-id ties"


def _roster(
    profiles: list[dict[str, Any]],
) -> tuple[int, dict[tuple[int, str, str], tuple[str, int]]]:
    positive = {
        profile["site_id"]: {
            bin_id
            for bin_id, cell in profile["bins"].items()
            if cell["closed_nisp"] > 0
        }
        for profile in profiles
    }
    population = Counter(bin_id for bins in positive.values() for bin_id in bins)
    roster: dict[tuple[int, str, str], tuple[str, int]] = {}
    for fold, held_out in enumerate(_folds(profiles), 1):
        withheld = Counter(
            bin_id for target in held_out for bin_id in positive[target["site_id"]]
        )
        for target in held_out:
            for bin_id in positive[target["site_id"]]:
                available = population[bin_id] - withheld[bin_id]
                if available >= 2:
                    roster[fold, target["site_id"], bin_id] = (
                        target["country"],
                        available,
                    )
    return population.total(), roster


def _losses(row: dict[str, str]) -> tuple[float, float] | None:
    if (
        row["status"] == "refused"
        and row["reason"]
        and not (row["mae_fraction"] or row["hellinger_distance"])
    ):
        return None
    if row["status"] != "scored" or row["reason"]:
        raise ValueError("Development trial has an invalid disposition")
    mae, hellinger = float(row["mae_fraction"]), float(row["hellinger_distance"])
    if not all(math.isfinite(value) and 0 <= value <= 1 for value in (mae, hellinger)):
        raise ValueError("Development trial has an invalid score")
    return mae, hellinger


def _summary(
    candidate: str, attempts: dict[tuple[int, str, str], tuple[float, float] | None]
) -> dict[str, Any]:
    by_site: dict[str, list[tuple[float, float]]] = defaultdict(list)
    for (_, site, _), losses in attempts.items():
        if losses is not None:
            by_site[site].append(losses)
    return {
        "candidate": candidate,
        "attempted_site_bins": len(attempts),
        "scored_site_bins": sum(map(len, by_site.values())),
        "scored_sites": len(by_site),
        "site_macro_mae_fraction": mean(
            mean(pair[0] for pair in rows) for rows in by_site.values()
        )
        if by_site
        else None,
        "site_macro_hellinger": mean(
            mean(pair[1] for pair in rows) for rows in by_site.values()
        )
        if by_site
        else None,
    }


def select_candidates(
    repository: Path,
    input_digests: dict[str, str],
    training: dict[str, dict[str, dict[str, Any]]],
) -> tuple[dict[str, dict[str, Any]], str]:
    """Reconcile candidate settings, trial ownership and declared country winners."""
    report_body = read(repository / DEVELOPMENT)
    report = document(report_body)
    catalogue = indexed(_candidates(), "id")
    declarations = indexed(report["countries"], "outer_country")
    if (
        report["schema_version"] != "nordic-observed-pollen-development.v1"
        or set(declarations) != set(training)
        or type(report["outer_target_outcome_files_read"]) is not int
        or report["outer_target_outcome_files_read"] != 0
        or indexed(report["candidates"], "id") != catalogue
        or {
            key: row["sha256"] for key, row in indexed(report["inputs"], "path").items()
        }
        != input_digests
    ):
        raise ValueError("Nordic development declarations or input custody changed")
    positive_and_roster = {
        country: _roster(list(profiles.values()))
        for country, profiles in training.items()
    }
    attempts: dict[
        tuple[str, str], dict[tuple[int, str, str], tuple[float, float] | None]
    ] = {(country, name): {} for country in training for name in catalogue}
    trial_pin = report["trial_scores_sha256"]
    if (
        input_digests[(DIRECT / "manifest.json").as_posix()] == HISTORICAL_MANIFEST_SHA
        and trial_pin != HISTORICAL_TRIALS_SHA
    ):
        raise ValueError("Historical development trial identity changed")
    trial_body = read_pinned(repository / TRIALS, trial_pin)
    with gzip.GzipFile(fileobj=BytesIO(trial_body)) as zipped:
        with TextIOWrapper(zipped, encoding="utf-8", newline="") as stream:
            rows = csv.DictReader(stream)
            if tuple(rows.fieldnames or ()) != SCORE_FIELDS:
                raise ValueError("Development trial score fields changed")
            for row in rows:
                country, candidate = row["outer_country"], row["candidate"]
                key = int(row["inner_fold"]), row["target_site_id"], row["bin_id"]
                bucket = attempts.get((country, candidate))
                if (
                    bucket is None
                    or key in bucket
                    or None in row
                    or None in row.values()
                    or positive_and_roster[country][1].get(key)
                    != (row["target_country"], int(row["training_sites"]))
                ):
                    raise ValueError(
                        "Development trial ownership or multiplicity changed"
                    )
                bucket[key] = _losses(row)
    if report["trial_score_rows"] != sum(map(len, attempts.values())):
        raise ValueError("Development trial score census changed")

    selections: dict[str, dict[str, Any]] = {}
    for country, declaration in declarations.items():
        positive, roster = positive_and_roster[country]
        summaries = {}
        for candidate in catalogue:
            bucket = attempts[country, candidate]
            if bucket.keys() != roster.keys():
                raise ValueError(
                    "Development candidates need the same complete owned trial roster"
                )
            summaries[candidate] = _summary(candidate, bucket)
        complete = [
            row
            for row in summaries.values()
            if row["scored_site_bins"] == len(roster) and row["scored_sites"]
        ]
        if not complete:
            raise ValueError(f"No complete development candidate for {country}")
        winner = min(
            complete,
            key=lambda row: (
                row["site_macro_mae_fraction"],
                row["site_macro_hellinger"],
                row["candidate"],
            ),
        )["candidate"]
        if (
            declaration["training_site_count"] != len(training[country])
            or declaration["inner_folds"] != 3
            or declaration["positive_target_site_bins"] != positive
            or declaration["eligible_target_site_bins"] != len(roster)
            or declaration["selection_rule"] != _SELECTION_RULE
            or indexed(declaration["candidates"], "candidate") != summaries
            or declaration["selected_candidate"] != winner
        ):
            raise ValueError(
                f"Declared Nordic development ranking does not reproduce for {country}"
            )
        selections[country] = catalogue[winner]
    return selections, digest(report_body)
