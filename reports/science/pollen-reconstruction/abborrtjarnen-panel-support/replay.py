"""Recheck ABB literal-panel membership, closure and subset sensitivity."""

from __future__ import annotations

import argparse
import copy
import csv
from decimal import Decimal, localcontext
import hashlib
import json
import math
import os
from pathlib import Path
from typing import Any

import numpy as np

from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.inputs.lock_custody import (
    validate_historical_request,
)
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product
from bijux_pollenomics.analysis.lra_validation.metrics import (
    hellinger_distance,
    score_pollen,
)
from bijux_pollenomics_lra.reconstruction.checked_two_taxon_forward import (
    checked_two_taxon_forward,
)
from bijux_pollenomics_lra.reconstruction.fixed_site_covariance import (
    fixed_site_cover_covariance,
)
from bijux_pollenomics_lra.reconstruction.regional import reveals_cover

ARCHIVED_LOCK = Path(
    "data/provenance/dependency-locks/"
    "df9f96846a7704316cae120968e0346451f4e33797e5a01ff0c01536a213472b/uv.lock"
)
HERE = Path(__file__).resolve().parent
PROTOCOL_SHA = "79af5e7a8b58df8affc2204192b57590e562cec145de878ad6c75c819738255b"
SUMMARY_SHA = "2e4068fdbddd5db6c5b86c212704d4639ccf3e86e3ba891b9e70242b94cb7678"
WINDOWS_SHA = "c9dd50e47a638aa7eaff44c782fb7d83a7d7e4bb0a0e656d55ac589b11f8a41b"
LOO_SHA = "71f77e2c15f9fc4254702ada6029a76a74041d6ff24f0cc1fbb41df9caff15a1"
TWO_PRODUCT = "reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product"
TWO_MANIFEST = "2d454425f8758d3d1b29f4066eae706f6315907b2653eac2a2427a7b050b8b12"
FIVE_MANIFEST = "bc512d66f5b28897d7b81ec0c92026722de464dc2e6e06241d07cf58169dc478"
HELDOUT_PROTOCOL_SHA = (
    "0e9ec734339d7b8278988cb8921d28cb613c18934b8be08e5b81a2e2d569018c"
)
HELDOUT_PREDICTIONS_SHA = (
    "bdf3e799567d3ff16e5d1b133cf14eee78279ff1755600e78ee2d65486fbe0b5"
)
HELDOUT_SCORES_SHA = "f30d74f406612ca9fefa060afde3c4354ae01e2a9fdd1a1975f1a5295417a1f9"


def _read_bound(name: str, expected: str) -> Any:
    raw = (HERE / name).read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError(f"ABB panel evidence changed: {name}")
    return json.loads(raw)


def _factors(product: Path) -> dict[str, Decimal]:
    with (product / "numerical/deposition_factors.csv").open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    factors = {row["index"]: Decimal(row["K"]) for row in rows}
    if len(factors) != len(rows):
        raise ValueError("Duplicate factor taxon")
    return factors


def _check_parameters(root: Path, two: dict[str, Any], five: dict[str, Any]) -> None:
    """Bind literal parameter rows and the common axes to the public table."""
    references = [row for row in five["evidence"] if row["evidence_id"] == "parameters"]
    if len(references) != 1 or references[0]["role"] != "parameters":
        raise ValueError("Parameter evidence is ambiguous")
    with (root / references[0]["path"]).open(newline="") as stream:
        rows = list(csv.DictReader(stream))
    five_parameters = {row["taxon"]: row for row in five["parameters"]}
    if len(five_parameters) != len(five["parameters"]):
        raise ValueError("Duplicate five-panel parameter")
    for name, parameter in five_parameters.items():
        matches = [
            row for row in rows if row["Plant taxa/Pollen-morphological types"] == name
        ]
        if len(matches) != 1:
            raise ValueError("Literal parameter row is missing or ambiguous")
        source = matches[0]
        mean, sd = source["PPE (SD)"].split(" (", 1)
        if (
            Decimal(str(parameter["ppe"])) != Decimal(mean)
            or Decimal(str(parameter["ppe_sd"])) != Decimal(sd.removesuffix(")"))
            or Decimal(str(parameter["fallspeed_m_s"])) != Decimal(source["FSP (m/s)"])
        ):
            raise ValueError("Literal parameter value differs from public table")
    for parameter in two["parameters"]:
        if parameter != five_parameters.get(parameter["taxon"]):
            raise ValueError("Common panel parameter differs")


def _decimal_cover(
    counts: list[int],
    names: list[str],
    factors: dict[str, Decimal],
    ppes: dict[str, Decimal],
) -> list[float]:
    with localcontext() as context:
        context.prec = 50
        weights = [
            Decimal(count) / (factors[name] * ppes[name])
            for name, count in zip(names, counts, strict=True)
        ]
        return [float(weight / sum(weights)) for weight in weights]


def _compute(
    rows: list[dict[str, Any]],
    names: list[str],
    factors: dict[str, Decimal],
    ppes: dict[str, Decimal],
) -> tuple[list[int], list[float]]:
    counts = [sum(row["counts"][name] for row in rows) for name in names]
    covariance = fixed_site_cover_covariance(
        np.array([counts]),
        np.array([[float(factors[name]) for name in names]]),
        np.array([float(ppes[name]) for name in names]),
        np.zeros((len(names), len(names))),
        taxon_measured=np.ones((1, len(names)), dtype=bool),
    )
    independent = _decimal_cover(counts, names, factors, ppes)
    if not np.allclose(covariance.cover, independent, rtol=0, atol=1e-12):
        raise ValueError("Fixed-site cover differs from scalar closure")
    return counts, covariance.cover.tolist()


def _refusal(request: dict[str, Any], root: Path, expected: str) -> None:
    try:
        validate_historical_request(
            request,
            input_root=root,
            archived_lock=ARCHIVED_LOCK,
        )
    except LRARefusal as error:
        if error.reason_code == expected:
            return
        raise ValueError("Unexpected host refusal") from error
    raise ValueError("Host accepted a rejected source selection")


def _predict_training(
    counts: list[int], coefficients: list[float], productivity: list[float]
) -> tuple[list[float], list[float], list[float]]:
    """Predict from training counts only; no target observation is an argument."""
    cover = (
        reveals_cover(counts, productivity, coefficients, round_digits=None) / 100
    ).tolist()
    forward = checked_two_taxon_forward(
        cover, [0.0, 0.0], [coefficients], [1.0], productivity
    ).pollen_fraction.tolist()
    direct = [value / sum(counts) for value in counts]
    return cover, forward, direct


def _sealed_prediction(
    destination: Path, payload: dict[str, Any], resolve_target: Any
) -> tuple[dict[str, Any], list[int]]:
    """Close and reauthenticate one train-only prediction before resolving its target.

    The trusted extractor has already opened the previously exposed native source.
    This boundary governs the predictor interface, not arbitrary filesystem access.
    """
    raw = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode()
    digest = hashlib.sha256(raw).hexdigest()
    with destination.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sealed = destination.read_bytes()
    if hashlib.sha256(sealed).hexdigest() != digest:
        raise ValueError("Sealed prediction changed before target access")
    value = json.loads(sealed)
    if value != payload:
        raise ValueError("Sealed prediction identity differs")
    return value, resolve_target()


def _resolve_sealed_target(
    destination: Path,
    expected_digest: str,
    expected: dict[str, Any],
    resolve_target: Any,
) -> tuple[dict[str, Any], list[int]]:
    """Authenticate the matching frozen record before invoking target access."""
    raw = destination.read_bytes()
    if hashlib.sha256(raw).hexdigest() != expected_digest:
        raise ValueError("Sealed prediction changed before target access")
    sealed = json.loads(raw)
    if any(sealed.get(key) != value for key, value in expected.items()):
        raise ValueError("Sealed prediction identity differs")
    return sealed, resolve_target()


def _heldout_check(
    windows: dict[int, list[dict[str, Any]]],
    edges: list[int],
    factors: dict[str, Decimal],
    ppes: dict[str, Decimal],
    saved_loo: list[dict[str, Any]],
    ordered_output: Path | None = None,
) -> dict[str, Any]:
    """Recheck exposed ABB folds without calling their tie vegetation validation."""
    protocol = _read_bound("heldout-protocol.json", HELDOUT_PROTOCOL_SHA)
    predictions = _read_bound("heldout-predictions.json", HELDOUT_PREDICTIONS_SHA)
    scores = (
        _read_bound("heldout-scores.json", HELDOUT_SCORES_SHA)
        if ordered_output is None
        else None
    )
    names = ["Betula", "Pinus sylvestris"]
    if (
        protocol["panel"] != names
        or protocol["source_sha256"]
        != "d96046c88b497ba07082120e446fecacad0d9b5533d8960bdbc03811976ea435"
        or protocol["product_manifest_sha256"] != TWO_MANIFEST
        or protocol["fold_ledger_sha256"] != LOO_SHA
        or protocol["dataset"] != 19913
        or protocol["chronology"] != 11516
        or protocol["tolerance"] != 1e-12
        or predictions["protocol_sha256"] != HELDOUT_PROTOCOL_SHA
        or (
            scores is not None
            and scores["predictions_sha256"] != HELDOUT_PREDICTIONS_SHA
        )
    ):
        raise ValueError("ABB held-out protocol or identities differ")
    predicted_rows = predictions["folds"]
    score_rows = scores["folds"] if scores is not None else None
    if len(predicted_rows) != 105 or (
        score_rows is not None and len(score_rows) != 105
    ):
        raise ValueError("ABB held-out case count differs")
    refusals = [item for item in saved_loo if "status" in item]
    if predictions["refusals"] != refusals or (
        scores is not None and scores["refusals"] != refusals
    ):
        raise ValueError("ABB held-out singleton refusal differs")
    coefficients = [float(factors[name]) for name in names]
    productivity = [float(ppes[name]) for name in names]
    position = 0
    max_gap = 0.0
    seal_digests: list[str] = []
    if ordered_output is not None:
        for index, rows in windows.items():
            if len(rows) < 2:
                continue
            for target in rows:
                kept = [row for row in rows if row["sample_id"] != target["sample_id"]]
                expected = predicted_rows[len(seal_digests)]
                counts = [sum(row["counts"][name] for row in kept) for name in names]
                ids = [row["sample_id"] for row in kept]
                if (
                    expected["window"] != [edges[index], edges[index + 1]]
                    or expected["train"] != ids
                    or expected["target"] != target["sample_id"]
                    or expected["train_counts"] != counts
                    or target["sample_id"] in ids
                ):
                    raise ValueError("ABB held-out fold membership differs")
                cover, forward, direct = _predict_training(
                    counts, coefficients, productivity
                )
                payload = {
                    "protocol_sha256": HELDOUT_PROTOCOL_SHA,
                    "source_sha256": protocol["source_sha256"],
                    "replay_sha256": hashlib.sha256(
                        Path(__file__).read_bytes()
                    ).hexdigest(),
                    "target": target["sample_id"],
                    "window": expected["window"],
                    "training_ids": ids,
                    "training_counts": [
                        [row["counts"][name] for name in names] for row in kept
                    ],
                    "taxa": names,
                    "deposition": coefficients,
                    "ppe": productivity,
                    "reveals": cover,
                    "forward": forward,
                    "direct": direct,
                }
                path = ordered_output / f"fold-{len(seal_digests):03d}.json"
                _sealed_prediction(path, payload, lambda: [])
                seal_digests.append(
                    hashlib.sha256(
                        json.dumps(
                            payload,
                            sort_keys=True,
                            separators=(",", ":"),
                            allow_nan=False,
                        ).encode()
                    ).hexdigest()
                )
        if len(seal_digests) != 105:
            raise ValueError("Ordered prediction population differs")
        manifest = {
            "protocol_sha256": HELDOUT_PROTOCOL_SHA,
            "source_sha256": protocol["source_sha256"],
            "replay_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "fold_sha256": seal_digests,
        }
        _sealed_prediction(ordered_output / "seal-manifest.json", manifest, lambda: [])
        manifest_digest = hashlib.sha256(
            json.dumps(
                manifest, sort_keys=True, separators=(",", ":"), allow_nan=False
            ).encode()
        ).hexdigest()
        scores = _read_bound("heldout-scores.json", HELDOUT_SCORES_SHA)
        if (
            scores["predictions_sha256"] != HELDOUT_PREDICTIONS_SHA
            or scores["refusals"] != refusals
            or len(scores["folds"]) != 105
        ):
            raise ValueError("ABB held-out scoring identities differ")
        score_rows = scores["folds"]
    for index, rows in windows.items():
        if len(rows) < 2:
            continue
        for target in rows:
            kept = [row for row in rows if row["sample_id"] != target["sample_id"]]
            counts = [sum(row["counts"][name] for row in kept) for name in names]
            expected = predicted_rows[position]
            if (
                expected["window"] != [edges[index], edges[index + 1]]
                or expected["train"] != [row["sample_id"] for row in kept]
                or expected["target"] != target["sample_id"]
                or expected["train_counts"] != counts
            ):
                raise ValueError("ABB held-out fold membership differs")
            if ordered_output is None:
                cover, forward, direct = _predict_training(
                    counts, coefficients, productivity
                )
            if ordered_output is not None:
                manifest_raw = (ordered_output / "seal-manifest.json").read_bytes()
                if hashlib.sha256(manifest_raw).hexdigest() != manifest_digest:
                    raise ValueError("Sealed manifest changed before target access")
                sealed, observed = _resolve_sealed_target(
                    ordered_output / f"fold-{position:03d}.json",
                    seal_digests[position],
                    {
                        "target": target["sample_id"],
                        "training_ids": [row["sample_id"] for row in kept],
                        "taxa": names,
                        "deposition": coefficients,
                        "ppe": productivity,
                    },
                    lambda: [target["counts"][name] for name in names],
                )
                cover, forward, direct = (
                    sealed["reveals"],
                    sealed["forward"],
                    sealed["direct"],
                )
            else:
                observed = [target["counts"][name] for name in names]
            assert score_rows is not None
            scored = score_rows[position]
            if (
                scored["window"] != expected["window"]
                or scored["train"] != expected["train"]
                or scored["target"] != expected["target"]
                or scored["observed_counts"] != observed
            ):
                raise ValueError("ABB held-out observation differs")
            gap = max(abs(a - b) for a, b in zip(forward, direct, strict=True))
            if (
                gap > 1e-12
                or isinstance(expected["max_gap"], bool)
                or not isinstance(expected["max_gap"], (int, float))
                or not math.isfinite(expected["max_gap"])
                or not math.isclose(expected["max_gap"], gap, rel_tol=0, abs_tol=1e-12)
                or any(
                    not isinstance(expected[key], list)
                    or len(expected[key]) != 2
                    or any(
                        isinstance(v, bool)
                        or not isinstance(v, (int, float))
                        or not math.isfinite(v)
                        for v in expected[key]
                    )
                    or not np.allclose(expected[key], value, rtol=0, atol=1e-12)
                    for key, value in (
                        ("reveals", cover),
                        ("forward", forward),
                        ("direct", direct),
                    )
                )
            ):
                raise ValueError("ABB held-out prediction differs")
            max_gap = max(max_gap, gap)
            obs = dict(zip(names, observed, strict=True))
            obs_fraction = {key: value / sum(observed) for key, value in obs.items()}
            for name, vector in (("forward", forward), ("direct", direct)):
                pred = dict(zip(names, vector, strict=True))
                measured = score_pollen(pred, obs)
                impossible = any(value and pred[key] == 0 for key, value in obs.items())
                log_score = (
                    None
                    if impossible
                    else sum(
                        value * math.log(pred[key])
                        for key, value in obs.items()
                        if value
                    )
                )
                actual = {
                    "hellinger": hellinger_distance(pred, obs_fraction),
                    "log_likelihood_without_constant": log_score,
                    "deviance": measured.count_conditioned_deviance,
                    "zero_probability_conflict": bool(impossible),
                }
                held = scored["metrics"][name]
                if set(held) != set(actual) or any(
                    (
                        held[key] is not value
                        if value is None or isinstance(value, bool)
                        else not isinstance(held[key], (int, float))
                        or isinstance(held[key], bool)
                        or not math.isfinite(held[key])
                        or not math.isclose(
                            held[key],
                            value,
                            rel_tol=0,
                            abs_tol=1e-9
                            if key == "log_likelihood_without_constant"
                            else 1e-12,
                        )
                    )
                    for key, value in actual.items()
                ):
                    raise ValueError("ABB held-out score differs")
            position += 1
    if position != 105:
        raise ValueError("ABB held-out score coverage differs")
    return {
        "heldout_scores": position,
        "heldout_singleton_refusals": len(refusals),
        "heldout_max_prediction_gap": max_gap,
    }


def verify(input_root: Path, *, ordered_output: Path | None = None) -> dict[str, Any]:
    """Re-read native records and both products; reject omitted or invented data."""
    if ordered_output is not None:
        artifact_root = input_root / "artifacts"
        if artifact_root.is_symlink():
            raise ValueError("Artifacts root cannot be a symlink")
        root = artifact_root.resolve(strict=True)
        destination = ordered_output.absolute()
        if (
            ".." in destination.parts
            or not destination.is_relative_to(root)
            or destination == root
        ):
            raise ValueError(
                "Ordered output must be under the input artifacts directory"
            )
        parent = root
        for part in destination.relative_to(root).parts[:-1]:
            parent = parent / part
            if parent.is_symlink() or not parent.is_dir():
                raise ValueError(
                    "Ordered output parent must be an existing real directory"
                )
        if destination.is_symlink():
            raise ValueError("Ordered output cannot be a symlink")
        ordered_output = destination
    protocol = _read_bound("protocol.json", PROTOCOL_SHA)
    expected = _read_bound("summary.json", SUMMARY_SHA)
    saved_windows = _read_bound("windows.json", WINDOWS_SHA)
    saved_loo = _read_bound("leave-one-out.json", LOO_SHA)
    raw = (input_root / protocol["source"]).read_bytes()
    if hashlib.sha256(raw).hexdigest() != protocol["source_sha256"]:
        raise ValueError("Native pollen source changed")
    document = json.loads(raw)
    sites = [
        row["site"]
        for row in document["rows"]
        if row["site"]["dataset"]["datasetid"] == protocol["dataset_id"]
    ]
    if (
        len(sites) != 1
        or sites[0]["collectionunit"]["collectionunitid"]
        != protocol["collection_unit_id"]
    ):
        raise ValueError("Native collection identity differs")
    source_samples = sites[0]["collectionunit"]["dataset"]["samples"]
    if (
        len(source_samples) != 107
        or len({row["sampleid"] for row in source_samples}) != 107
    ):
        raise ValueError("Native owner population differs")
    two = input_root / TWO_PRODUCT
    five = HERE / "five-panel-product"
    read_lra_product(two, expected_manifest_sha256=TWO_MANIFEST)
    read_lra_product(five, expected_manifest_sha256=FIVE_MANIFEST)
    request_two = json.loads((two / "request.json").read_bytes())
    request_five = json.loads((five / "request.json").read_bytes())
    validate_historical_request(
        request_two,
        input_root=input_root,
        archived_lock=ARCHIVED_LOCK,
    )
    validate_historical_request(
        request_five,
        input_root=input_root,
        archived_lock=ARCHIVED_LOCK,
    )
    _check_parameters(input_root, request_two, request_five)
    if (
        request_two["taxa"] != protocol["panels"]["two"]
        or request_five["taxa"] != protocol["panels"]["five"]
    ):
        raise ValueError("Reader product taxa differ")
    factors_two = _factors(two)
    factors = _factors(five)
    if set(factors) != set(protocol["panels"]["five"]) or any(
        factors[name] != factors_two[name] for name in protocol["panels"]["two"]
    ):
        raise ValueError("Common factor axis differs")
    ppes = {
        row["taxon"]: Decimal(str(row["ppe"])) for row in request_five["parameters"]
    }
    edges = protocol["window_edges_bp"]
    windows: dict[int, list[dict[str, Any]]] = {i: [] for i in range(len(edges) - 1)}
    outside: list[dict[str, Any]] = []
    missing: list[dict[str, Any]] = []
    for sample in source_samples:
        ages = [
            age
            for age in sample["ages"]
            if age["chronologyid"] == protocol["chronology_id"]
        ]
        if len(ages) != 1 or ages[0]["agetype"] != "Calibrated radiocarbon years BP":
            raise ValueError("Native chronology differs")
        age = ages[0]
        cells = [
            cell
            for cell in sample["datum"]
            if cell["element"] == "pollen" and cell["units"] == "NISP"
        ]
        counts: dict[str, int] = {}
        absent = []
        for name in protocol["panels"]["five"]:
            hits = [cell["value"] for cell in cells if cell["variablename"] == name]
            if len(hits) != 1:
                absent.append(name)
            else:
                counts[name] = hits[0]
        if absent:
            missing.append({"sample_id": sample["sampleid"], "labels": absent})
        row = {
            "sample_id": sample["sampleid"],
            "age": age["age"],
            "ageyounger": age["ageyounger"],
            "ageolder": age["ageolder"],
            "counts": counts,
            "missing": absent,
            "full_nisp": sum(cell["value"] for cell in cells),
        }
        index = next(
            (
                i
                for i, (left, right) in enumerate(zip(edges, edges[1:], strict=False))
                if left <= age["age"] < right
            ),
            None,
        )
        if index is None:
            outside.append(row)
        else:
            windows[index].append(row)
    if (
        missing != expected["missing_native_measurements"]
        or outside != expected["outside_window_grid"]
    ):
        raise ValueError("Native missingness or outside-grid population differs")
    if len(saved_windows) != len(windows):
        raise ValueError("Window inventory differs")
    loo_index = 0
    singletons = 0
    largest_gap = 0.0
    for index, rows in windows.items():
        saved = saved_windows[index]
        if (
            saved["younger"] != edges[index]
            or saved["older"] != edges[index + 1]
            or saved["owners"] != len(rows)
        ):
            raise ValueError("Window support differs")
        if not rows:
            if saved["status"] != "empty":
                raise ValueError("Empty window was promoted")
            continue
        two_counts, two_cover = _compute(rows, protocol["panels"]["two"], factors, ppes)
        bad = [row["sample_id"] for row in rows if row["missing"]]
        status = "five_refused_missing_native_measurement" if bad else "five_complete"
        if (
            saved["status"] != status
            or saved["sample_ids"] != [row["sample_id"] for row in rows]
            or saved["full_nisp"] != sum(row["full_nisp"] for row in rows)
            or saved["two_panel_n"] != sum(two_counts)
            or saved["missing_five_owners"] != bad
            or not np.allclose(saved["two_fraction"], two_cover, rtol=0, atol=1e-12)
        ):
            raise ValueError(
                "Window denominator, missingness or two-panel result differs"
            )
        if not bad:
            five_counts, five_cover = _compute(
                rows, protocol["panels"]["five"], factors, ppes
            )
            induced = np.array([five_cover[0], five_cover[3]])
            induced /= induced.sum()
            gap = float(np.max(np.abs(induced - two_cover)))
            largest_gap = max(largest_gap, gap)
            if (
                saved["five_panel_n"] != sum(five_counts)
                or gap > 1e-12
                or not np.allclose(
                    saved["five_fraction"], five_cover, rtol=0, atol=1e-12
                )
            ):
                raise ValueError("Five-panel or induced two-panel result differs")
        if len(rows) == 1:
            singletons += 1
            held = saved_loo[loo_index]
            if held != {
                "younger": edges[index],
                "older": edges[index + 1],
                "sample_id": rows[0]["sample_id"],
                "status": "one_sample_leave_one_out_undefined",
            }:
                raise ValueError("Singleton leave-one-out refusal differs")
            loo_index += 1
            continue
        for row in rows:
            kept = [other for other in rows if other["sample_id"] != row["sample_id"]]
            kept_counts, kept_cover = _compute(
                kept, protocol["panels"]["two"], factors, ppes
            )
            held = saved_loo[loo_index]
            if (
                held["younger"] != edges[index]
                or held["older"] != edges[index + 1]
                or held["omitted_sample_id"] != row["sample_id"]
                or held["kept_sample_ids"] != [other["sample_id"] for other in kept]
                or held["kept_panel_n"] != sum(kept_counts)
                or abs(held["betula_fraction"] - kept_cover[0]) > 1e-12
                or abs(held["betula_delta"] - (kept_cover[0] - two_cover[0])) > 1e-12
                or held["scope"]
                != "subset sensitivity, not a full native point-window cohort"
            ):
                raise ValueError("Leave-one-out membership or result differs")
            loo_index += 1
    if loo_index != len(saved_loo) or largest_gap > 1e-12:
        raise ValueError("Leave-one-out coverage or subcomposition differs")
    subset = copy.deepcopy(request_two)
    sample = subset["regional"]["samples"][0]
    sample["age_points_bp"] = [19]
    sample["counts"] = [294, 535]
    sample["native_source"]["sample_ids"] = [173174]
    sample["native_source"]["full_pollen_nisp"] = 1206
    _refusal(subset, input_root, "invalid_point_source")
    blocked_index = next(
        index for index, rows in windows.items() if any(row["missing"] for row in rows)
    )
    blocked_rows = windows[blocked_index]
    zero_filled = copy.deepcopy(request_five)
    zero_filled["temporal_matching"]["bins"][0].update(
        younger_bp=edges[blocked_index], older_bp=edges[blocked_index + 1]
    )
    selected = zero_filled["regional"]["samples"][0]
    selected["age_points_bp"] = [row["age"] for row in blocked_rows]
    selected["counts"] = [
        sum(row["counts"].get(name, 0) for row in blocked_rows)
        for name in protocol["panels"]["five"]
    ]
    selected["native_source"]["sample_ids"] = [row["sample_id"] for row in blocked_rows]
    selected["native_source"]["full_pollen_nisp"] = sum(
        row["full_nisp"] for row in blocked_rows
    )
    _refusal(zero_filled, input_root, "invalid_point_source")
    singleton = copy.deepcopy(request_two)
    singleton["temporal_matching"]["bins"][0].update(younger_bp=9700, older_bp=10200)
    empty = singleton["regional"]["samples"][0]
    empty["age_points_bp"] = []
    empty["counts"] = [0, 0]
    empty["native_source"]["sample_ids"] = []
    _refusal(singleton, input_root, "invalid_lra_schema")
    if (
        expected["protocol_sha256"] != PROTOCOL_SHA
        or expected["two_reader_manifest_sha256"] != TWO_MANIFEST
        or expected["five_reader_manifest_sha256"] != FIVE_MANIFEST
        or expected["source_sample_count"] != len(source_samples)
        or expected["total_windows"] != len(windows)
        or expected["occupied_windows"] != sum(bool(rows) for rows in windows.values())
        or expected["five_complete_windows"]
        != sum(row["status"] == "five_complete" for row in saved_windows)
        or expected["five_refused_windows"]
        != sum(
            row["status"] == "five_refused_missing_native_measurement"
            for row in saved_windows
        )
        or expected["empty_windows"]
        != sum(row["status"] == "empty" for row in saved_windows)
        or expected["loo_computed"] != loo_index - singletons
        or expected["loo_singleton_refusals"] != singletons
        or expected["zero_filled_source_refusal"] != "invalid_point_source"
        or expected["first_window"] != saved_windows[0]
        or abs(expected["max_common_subcomposition_absolute_gap"] - largest_gap) > 1e-12
        or expected["scope"]
        != "conditional literal-panel comparison; not chronology uncertainty, full vegetation or field accuracy"
    ):
        raise ValueError("Panel comparison summary differs")
    replay_identity = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    if ordered_output is not None:
        ordered_output.mkdir()
    heldout = _heldout_check(
        windows, edges, factors_two, ppes, saved_loo, ordered_output
    )
    if hashlib.sha256(Path(__file__).read_bytes()).hexdigest() != replay_identity:
        raise ValueError("Replay source changed during ordered execution")
    return {
        "source_owners": len(source_samples),
        "occupied_windows": sum(bool(rows) for rows in windows.values()),
        "five_complete_windows": sum(
            row["status"] == "five_complete" for row in saved_windows
        ),
        "five_refused_windows": sum(
            row["status"] == "five_refused_missing_native_measurement"
            for row in saved_windows
        ),
        "leave_one_out_cases": loo_index - singletons,
        "singleton_refusals": singletons,
        "maximum_subcomposition_gap": largest_gap,
        **heldout,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-root", type=Path, required=True)
    parser.add_argument("--ordered-output", type=Path)
    args = parser.parse_args()
    print(
        json.dumps(
            verify(args.input_root, ordered_output=args.ordered_output), sort_keys=True
        )
    )


if __name__ == "__main__":
    main()
