"""Account for captured Nordic baseline mixtures against their retained roster."""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction
from hashlib import sha256
import io
import json
from pathlib import Path
import re
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from .baseline_donor_removal import donor_removal_counterfactuals
from .baseline_method_consistency import check_method_consistency
from .captured_target_trace import select_captured_target
from .prediction_scope import (
    CURRENT_ORIGIN,
    HISTORICAL_ORIGIN,
    METHODS,
    SUPPLIED_ORIGIN,
    prepared_input,
    validate_country_predictions,
)
from .represented_mixture import (
    BASELINE_METHODS,
    check_represented_mixtures,
    validate_tolerance,
)
from .represented_roundoff import RoundoffProfile, summarize_observed_roundoff


def _object(content: bytes) -> dict[str, Any]:
    def unique(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        result: dict[str, Any] = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("Duplicate represented mixture JSON key")
            result[key] = value
        return result

    def nonfinite(value: str) -> None:
        raise ValueError(f"Nonfinite represented mixture JSON value: {value}")

    value = json.loads(content, object_pairs_hook=unique, parse_constant=nonfinite)
    if not isinstance(value, dict):
        raise ValueError("Represented mixture JSON root must be an object")
    return value


def _pinned(path: Path, expected: object, limit: int) -> bytes:
    if not isinstance(expected, str) or re.fullmatch(r"[0-9a-f]{64}", expected) is None:
        raise ValueError("Represented mixture input digest is invalid")
    content = read_regular_file(path, max_bytes=limit)
    if sha256(content).hexdigest() != expected:
        raise ValueError("Represented mixture input digest differs")
    return content


def _csv(content: bytes, required: set[str]) -> list[dict[str, str]]:
    reader = csv.DictReader(io.StringIO(content.decode("utf-8")), strict=True)
    if (
        not reader.fieldnames
        or len(set(reader.fieldnames)) != len(reader.fieldnames)
        or not required.issubset(reader.fieldnames)
    ):
        raise ValueError("Represented mixture roster columns differ")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("Represented mixture roster row differs")
    return rows


def check_captured_mixtures(
    source: Path,
    *,
    expected_manifest_sha256: str,
    expected_countries: tuple[str, ...],
    checker: Path,
    tolerance: Fraction,
    prepared_root: Path | None = None,
    include_removal: bool = False,
    include_roundoff: bool = False,
    roundoff_checker: Path | None = None,
    roundoff_profile: RoundoffProfile = "left-fold-binary64-v1",
    target: tuple[str, str, int] | None = None,
) -> dict[str, object]:
    """Check baseline rows against the manifest-bound roster and values.

    A pinned manifest identifies selected bytes, not the producer or source
    authenticity. The caller supplies the country scope and checker identity.
    """
    validate_tolerance(tolerance)
    if roundoff_profile not in ("left-fold-binary64-v1", "runtime-python-sum-v1"):
        raise ValueError("Unsupported roundoff reduction profile")
    if roundoff_profile != "left-fold-binary64-v1" and not include_roundoff:
        raise ValueError("Roundoff profile requires the roundoff account")
    if roundoff_checker is not None and not include_roundoff:
        raise ValueError("Roundoff checker requires the roundoff account")
    if (
        not expected_countries
        or len(set(expected_countries)) != len(expected_countries)
        or any(
            not isinstance(c, str) or re.fullmatch(r"[A-Z]{2}", c) is None
            for c in expected_countries
        )
    ):
        raise ValueError("Represented mixture country scope differs")
    if target is not None and (
        len(target) != 3
        or target[0] not in expected_countries
        or not isinstance(target[1], str)
        or not target[1]
        or type(target[2]) is not int
        or target[2] < 0
    ):
        raise ValueError("Represented mixture target scope differs")
    target_trace: dict[str, object] | None = None
    root = Path(source).absolute()
    manifest = _object(
        _pinned(root / "manifest.json", expected_manifest_sha256, 8 * 1024 * 1024)
    )
    request = manifest.get("input_identity")
    origin = manifest.get("prediction_capture_origin")
    scoped_request = origin in (CURRENT_ORIGIN, SUPPLIED_ORIGIN)
    if origin not in (None, CURRENT_ORIGIN, HISTORICAL_ORIGIN, SUPPLIED_ORIGIN) or (
        origin is None
        and isinstance(request, dict)
        and "prepared_file_sha256" in request
    ):
        raise ValueError("Nordic prediction capture origin differs")
    if origin == HISTORICAL_ORIGIN:
        raise ValueError(
            "Nordic historical predictions did not capture native contributors"
        )
    if scoped_request != (prepared_root is not None):
        raise ValueError(
            "Scoped Nordic contributor verification requires its prepared request"
        )
    if prepared_root is not None:
        supplied = _object(
            read_regular_file(
                prepared_root / "input-manifest.json", max_bytes=8 * 1024 * 1024
            )
        )
        if supplied != request:
            raise ValueError("Nordic captured request identity differs")
    hashes, counts = (
        manifest.get("prediction_sha256"),
        manifest.get("prediction_counts"),
    )
    if (
        manifest.get("schema_version") != "nordic-direct-pollen-results.v1"
        or not isinstance(hashes, dict)
        or not isinstance(counts, dict)
        or set(hashes) != set(expected_countries)
        or set(counts) != set(expected_countries)
    ):
        raise ValueError("Represented mixture manifest country scope differs")
    cohort = _csv(
        _pinned(root / "cohort.csv", manifest.get("cohort_sha256"), 8 * 1024 * 1024),
        {"country", "site_id", "candidate_age_bins"},
    )
    table = _csv(
        _pinned(
            root / "predictions.csv",
            manifest.get("prediction_table_sha256"),
            128 * 1024 * 1024,
        ),
        {
            "country",
            "target_site_id",
            "bin_id",
            "method",
            "prediction_sha256",
            "predicted_fractions",
        },
    )
    expected: dict[str, set[tuple[str, int]]] = {c: set() for c in expected_countries}
    seen_sites: set[tuple[str, str]] = set()
    for cohort_row in cohort:
        country, site = cohort_row["country"], cohort_row["site_id"]
        if country not in expected or not site or (country, site) in seen_sites:
            raise ValueError("Represented mixture cohort identity differs")
        seen_sites.add((country, site))
        bins = (
            cohort_row["candidate_age_bins"].split(";")
            if cohort_row["candidate_age_bins"]
            else []
        )
        for item in bins:
            if not item.isascii() or not item.isdecimal() or str(int(item)) != item:
                raise ValueError("Represented mixture cohort bin differs")
            target_identity = (site, int(item))
            if target_identity in expected[country]:
                raise ValueError("Represented mixture cohort target is duplicated")
            expected[country].add(target_identity)
    table_rows: dict[str, dict[tuple[str, int, str], dict[str, Any]]] = {
        c: {} for c in expected_countries
    }
    for table_row in table:
        country, table_site, bin_text, table_method = (
            table_row["country"],
            table_row["target_site_id"],
            table_row["bin_id"],
            table_row["method"],
        )
        if (
            country not in table_rows
            or not table_site
            or not bin_text.isascii()
            or not bin_text.isdecimal()
            or str(int(bin_text)) != bin_text
            or table_method not in METHODS
            or table_row["prediction_sha256"] != hashes[country]
        ):
            raise ValueError("Represented mixture prediction table identity differs")
        table_identity = (table_site, int(bin_text), table_method)
        if table_identity in table_rows[country]:
            raise ValueError("Represented mixture prediction table row is duplicated")
        table_rows[country][table_identity] = _object(
            table_row["predicted_fractions"].encode()
        )
    result: dict[str, object] = {}
    for country in expected_countries:
        content = _pinned(
            root / f"predictions-{country}.json", hashes[country], 128 * 1024 * 1024
        )
        document = _object(content)
        if prepared_root is not None:
            assert isinstance(request, dict)
            validate_country_predictions(
                document,
                country,
                prepared_input(
                    prepared_root, request, f"inputs/metadata-{country}.json"
                ),
                prepared_input(
                    prepared_root, request, f"inputs/training-{country}.json"
                ),
            )
        rows, refused = document.get("predictions"), document.get("refused_targets")
        if (
            document.get("schema_version") != "nordic-direct-pollen-country-held-out.v1"
            or document.get("country") != country
            or not isinstance(rows, list)
            or not isinstance(refused, list)
            or type(counts[country]) is not int
            or len(rows) != counts[country]
        ):
            raise ValueError("Represented mixture captured population differs")
        observed: set[tuple[str, int, str]] = set()
        selected: list[dict[str, Any]] = []
        for prediction_row in rows:
            if (
                not isinstance(prediction_row, dict)
                or prediction_row.get("country") != country
            ):
                raise ValueError("Represented mixture prediction country differs")
            prediction_site, bin_id, prediction_method = (
                prediction_row.get("target_site_id"),
                prediction_row.get("bin_id"),
                prediction_row.get("method"),
            )
            if (
                not isinstance(prediction_site, str)
                or not prediction_site
                or type(bin_id) is not int
                or bin_id < 0
                or prediction_method not in METHODS
            ):
                raise ValueError("Represented mixture prediction identity differs")
            prediction_identity = (prediction_site, bin_id, prediction_method)
            if prediction_identity in observed:
                raise ValueError(
                    "Represented mixture prediction identity is duplicated"
                )
            observed.add(prediction_identity)
            output = prediction_row.get("prediction_fractions")
            saved = table_rows[country].get(prediction_identity)
            if (
                not isinstance(output, dict)
                or saved is None
                or json.dumps(
                    output, sort_keys=True, separators=(",", ":"), allow_nan=False
                )
                != json.dumps(
                    saved, sort_keys=True, separators=(",", ":"), allow_nan=False
                )
            ):
                raise ValueError("Represented mixture prediction table values differ")
            if prediction_method in BASELINE_METHODS:
                selected.append(prediction_row)
        refused_ids: set[tuple[str, int]] = set()
        for refusal_row in refused:
            if (
                not isinstance(refusal_row, dict)
                or refusal_row.get("country") != country
                or not isinstance(refusal_row.get("site_id"), str)
                or not refusal_row["site_id"]
                or type(refusal_row.get("bin_id")) is not int
                or refusal_row["bin_id"] < 0
                or not isinstance(refusal_row.get("reason"), str)
                or not refusal_row["reason"]
            ):
                raise ValueError("Represented mixture refusal identity differs")
            refusal_identity = (refusal_row["site_id"], refusal_row["bin_id"])
            if refusal_identity in refused_ids:
                raise ValueError("Represented mixture refusal is duplicated")
            refused_ids.add(refusal_identity)
        targets = {(site, bin_id) for site, bin_id, _ in observed}
        if (
            observed != set(table_rows[country])
            or targets & refused_ids
            or targets | refused_ids != expected[country]
            or observed
            != {
                (site, bin_id, method) for site, bin_id in targets for method in METHODS
            }
        ):
            raise ValueError("Represented mixture target or method roster differs")
        method_rows: dict[tuple[str, int], dict[str, dict[str, Any]]] = {}
        for row in selected:
            key = (row["target_site_id"], row["bin_id"])
            method_rows.setdefault(key, {})[row["method"]] = row
        for methods in method_rows.values():
            check_method_consistency(methods)
        prediction_count, checks = (
            check_represented_mixtures(selected, checker, tolerance=tolerance)
            if selected
            else (0, 0)
        )
        if target is not None and target[0] == country:
            target_trace = select_captured_target(
                target,
                expected=expected[country],
                refused=refused,
                methods_by_target=method_rows,
                include_removal=include_removal,
            )
        country_result: dict[str, object] = {
            "predictions": prediction_count,
            "rational_checks": checks,
            "method_selections": len(method_rows),
            "refused_targets": len(refused_ids),
        }
        if include_removal:
            summaries = {
                method: {"changed": 0, "unchanged": 0, "refused": 0}
                for method in sorted(BASELINE_METHODS)
            }
            for methods in method_rows.values():
                for scenario in donor_removal_counterfactuals(methods):
                    method = scenario["method"]
                    assert isinstance(method, str)
                    outcome = (
                        "refused"
                        if scenario["status"] == "refused"
                        else "changed"
                        if scenario["changed"]
                        else "unchanged"
                    )
                    summaries[method][outcome] += 1
            country_result["donor_removal"] = summaries
        if include_roundoff:
            country_result["observed_roundoff"] = summarize_observed_roundoff(
                selected, tolerance, checker=roundoff_checker, profile=roundoff_profile
            )
        result[country] = country_result
    account: dict[str, object] = {
        "manifest_sha256": expected_manifest_sha256,
        "tolerance": str(tolerance),
        "countries": result,
        "scope": "represented input values; source and checker identity require independent custody",
        "prepared_native_operands_checked": scoped_request,
        "capture_origin": origin if scoped_request else "legacy_capture",
    }
    if include_roundoff:
        account["roundoff_scope"] = (
            "host-observed error terms on supplied binary64 values; unversioned left-fold captures use the supplied denominator and donor order without verifying the producer trace; source identity, host encoding and a priori bounds remain separate"
        )
    if target is not None:
        if target_trace is None:
            raise ValueError("Represented mixture target was not accounted")
        account["target"] = target_trace
    if include_removal:
        account["donor_removal_scope"] = (
            "hypothetical reconstructed represented-input changes; not native replay or causal effects"
        )
    return account


def main() -> None:
    """Check a caller-selected retained capture and print its bounded account."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--manifest-sha256", required=True)
    parser.add_argument("--country", action="append", required=True)
    parser.add_argument("--checker", required=True, type=Path)
    parser.add_argument("--tolerance", required=True, type=Fraction)
    parser.add_argument("--prepared-root", type=Path)
    parser.add_argument("--include-removal", action="store_true")
    parser.add_argument("--include-roundoff", action="store_true")
    parser.add_argument("--roundoff-checker", type=Path)
    parser.add_argument(
        "--roundoff-profile",
        choices=("left-fold-binary64-v1", "runtime-python-sum-v1"),
        default="left-fold-binary64-v1",
    )
    parser.add_argument("--target-country")
    parser.add_argument("--target-site")
    parser.add_argument("--target-bin", type=int)
    args = parser.parse_args()
    parts = (args.target_country, args.target_site, args.target_bin)
    if any(value is not None for value in parts) and any(
        value is None for value in parts
    ):
        parser.error("target country, site and bin must be supplied together")
    target = None if all(value is None for value in parts) else parts
    result = check_captured_mixtures(
        args.source,
        expected_manifest_sha256=args.manifest_sha256,
        expected_countries=tuple(args.country),
        checker=args.checker,
        tolerance=args.tolerance,
        prepared_root=args.prepared_root,
        include_removal=args.include_removal,
        include_roundoff=args.include_roundoff,
        roundoff_checker=args.roundoff_checker,
        roundoff_profile=args.roundoff_profile,
        target=target,
    )
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
