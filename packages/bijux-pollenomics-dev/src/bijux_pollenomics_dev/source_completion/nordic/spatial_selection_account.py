"""Replay a fixed source-bound Nordic fold design and its actual scored predictions."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable, Mapping
from concurrent.futures import ProcessPoolExecutor
import csv
from functools import partial
import gzip
import hashlib
import inspect
import io
import itertools
import json
import math
from multiprocessing import get_context
from pathlib import Path
from statistics import mean
from types import FunctionType
from typing import Any

from bijux_pollenomics_dev.source_completion import nordic_direct_pollen
from bijux_pollenomics_dev.source_completion import nordic_pollen_development as study
from bijux_pollenomics_dev.source_completion.nordic import prediction_scope
from bijux_pollenomics_dev.source_completion.nordic.spatial_separation import (
    certificate,
    checked_certificate,
)

DEV = "packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/"
ANALYSIS = "packages/bijux-pollenomics/src/bijux_pollenomics/analysis/lra_validation/"
PREPARED = "data/neotoma/pollen-development/prepared/inputs/"
REPORT = "docs/report/regions/nordic/pollen-development/"
runtime: Any = study
PINS = {
    ANALYSIS
    + "contracts.py": "c9241b3c427448491c72f488d4096ed86999f260c22533a51d92c441258cbbf6",
    ANALYSIS
    + "spatial/counts.py": "ca2556283dfb66d116677d1b1fa01269fe6bf83bbba1b8ff06a318f7a43dcdca",
    PREPARED
    + "training-DK.json": "def96acd422e9a4975ee8fff3b79a2127c4d1747b3345d2d24296b9670070700",
    PREPARED
    + "training-FI.json": "908f2868c5b8020878119329cb0de3c941ac680f54fdb4ca073a83776920793f",
    PREPARED
    + "training-NO.json": "c16fd213650f022076ad157a4b3f09c96c4c9d6bfd889c06180e068dceae305f",
    REPORT
    + "report.json": "3189271a721554e9384b70b9ff9ca9f183de4a593e37cb84f2b519cb2a112dde",
    REPORT
    + "trial-scores.csv.gz": "377a467844c34ea6f6ceab6f9d786f750621ae69a9e3deb0a7dfe51c5da2db1c",
    DEV
    + "nordic_direct_pollen.py": "fbfbc48435c8d4d52260d31b7267b8514a5bc823014fc3384b126a9252f68f99",
    DEV
    + "nordic/prediction_scope.py": "90c4260e0575e0464e4276d42f7844283d00d8fb3baeb7e9a24f78e29ae76c99",
    DEV
    + "nordic_pollen_development.py": "b6eea0761a3fec377886c58c3813df9840b9cfbfd1a7d2d093f72461e1de9235",
    ANALYSIS
    + "baselines.py": "def8c80cc3f3c5f95ab4b339c0f757152cf4135f16454755a6b7992f19622bae",
    ANALYSIS
    + "spatial/configuration.py": "5e288dba51d23f4bfb75d0f9e8a96ce3eb58eec6c26ab037fb0282de6ede438f",
    ANALYSIS
    + "spatial/model.py": "6e4feab4fd60206455c70033194f7ed9e98c4c11a1bcf11e6b133874cd6f2fdd",
    ANALYSIS
    + "metrics.py": "f2c3fd6df3c63a12bd43d76b8e903f5c88b1654c3abad45e5ae8ed7e567e8aa2",
    "reports/science/nordic-observed-pollen-selection.md": "978b83ef79304b898de58d559136bfe58b9b0d95eec686ec299f07cf0bb47489",
}
# These owners supply declarations to the retained development replay. Its
# fitted folds and scoring never invoke the current country predictor.
PREVIOUS_REPLAY_IMPORT_PINS = {
    DEV
    + "nordic_direct_pollen.py": "eeab9d11563bf689060ae9f3d2668c0b2b2befa43da34b76f1b3ee4a1ba59891",
    DEV
    + "nordic/prediction_scope.py": "56a71bf1891b7b5577f05abbcf3a53d335ce88727012e0391e5ccbd4008801bf",
}
CURRENT_REPLAY_IMPORT_PINS = PREVIOUS_REPLAY_IMPORT_PINS | {
    DEV
    + "nordic_direct_pollen.py": "5fbc9c5fa20eb2cabf8b71aac97c96339a8308574807402c9067938ee63b3096"
}
# The replay uses the source-bound declaration roster and fixed historical inputs.
EXACT_AGE_REPLAY_IMPORT_PINS = CURRENT_REPLAY_IMPORT_PINS | {
    DEV
    + "nordic_direct_pollen.py": "9509662e3b464c6c4d6ca4f36d7836ef269950d16d9d2d79fd13884748d2ca1c"
}
_REPLAY_DECLARATIONS_SHA256 = (
    "08f156537d45de08357703e3925b9b99a7170b3d4d169eb239efa18965008e62"
)
# This executed owner keeps the original scoring routine under an explicit profile.
CURRENT_REPLAY_SCORE_PINS = {
    ANALYSIS
    + "metrics.py": "192cc3bff608e9c889483aa97c42d471fc0803a35feee91f9930d67c150a5c8b"
}
_REPLAY_MODEL = ANALYSIS + "spatial/model.py"
CURRENT_REPLAY_MODEL_SHA256 = (
    "0f4c542de712ba515bb2f2348ad3b3b1b817b14860634727aa49db07b28b89b7"
)
_RETAINED_DEVIANCE_PROFILE = "source-compatible-f2c3fd6d"

# Fold labels are aligned with the lexicographically ordered, pinned 84-site roster.
SPATIAL_FOLDS = "012211012012002112112022022012022211112010000100122021201201012101210001010220012200"

ReplayResult = tuple[list[dict[str, Any]], list[tuple[str, float]], str]
ReplayPair = Callable[
    [str, list[dict[str, Any]], dict[str, int], dict[str, int]],
    tuple[ReplayResult, ReplayResult],
]


def _verify_source_pins(actual: Mapping[str, str]) -> None:
    live_imports = {name: actual.get(name) for name in CURRENT_REPLAY_IMPORT_PINS}
    historical_imports = {name: PINS[name] for name in CURRENT_REPLAY_IMPORT_PINS}
    if (
        set(actual) != set(PINS)
        or live_imports
        not in (
            historical_imports,
            PREVIOUS_REPLAY_IMPORT_PINS,
            CURRENT_REPLAY_IMPORT_PINS,
            EXACT_AGE_REPLAY_IMPORT_PINS,
        )
        or actual.get(_REPLAY_MODEL)
        not in (PINS[_REPLAY_MODEL], CURRENT_REPLAY_MODEL_SHA256)
        or any(
            actual.get(name) != digest
            for name, digest in (PINS | CURRENT_REPLAY_SCORE_PINS).items()
            if name not in CURRENT_REPLAY_IMPORT_PINS and name != _REPLAY_MODEL
        )
    ):
        raise ValueError("pinned source or producer changed")


def _snapshots(root: Path) -> dict[str, bytes]:
    data = {name: (root / name).read_bytes() for name in PINS}
    _verify_source_pins(
        {name: hashlib.sha256(body).hexdigest() for name, body in data.items()}
    )
    return data


def _check_owners(root: Path) -> None:
    owners: dict[Any, str] = {
        nordic_direct_pollen: DEV + "nordic_direct_pollen.py",
        prediction_scope: DEV + "nordic/prediction_scope.py",
        study._train_country: DEV + "nordic_pollen_development.py",
        study._quantile: DEV + "nordic_pollen_development.py",
        runtime.Fold: ANALYSIS + "contracts.py",
        runtime.fit_spatial_model: ANALYSIS + "spatial/model.py",
        runtime.half_count_composition: ANALYSIS + "spatial/counts.py",
        runtime.SpatialConfig: ANALYSIS + "spatial/configuration.py",
        study._scored_row: DEV + "nordic_pollen_development.py",
        study._folds: DEV + "nordic_pollen_development.py",
        study._candidates: DEV + "nordic_pollen_development.py",
        study._coordinate: DEV + "nordic_pollen_development.py",
        runtime.distance_km: ANALYSIS + "spatial/configuration.py",
        runtime.predict_spatial_baseline: ANALYSIS + "baselines.py",
        runtime.score_pollen: ANALYSIS + "metrics.py",
        runtime.hellinger_distance: ANALYSIS + "metrics.py",
    }
    for function, relative in owners.items():
        actual = inspect.getsourcefile(function)
        if actual is None or Path(actual).resolve() != (root / relative).resolve():
            raise ValueError("loaded consumer owner is not the selected source")
    declarations = {
        name: getattr(study, name) for name in ("BASELINE_METHODS", "COUNTRIES", "TAXA")
    }
    if (
        any(
            value != getattr(nordic_direct_pollen, name)
            or value != getattr(prediction_scope, name)
            for name, value in declarations.items()
        )
        or hashlib.sha256(
            json.dumps(declarations, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        != _REPLAY_DECLARATIONS_SHA256
    ):
        raise ValueError("loaded development replay declarations differ")


def _index(rows: list[dict[str, Any]]) -> dict[tuple[str, int, str], dict[str, Any]]:
    result: dict[tuple[str, int, str], dict[str, Any]] = {}
    for row in rows:
        site, candidate, raw_bin = (
            row["target_site_id"],
            row["candidate"],
            row["bin_id"],
        )
        if (
            not isinstance(site, str)
            or not site
            or not isinstance(candidate, str)
            or not candidate
        ):
            raise ValueError("trial identity is not a nonempty source key")
        if type(raw_bin) is int:
            bin_id = raw_bin
        elif isinstance(raw_bin, str) and raw_bin == str(int(raw_bin)):
            bin_id = int(raw_bin)
        else:
            raise ValueError("trial bin identity is not a canonical integer")
        key = (site, bin_id, candidate)
        if row["status"] != "scored" or key in result:
            raise ValueError("trial roster contains refusal or duplicate identity")
        result[key] = row
    return result


def _match_trials(
    retained: list[dict[str, Any]],
    before: list[dict[str, Any]],
    after: list[dict[str, Any]],
    expected: int,
) -> tuple[
    dict[tuple[str, int, str], dict[str, Any]],
    dict[tuple[str, int, str], dict[str, Any]],
    dict[tuple[str, int, str], dict[str, Any]],
]:
    """Require one common identity roster across retained and recomputed trials."""
    original, baseline, changed = _index(retained), _index(before), _index(after)
    if (
        original.keys() != baseline.keys()
        or baseline.keys() != changed.keys()
        or len(changed) != expected
    ):
        raise ValueError("trial identities changed across source and fold designs")
    return original, baseline, changed


def _check_row_labels(
    row: dict[str, Any], country: str, roster: dict[str, dict[str, Any]]
) -> None:
    """Bind a trial's outer and target countries to its source site identity."""
    site = row["target_site_id"]
    if row["outer_country"] != country or site not in roster:
        raise ValueError("trial outer country or source site changed")
    if row["target_country"] != roster[site]["country"]:
        raise ValueError("trial target country differs from its source site")


def _scores(rows: list[dict[str, Any]]) -> dict[str, float]:
    by_site: dict[str, dict[str, list[float]]] = defaultdict(lambda: defaultdict(list))
    for row in rows:
        loss = float(row["mae_fraction"])
        if not math.isfinite(loss):
            raise ValueError("non-finite trial loss")
        by_site[row["candidate"]][row["target_site_id"]].append(loss)
    scores = {
        candidate: mean(mean(values) for values in sites.values())
        for candidate, sites in by_site.items()
    }
    ordered = sorted(scores.values())
    if len(ordered) != 12 or ordered[1] - ordered[0] <= 1e-9:
        raise ValueError("candidate roster changed or winner is tied within tolerance")
    return scores


def _run(
    country: str, profiles: list[dict[str, Any]], folds: dict[str, int]
) -> ReplayResult:
    """Call the maintained function's code with isolated fold and score observers."""
    captured: list[tuple[str, float]] = []
    original_score = runtime.score_pollen
    fold_receipts: list[tuple[str, tuple[str, ...], tuple[str, ...]]] = []
    target_rosters: dict[tuple[int, int], set[str]] = {}

    def capture_fold(*args: Any) -> Any:
        fold = runtime.Fold(*args)
        expected_country, marker, fold_text, bin_marker, bin_id = fold.fold_id.split(
            ":"
        )
        if expected_country != country or marker != "inner" or bin_marker != "bin":
            raise ValueError("unexpected maintained fold identity")
        fold_number = int(fold_text) - 1
        expected_targets = [
            p
            for p in profiles
            if folds[p["site_id"]] == fold_number
            and bin_id in p["bins"]
            and p["bins"][bin_id]["closed_nisp"] > 0
        ]
        expected_training = [
            p
            for p in profiles
            if folds[p["site_id"]] != fold_number
            and bin_id in p["bins"]
            and p["bins"][bin_id]["closed_nisp"] > 0
        ]
        if (
            set(fold.train_record_ids) != {p["record_id"] for p in expected_training}
            or set(fold.test_record_ids) != {p["record_id"] for p in expected_targets}
            or set(fold.train_group_ids) != {p["group_id"] for p in expected_training}
            or set(fold.test_group_ids) != {p["group_id"] for p in expected_targets}
            or set(fold.train_group_ids) & set(fold.test_group_ids)
        ):
            raise ValueError(
                "maintained physical-group fold roster does not correspond"
            )
        target_key = (fold_number + 1, int(bin_id))
        if target_key in target_rosters:
            raise ValueError("duplicate observed fold and bin")
        target_rosters[target_key] = {p["site_id"] for p in expected_targets}
        fold_receipts.append(
            (
                fold.fold_id,
                tuple(sorted(fold.train_group_ids)),
                tuple(sorted(fold.test_group_ids)),
            )
        )
        return fold

    def score(prediction: dict[str, float], counts: dict[str, int]) -> Any:
        result = original_score(
            prediction, counts, deviance_profile=_RETAINED_DEVIANCE_PROFILE
        )
        if result.status != "scored" or result.mae_fraction is None:
            raise ValueError("maintained scorer refused a prediction")
        if set(prediction) != set(counts) or any(
            type(value) is not int or value < 0 for value in counts.values()
        ):
            raise ValueError("prediction and observed taxon axes differ")
        total = sum(counts.values())
        if total <= 0:
            raise ValueError("observed pollen denominator is not positive")
        independent_mae = math.fsum(
            abs(prediction[taxon] - counts[taxon] / total) for taxon in sorted(counts)
        ) / len(counts)
        if abs(independent_mae - result.mae_fraction) > 1e-12:
            raise ValueError("maintained score violates the represented MAE identity")
        encoded = json.dumps(
            prediction, sort_keys=True, allow_nan=False, separators=(",", ":")
        ).encode()
        captured.append((hashlib.sha256(encoded).hexdigest(), result.mae_fraction))
        return result

    scorer_globals = dict(study._scored_row.__globals__)
    scorer_globals["score_pollen"] = score
    scorer = FunctionType(
        study._scored_row.__code__,
        scorer_globals,
        study._scored_row.__name__,
        study._scored_row.__defaults__,
        study._scored_row.__closure__,
    )
    train_globals = dict(study._train_country.__globals__)
    train_globals["_scored_row"] = scorer
    train_globals["Fold"] = capture_fold
    train_globals["_folds"] = lambda items: [
        [p for p in items if folds[p["site_id"]] == index] for index in range(3)
    ]
    train = FunctionType(
        study._train_country.__code__,
        train_globals,
        study._train_country.__name__,
        study._train_country.__defaults__,
        study._train_country.__closure__,
    )
    rows, _ = train(country, profiles, study._candidates())
    source_roster = {profile["site_id"]: profile for profile in profiles}
    for row in rows:
        _check_row_labels(row, country, source_roster)
        target_key = (row["inner_fold"], row["bin_id"])
        if row["target_site_id"] not in target_rosters.get(target_key, set()):
            raise ValueError("trial target is absent from its observed fold/bin roster")
    if len(rows) != len(captured) or any(
        row["mae_fraction"] != seen[1] for row, seen in zip(rows, captured, strict=True)
    ):
        raise ValueError("prediction and scored row rosters differ")
    fold_digest = hashlib.sha256(
        json.dumps(sorted(fold_receipts), separators=(",", ":")).encode()
    ).hexdigest()
    return rows, captured, fold_digest


def _prediction_receipt(
    rows: list[dict[str, Any]], captured: list[tuple[str, float]]
) -> str:
    """Bind every actual prediction fingerprint and score to its trial and fold."""
    if len(rows) != len(captured):
        raise ValueError("prediction count differs from trial count")
    indexed = _index(rows)
    entries = []
    for row, (prediction_digest, score) in zip(rows, captured, strict=True):
        if row["mae_fraction"] != score:
            raise ValueError("prediction score differs from emitted row")
        entries.append(
            (
                row["target_site_id"],
                int(row["bin_id"]),
                row["candidate"],
                row["inner_fold"],
                prediction_digest,
                score,
            )
        )
    if len(entries) != len(indexed):
        raise ValueError("prediction identities are duplicated")
    return hashlib.sha256(
        json.dumps(sorted(entries), separators=(",", ":"), allow_nan=False).encode()
    ).hexdigest()


def _replay_pair(
    country: str,
    profiles: list[dict[str, Any]],
    original: dict[str, int],
    revised: dict[str, int],
    *,
    executor: ProcessPoolExecutor | None = None,
) -> tuple[ReplayResult, ReplayResult]:
    if executor is None:
        return _run(country, profiles, original), _run(country, profiles, revised)

    before = executor.submit(_run, country, profiles, original)
    after = executor.submit(_run, country, profiles, revised)
    try:
        return before.result(), after.result()
    except BaseException:
        before.cancel()
        after.cancel()
        raise


def _inspect_source(
    root: Path, checker: Path, replay_pair: ReplayPair
) -> dict[str, Any]:
    root = root.resolve(strict=True)
    _check_owners(root)
    checker = checker.resolve(strict=True)
    checker_digest = hashlib.sha256(checker.read_bytes()).hexdigest()
    data = _snapshots(root)
    report = json.loads(data[REPORT + "report.json"])
    ledger = list(
        csv.DictReader(
            io.StringIO(gzip.decompress(data[REPORT + "trial-scores.csv.gz"]).decode())
        )
    )
    if (
        hashlib.sha256(data[REPORT + "trial-scores.csv.gz"]).hexdigest()
        != report["trial_scores_sha256"]
    ):
        raise ValueError("trial ledger does not match its report")
    profiles: dict[str, list[dict[str, Any]]] = {}
    roster: dict[str, dict[str, Any]] = {}
    original: dict[str, int] = {}
    for country in ("DK", "FI", "NO"):
        profiles[country] = list(
            json.loads(data[PREPARED + f"training-{country}.json"]).values()
        )
        for profile in profiles[country]:
            site = profile["site_id"]
            if site in roster and roster[site] != profile:
                raise ValueError("site identity changed between country cohorts")
            roster[site] = profile
        for fold, members in enumerate(study._folds(profiles[country])):
            for profile in members:
                site = profile["site_id"]
                if site in original and original[site] != fold:
                    raise ValueError("site fold identity changed between cohorts")
                original[site] = fold
    names = sorted(roster)
    if (
        len(names) != 84
        or len({p["record_id"] for p in roster.values()}) != len(names)
        or len({p["group_id"] for p in roster.values()}) != len(names)
        or any(
            not isinstance(p[key], str) or not p[key]
            for p in roster.values()
            for key in ("site_id", "record_id", "group_id")
        )
        or any(p["country"] not in {"DK", "FI", "NO", "SE"} for p in roster.values())
        or len(SPATIAL_FOLDS) != len(names)
    ):
        raise ValueError("physical-group roster is not unique")
    revised = dict(zip(names, map(int, SPATIAL_FOLDS), strict=True))

    def capacities(assignment: dict[str, int]) -> Counter[tuple[str, int]]:
        return Counter(
            (roster[name]["country"], fold) for name, fold in assignment.items()
        )

    if capacities(original) != capacities(revised) or any(
        capacities(original)["SE", index] != 1 for index in range(3)
    ):
        raise ValueError("country-fold quotas changed")
    protected = sorted(name for name in names if roster[name]["country"] == "SE")
    distances = {
        (left, right): runtime.distance_km(
            study._coordinate(roster[left]), study._coordinate(roster[right])
        )
        for left, right in itertools.combinations(names, 2)
    }
    results: dict[str, Any] = {}
    for descriptor in report["countries"]:
        country = descriptor["outer_country"]
        selected = sorted(p["site_id"] for p in profiles[country])
        graph = {
            pair: value
            for pair, value in distances.items()
            if pair[0] in selected and pair[1] in selected
        }
        cert, scale = certificate(
            selected, {name: revised[name] for name in selected}, graph, protected
        )
        checked_certificate(checker, cert)
        retained_rows = [row for row in ledger if row["outer_country"] == country]
        before_replay, after_replay = replay_pair(
            country, profiles[country], original, revised
        )
        before, before_predictions, before_folds = before_replay
        after, after_predictions, after_folds = after_replay
        retained, baseline, changed = _match_trials(
            retained_rows, before, after, 12 * descriptor["eligible_target_site_bins"]
        )
        for key in baseline:
            x, y, z = retained[key], baseline[key], changed[key]
            for row in (x, y, z):
                _check_row_labels(row, country, roster)
            if (
                int(x["inner_fold"]) != original[key[0]] + 1
                or y["inner_fold"] != original[key[0]] + 1
                or z["inner_fold"] != revised[key[0]] + 1
                or int(x["training_sites"]) != y["training_sites"]
                or not math.isfinite(float(x["mae_fraction"]))
                or abs(float(x["mae_fraction"]) - y["mae_fraction"]) > 1e-11
            ):
                raise ValueError(
                    "retained trial and current baseline do not correspond"
                )
        old_scores, new_scores = _scores(before), _scores(after)
        if (
            min(old_scores, key=old_scores.__getitem__)
            != descriptor["selected_candidate"]
        ):
            raise ValueError("current baseline selects a different retained winner")
        old_receipt = _prediction_receipt(before, before_predictions)
        new_receipt = _prediction_receipt(after, after_predictions)
        results[country] = {
            "original_fold_receipt": before_folds,
            "new_fold_receipt": after_folds,
            "original_prediction_receipt": old_receipt,
            "new_prediction_receipt": new_receipt,
            "trials": len(changed),
            "old_scores": old_scores,
            "new_scores": new_scores,
            "threshold": cert["threshold"],
            "scale": scale,
            "original_predictions": len(before_predictions),
            "new_predictions": len(after_predictions),
        }
    if sum(value["trials"] for value in results.values()) != 40932:
        raise ValueError("total retained trial roster changed")
    _check_owners(root)
    if hashlib.sha256(checker.read_bytes()).hexdigest() != checker_digest:
        raise ValueError("checker changed during replay")
    if _snapshots(root) != data:
        raise ValueError("source changed during replay")
    roster_sha256 = hashlib.sha256(
        json.dumps(
            [
                (
                    name,
                    roster[name]["record_id"],
                    roster[name]["group_id"],
                    roster[name]["country"],
                )
                for name in names
            ],
            separators=(",", ":"),
        ).encode()
    ).hexdigest()
    return {
        "countries": results,
        "checker_sha256": checker_digest,
        "roster_sha256": roster_sha256,
        "fold_labels_in_sorted_site_order": SPATIAL_FOLDS,
        "source_pins": PINS,
        "source_pins_scope": "historical reference identities; selected source-file identities are recorded separately",
        "live_replay_import_pins": {
            name: hashlib.sha256(data[name]).hexdigest()
            for name in CURRENT_REPLAY_IMPORT_PINS
        },
        "live_replay_score_pins": {
            name: hashlib.sha256(data[name]).hexdigest()
            for name in CURRENT_REPLAY_SCORE_PINS
        },
        "selected_model_file_sha256": hashlib.sha256(data[_REPLAY_MODEL]).hexdigest(),
        "retained_pollen_deviance_profile": _RETAINED_DEVIANCE_PROFILE,
        "scope": "represented WGS84 centre distances and fixed source groups; retained baseline scores are compared within 1e-11, not proof of identical historical predictions; model file and owner path are checked at non-atomic endpoints, not attestation of already-loaded code",
    }


def inspect_source(
    root: Path, checker: Path, *, parallel_replay: bool = False
) -> dict[str, Any]:
    """Recompute the two designs; endpoint rechecks do not provide an atomic snapshot."""
    if not parallel_replay:
        return _inspect_source(root, checker, _replay_pair)

    # Keep certificate checks and receipt assembly in country order. Only the
    # two independent numerical replays of a country's fixed designs overlap.
    with ProcessPoolExecutor(
        max_workers=2,
        mp_context=get_context("spawn"),
        initializer=_check_owners,
        initargs=(root.resolve(strict=True),),
    ) as executor:
        return _inspect_source(root, checker, partial(_replay_pair, executor=executor))


def main() -> None:
    """Emit a caller-selected receipt for the pinned source and checked split."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--checker", type=Path, required=True)
    args = parser.parse_args()
    print(
        json.dumps(
            inspect_source(args.repository, args.checker), sort_keys=True, indent=2
        )
    )


if __name__ == "__main__":
    main()
