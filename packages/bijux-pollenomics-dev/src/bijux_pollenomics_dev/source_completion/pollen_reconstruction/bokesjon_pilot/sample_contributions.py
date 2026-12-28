"""Expose native sample contributions to the previously studied pooled window."""

from __future__ import annotations

import argparse
from decimal import Decimal
from fractions import Fraction
import hashlib
import json
from math import isfinite
from pathlib import Path
from typing import Any, cast

from .count_dispositions import validate_window_counts
from .taxa.native import audit_native_window

PROTOCOL = Path("reports/science/pollen-reconstruction/bokesjon-pilot/protocol.json")
PROTOCOL_SHA256 = "42a19572a595459d10008579d8ab6aec2aeeecf55005605871c5c51bc569bbf2"
SOURCES = {
    "BOKE": (
        "part-008.json",
        24477671,
        "9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134",
        54001,
        39241,
        38422,
    ),
    "KRAG": (
        "part-005.json",
        23953555,
        "93a673c6fa66522667be2292cda076489330cbe1b5da8cea6b000d9c124c10cc",
        23013,
        16622,
        13366,
    ),
}
WINDOW = (2700, 3200)


def _number(value: object) -> bool:
    if type(value) not in (int, float):
        return False
    try:
        return isfinite(cast(float, value))
    except OverflowError:
        return False


def summarize_contributions(account: dict[str, Any]) -> dict[str, Any]:
    """Summarize literal sample counts without turning missing cells into zeros."""
    samples = account["samples"]
    ids = [row["sample_id"] for row in samples]
    if (
        account["window"] != list(WINDOW)
        or account["unassignable_age_sample_ids"]
        or not ids
        or len(ids) != len(set(ids))
        or ids != account["selected_sample_ids"]
    ):
        raise ValueError("Selected native sample support differs")
    panel: dict[str, dict[int, int | None]] = {}
    for name in ("Betula", "Ulmus"):
        matches = [row for row in account["taxon_axis"] if row["native_label"] == name]
        if len(matches) != 1:
            raise ValueError("Selected native taxon identity is missing or ambiguous")
        cells = matches[0]["cells"]
        if len(cells) != len(ids) or {cell["sample_id"] for cell in cells} != set(ids):
            raise ValueError("Selected native taxon sample support differs")
        values: dict[int, int | None] = {}
        for cell in cells:
            value = cell["count"]
            if value is None:
                if cell["state"] in ("reported_positive", "reported_zero"):
                    raise ValueError("Reported panel count is missing")
            elif (
                type(value) is not int
                or value < 0
                or cell["state"] != ("reported_positive" if value else "reported_zero")
            ):
                raise ValueError("Reported panel count is invalid")
            values[cell["sample_id"]] = value
        panel[name] = values
    rows = []
    for sample in samples:
        sid = sample["sample_id"]
        pollen = sample["pollen_N"]
        if (
            type(pollen) is not int
            or pollen <= 0
            or sample["pollen_denominator_status"] != "complete_literal_reported_rows"
        ):
            raise ValueError("Complete literal pollen denominator required")
        ages = [
            age
            for age in sample["native_ages"]
            if age.get("chronologyid") == account["chronology_id"]
        ]
        if (
            len(ages) != 1
            or not _number(ages[0].get("age"))
            or not WINDOW[0] <= ages[0]["age"] < WINDOW[1]
        ):
            raise ValueError("Selected calibrated point age differs")
        age = ages[0]
        younger, older = age.get("ageyounger"), age.get("ageolder")
        if younger is None and older is None:
            age_status = "not_reported"
        elif younger is None or older is None:
            age_status = "incomplete"
        elif (
            not _number(younger)
            or not _number(older)
            or younger > age["age"]
            or older < age["age"]
        ):
            raise ValueError("Reported age bounds differ")
        else:
            age_status = (
                "crosses_window"
                if younger < WINDOW[0] or older >= WINDOW[1]
                else "within_window"
            )
        counts = {name: panel[name][sid] for name in panel}
        panel_n = (
            sum(x for x in counts.values() if x is not None)
            if all(x is not None for x in counts.values())
            else None
        )
        if panel_n is not None and panel_n > pollen:
            raise ValueError("Panel count exceeds the reported pollen denominator")
        rows.append(
            {
                "sample_id": sid,
                "age_cal_bp": age["age"],
                "age_younger": younger,
                "age_older": older,
                "age_bounds_status": age_status,
                "pollen_N": pollen,
                "panel_counts": counts,
                "panel_N": panel_n,
            }
        )
    full = sum(row["pollen_N"] for row in rows)
    if full != account["window_native_pollen_N"]:
        raise ValueError("Full native pollen denominator differs")
    complete = all(row["panel_N"] is not None for row in rows)
    total = sum(row["panel_N"] for row in rows) if complete else None
    positive = [
        row["panel_N"]
        for row in rows
        if row["panel_N"] is not None and row["panel_N"] > 0
    ]
    for row in rows:
        row["pollen_share"] = row["pollen_N"] / full
        row["panel_share"] = (
            row["panel_N"] / total if total and row["panel_N"] is not None else None
        )
        row["panel_count_at_least_twice_smallest"] = (
            row["panel_N"] >= 2 * min(positive)
            if complete and len(positive) >= 2
            else None
        )
    return {"full_pollen_N": full, "panel_N": total, "samples": rows}


def _pinned_bytes(path: Path, size: int, digest: str) -> bytes:
    with path.open("rb") as stream:
        raw = stream.read(size + 1)
    if len(raw) != size or hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Source identity differs: {path.name}")
    return raw


def summarize_age_membership(account: dict[str, Any]) -> dict[str, Any]:
    """Separate selected point ages from source-reported marginal overlap."""
    if account["window"] != list(WINDOW):
        raise ValueError("Selected age window differs")
    rows = account["age_accounting"]
    ids = [row["sample_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate sample owner")
    point: list[int] = []
    overlap: list[int] = []
    outside: list[int] = []
    unknown: list[int] = []
    dispositions = []
    for row in rows:
        owner = row["sample_id"]
        if type(owner) is not int or owner <= 0:
            raise ValueError("Invalid native sample owner")
        matches = row["selected_age_matches"]
        if len(matches) > 1:
            raise ValueError("Duplicate selected chronology")
        reason = "missing_selected_chronology"
        state = "unknown"
        if matches:
            age = matches[0]
            if age.get("chronologyid") != account["chronology_id"]:
                raise ValueError("Selected chronology identity differs")
            value, younger, older = (
                age.get(name) for name in ("age", "ageyounger", "ageolder")
            )
            valid_point = age.get(
                "agetype"
            ) == "Calibrated radiocarbon years BP" and _number(value)
            bounds_compatible = (
                valid_point
                and (younger is None or _number(younger) and younger <= value)
                and (older is None or _number(older) and value <= older)
            )
            if bounds_compatible and WINDOW[0] <= value < WINDOW[1]:
                point.append(owner)
            if not valid_point:
                reason = "invalid_selected_point_age"
            elif not bounds_compatible:
                reason = "invalid_marginal_bounds"
            elif younger is None or older is None:
                reason = "missing_marginal_bounds"
            elif younger < WINDOW[1] and older >= WINDOW[0]:
                state, reason = (
                    "overlap",
                    "reported_closed_bounds_overlap_half_open_window",
                )
            else:
                state, reason = (
                    "outside",
                    "reported_closed_bounds_outside_half_open_window",
                )
        {"overlap": overlap, "outside": outside, "unknown": unknown}[state].append(
            owner
        )
        dispositions.append(
            {"sample_id": owner, "marginal_status": state, "reason": reason}
        )
    if point != account["selected_sample_ids"]:
        raise ValueError("Point-selected source membership differs")
    return {
        "point_selected_sample_ids": point,
        "marginal_overlap_sample_ids": overlap,
        "marginal_outside_sample_ids": outside,
        "marginal_unknown_sample_ids": unknown,
        "sample_dispositions": dispositions,
        "scope": "Point selection and marginal overlap are distinct. Reported bounds do not define inclusion probabilities or a joint age law; overlap does not admit an owner into the model cohort.",
    }


def _exact_shares(summary: dict[str, Any]) -> list[dict[str, Any]]:
    """Keep exact owner shares on the same denominators as the source account."""

    def ratio(numerator: int, denominator: int) -> dict[str, int]:
        exact = Fraction(numerator, denominator)
        return {"numerator": exact.numerator, "denominator": exact.denominator}

    return [
        {
            "sample_id": row["sample_id"],
            "pollen_share": ratio(row["pollen_N"], summary["full_pollen_N"]),
            "panel_share": (
                ratio(row["panel_N"], summary["panel_N"])
                if row["panel_N"] is not None and summary["panel_N"]
                else None
            ),
        }
        for row in summary["samples"]
    ]


def _exact_panel_composition(summary: dict[str, Any]) -> dict[str, Any]:
    """Close the complete pooled Betula–Ulmus count panel as exact ratios."""
    total = summary["panel_N"]
    if total is None:
        return {"status": "unknown_incomplete_panel", "taxa": None}
    if total == 0:
        return {"status": "undefined_zero_panel", "taxa": None}
    taxa = {}
    for name in ("Betula", "Ulmus"):
        count = sum(row["panel_counts"][name] for row in summary["samples"])
        ratio = Fraction(count, total)
        taxa[name] = {"numerator": ratio.numerator, "denominator": ratio.denominator}
    return {"status": "complete", "panel_N": total, "taxa": taxa}


def read_contributions(
    repository: Path,
    *,
    sites: tuple[str, ...] = ("BOKE", "KRAG"),
    include_age_membership: bool = False,
    include_sampled_age_depth: bool = False,
    include_exact_shares: bool = False,
    include_panel_composition: bool = False,
    point_age_checker: Path | None = None,
    sampled_order_checker: Path | None = None,
    include_krageholm_chronology: bool = False,
    krageholm_point_checker: Path | None = None,
    krageholm_marginal_checker: Path | None = None,
    count_disposition_checker: Path | None = None,
) -> dict[str, Any]:
    """Use the native-window audit on the explicitly selected source parts."""
    if (
        not sites
        or len(set(sites)) != len(sites)
        or any(name not in SOURCES for name in sites)
    ):
        raise ValueError("Select distinct known source sites")
    if include_sampled_age_depth and sites != ("BOKE",):
        raise ValueError("Sampled age/depth account requires the BOKE source only")
    if point_age_checker is not None and sites != ("BOKE",):
        raise ValueError("Point age checker requires the BOKE source only")
    if sampled_order_checker is not None and not include_sampled_age_depth:
        raise ValueError("Sampled order checker requires the sampled age/depth account")
    if include_krageholm_chronology and "KRAG" not in sites:
        raise ValueError("KRAG chronology account requires the KRAG source")
    if (
        krageholm_point_checker or krageholm_marginal_checker
    ) and not include_krageholm_chronology:
        raise ValueError("KRAG checkers require the KRAG chronology account")
    protocol_raw = (repository / PROTOCOL).read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("BOKE/KRAG pilot protocol identity differs")
    protocol = json.loads(protocol_raw)
    if protocol["window_cal_bp"] != list(WINDOW):
        raise ValueError("Pilot window differs")
    entries: dict[str, Any] = {}
    for name, (filename, size, digest, dataset, unit, chronology) in SOURCES.items():
        if name not in sites:
            continue
        expected = {
            "dataset_id": dataset,
            "site_id": 28872 if name == "BOKE" else 3204,
            "collection_unit_id": unit,
            "chronology_id": chronology,
        }
        if protocol["identities"][name] != expected:
            raise ValueError("Pilot source identity differs")
        source = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads") / filename
        raw = _pinned_bytes(repository / source, size, digest)
        decoded = json.loads(raw)
        native = audit_native_window(
            decoded,
            dataset_id=dataset,
            collection_unit_id=unit,
            chronology_id=chronology,
            window=WINDOW,
        )
        if point_age_checker is not None:
            from .point_membership import check_bokesjon_points

            check_bokesjon_points(decoded, native, point_age_checker)
            if _pinned_bytes(repository / source, size, digest) != raw:
                raise ValueError("Bokesjon source changed during point check")
            if (repository / PROTOCOL).read_bytes() != protocol_raw:
                raise ValueError("Bokesjon protocol changed during point check")
        chronology_account = None
        contribution_refusal = None
        if name == "KRAG" and include_krageholm_chronology:
            from .chronology_membership import (
                reconcile_krageholm_chronology,
                reconcile_krageholm_model_panel,
            )

            chronology_account = reconcile_krageholm_chronology(
                json.loads(raw, parse_float=Decimal),
                expected,
                WINDOW,
                point_checker=krageholm_point_checker,
                marginal_checker=krageholm_marginal_checker,
            )
            rows = chronology_account["owners"]
            refused = {r["sample_id"] for r in rows if r["point_status"] == "refused"}
            selected = [r for r in rows if r["point_status"] == "selected"]
            if [r["sample_id"] for r in rows] != [
                r["sample_id"] for r in native["age_accounting"]
            ] or [r["sample_id"] for r in selected] != [
                owner for owner in native["selected_sample_ids"] if owner not in refused
            ]:
                raise ValueError(
                    "KRAG exact chronology and native pollen owners differ"
                )
            if refused or native["unassignable_age_sample_ids"]:
                contribution_refusal = "unavailable_unassignable_ages"
            elif any(r["pollen_N"] is None for r in selected):
                contribution_refusal = "unavailable_invalid_pollen_denominator"
            chronology_account["conditional_model_panel"] = (
                None
                if contribution_refusal
                else reconcile_krageholm_model_panel(repository, decoded, rows, WINDOW)
            )
            if (krageholm_point_checker or krageholm_marginal_checker) and (
                _pinned_bytes(repository / source, size, digest) != raw
                or (repository / PROTOCOL).read_bytes() != protocol_raw
            ):
                raise ValueError(
                    "KRAG source or protocol changed during the chronology check"
                )
        curve = None
        if include_sampled_age_depth:
            from .sampled_age_depth import summarize

            curve_source = json.loads(raw, parse_float=Decimal)
            curve = summarize(curve_source)
            if sampled_order_checker is not None:
                from .sampled_order import check_sampled_order

                checked = check_sampled_order(
                    curve_source, curve, sampled_order_checker
                )
                curve["exact_adjacent_check"] = (
                    "verified"
                    if checked
                    else "vacuous_no_comparisons"
                    if curve["adjacent_comparisons"] == 0
                    else "unresolved"
                )
                if _pinned_bytes(repository / source, size, digest) != raw:
                    raise ValueError(
                        "Bokesjon source changed during sampled order check"
                    )
                if (repository / PROTOCOL).read_bytes() != protocol_raw:
                    raise ValueError(
                        "Bokesjon protocol changed during sampled order check"
                    )
        if (include_age_membership or include_sampled_age_depth) and native[
            "unassignable_age_sample_ids"
        ]:
            contribution_refusal = "unavailable_unassignable_ages"
        if count_disposition_checker is not None and not contribution_refusal:
            if native["unassignable_age_sample_ids"]:
                contribution_refusal = "unavailable_unassignable_ages"
            elif not native["samples"]:
                contribution_refusal = "unavailable_no_selected_observations"
            elif any(not row["pollen_N"] for row in native["samples"]):
                contribution_refusal = "unavailable_invalid_pollen_denominator"
        contributions: dict[str, Any] = (
            {"source_contribution_status": contribution_refusal}
            if contribution_refusal
            else summarize_contributions(native)
        )
        if count_disposition_checker is not None and contribution_refusal in {
            "unavailable_unassignable_ages",
            "unavailable_no_selected_observations",
        }:
            contributions["count_dispositions"] = {"status": contribution_refusal}
        audit_refused_counts = (
            count_disposition_checker is not None
            and contribution_refusal == "unavailable_invalid_pollen_denominator"
        )
        if not contribution_refusal or audit_refused_counts:
            partition = validate_window_counts(raw, native)
            if not contribution_refusal and any(
                row["panel_counts"]
                != {
                    taxon: partition.counts_by_sample[row["sample_id"]].get(taxon)
                    for taxon in ("Betula", "Ulmus")
                }
                for row in contributions["samples"]
            ):
                raise ValueError(
                    "Pooled panel contributions differ from the native roster"
                )
            if count_disposition_checker is not None:
                if not partition.observations:
                    contributions["count_dispositions"] = {
                        "status": "unavailable_no_selected_observations"
                    }
                else:
                    checker_sha256 = hashlib.sha256(
                        count_disposition_checker.read_bytes()
                    ).hexdigest()
                    partition.check_represented_nisp(count_disposition_checker)
                    if (
                        _pinned_bytes(repository / source, size, digest) != raw
                        or (repository / PROTOCOL).read_bytes() != protocol_raw
                        or hashlib.sha256(
                            count_disposition_checker.read_bytes()
                        ).hexdigest()
                        != checker_sha256
                    ):
                        raise ValueError(
                            "Source or checker changed during count disposition check"
                        )
                    contributions["count_dispositions"] = {
                        **partition.summary(),
                        "status": "verified_represented_native_counts",
                        "checker_sha256": checker_sha256,
                    }
        del raw
        entries[name] = {
            "source": source.as_posix(),
            "sha256": digest,
            "dataset_id": dataset,
            "chronology_id": chronology,
            **contributions,
        }
        if (
            include_exact_shares or include_panel_composition
        ) and not contribution_refusal:
            entries[name]["exact_shares"] = _exact_shares(entries[name])
        if include_panel_composition and not contribution_refusal:
            entries[name]["exact_panel_composition"] = _exact_panel_composition(
                entries[name]
            )
        if include_age_membership:
            entries[name]["age_membership"] = summarize_age_membership(native)
        if curve is not None:
            entries[name]["sampled_age_depth"] = curve
        if chronology_account is not None:
            entries[name]["chronology_membership"] = chronology_account
    return {
        "schema_version": "bokesjon-native-sample-contributions.v1",
        "window_cal_bp_half_open": list(WINDOW),
        "protocol_sha256": PROTOCOL_SHA256,
        "screen": "At least twice the smallest positive within-site panel count; descriptive review flag, not an exclusion or scientific threshold.",
        "scope": "Previously exposed point-age selection; no historical membership, uncertainty law, terrestrial denominator, source rights beyond the public data, or scientific admission established.",
        **(
            {
                "exact_share_scope": "Reduced rational shares of source-reported counts in the selected point-age window; these are sample contributions, not vegetation cover or certain age membership."
            }
            if include_exact_shares or include_panel_composition
            else {}
        ),
        **(
            {
                "exact_panel_scope": "Pooled Betula–Ulmus pollen count composition; not vegetation cover or certain age membership."
            }
            if include_panel_composition
            else {}
        ),
        "sites": entries,
    }


def verify_exact_shares(
    repository: Path,
    candidate: dict[str, Any],
    *,
    require_panel_composition: bool = False,
) -> None:
    """Recompute the complete exact-share account from its pinned public sources."""
    if not isinstance(candidate, dict):
        raise ValueError("Source-bound exact shares differ")
    sites = candidate.get("sites", {})
    include_ages = isinstance(sites, dict) and any(
        isinstance(site, dict) and "age_membership" in site for site in sites.values()
    )
    include_panel = require_panel_composition or "exact_panel_scope" in candidate
    expected = read_contributions(
        repository,
        include_age_membership=include_ages,
        include_exact_shares=True,
        include_panel_composition=include_panel,
    )
    try:
        if json.dumps(candidate, sort_keys=True, allow_nan=False) != json.dumps(
            expected, sort_keys=True, allow_nan=False
        ):
            raise ValueError("Source-bound exact shares differ")
    except (TypeError, ValueError) as error:
        raise ValueError("Source-bound exact shares differ") from error


def _unique_json_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    """Reject ambiguous objects at every level of a submitted account."""
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON field in exact-share account")
        result[key] = value
    return result


def summarize_algal_observations(
    samples: list[dict[str, Any]], selected_ids: list[int]
) -> dict[str, Any]:
    """Retain two native observation roles without treating omissions as zeros."""
    roles = {
        202: ("generic", "Pediastrum", "spore"),
        33383: ("species", "Pseudopediastrum boryanum", "cell"),
    }
    owners: list[dict[str, Any]] = []
    seen: set[int] = set()
    presence = dict.fromkeys(("both", "generic_only", "species_only", "neither"), 0)
    for sample in samples:
        owner = sample["sampleid"]
        if type(owner) is not int or owner <= 0 or owner in seen:
            raise ValueError("Invalid or duplicate sample owner")
        seen.add(owner)
        rows = sample["datum"]
        if not isinstance(rows, list):
            raise ValueError("Invalid native observations")
        entry: dict[str, Any] = {"sample_id": owner}
        found = []
        for taxon, (role, label, element) in roles.items():
            matches = [
                (i, row)
                for i, row in enumerate(rows)
                if row.get("taxonid") == taxon or row.get("variablename") == label
            ]
            if len(matches) > 1:
                raise ValueError("Duplicate algal observation")
            found.append(bool(matches))
            if not matches:
                entry[role] = {"state": "not_reported", "count": None}
                continue
            ordinal, row = matches[0]
            value = row.get("value")
            if (
                row.get("taxonid") != taxon
                or row.get("variablename") != label
                or row.get("element") != element
                or row.get("elementtype") != element
                or row.get("units") != "NISP"
                or "context" not in row
                or row["context"] is not None
                or type(value) is not int
                or value < 0
            ):
                raise ValueError("Invalid native algal observation")
            entry[role] = {
                "state": "reported_positive" if value else "reported_zero",
                "count": value,
                "taxon_id": taxon,
                "name": label,
                "element": element,
                "elementtype": element,
                "units": "NISP",
                "context": None,
                "datum_index": ordinal,
            }
        key = (
            "both"
            if all(found)
            else "generic_only"
            if found[0]
            else "species_only"
            if found[1]
            else "neither"
        )
        presence[key] += 1
        owners.append(entry)
    if len(set(selected_ids)) != len(selected_ids) or any(
        type(x) is not int or x not in seen for x in selected_ids
    ):
        raise ValueError("Invalid selected sample owners")
    return {
        "source_sample_count": len(owners),
        "pilot_sample_ids": selected_ids,
        "presence_counts": presence,
        "samples": owners,
        "summation_supported": False,
        "pollen_denominator_admission": False,
    }


def read_algal_observations(repository: Path) -> dict[str, Any]:
    """Read native algal observations from the pinned public BOKE source."""
    protocol_raw = (repository / PROTOCOL).read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("Pilot protocol identity differs")
    protocol = json.loads(protocol_raw)
    filename, size, digest, dataset, unit, chronology = SOURCES["BOKE"]
    if protocol["window_cal_bp"] != list(WINDOW) or protocol["identities"]["BOKE"] != {
        "dataset_id": dataset,
        "site_id": 28872,
        "collection_unit_id": unit,
        "chronology_id": chronology,
    }:
        raise ValueError("Pilot source identity differs")
    source = Path("data/neotoma/raw/neotoma_pollen_dataset_downloads") / filename
    payload = json.loads(_pinned_bytes(repository / source, size, digest))
    native = audit_native_window(
        payload,
        dataset_id=dataset,
        collection_unit_id=unit,
        chronology_id=chronology,
        window=WINDOW,
    )
    if native["unassignable_age_sample_ids"]:
        raise ValueError("Source contains unassignable sample ages")
    matches = [
        row["site"]["collectionunit"]["dataset"]
        for row in payload["rows"]
        if row["site"]["dataset"]["datasetid"] == dataset
    ]
    if len(matches) != 1 or matches[0]["datasetid"] != dataset:
        raise ValueError("Source dataset owner differs")
    return {
        "schema_version": "bokesjon-native-algal-observations.v1",
        "source": source.as_posix(),
        "sha256": digest,
        "protocol_sha256": PROTOCOL_SHA256,
        "dataset_id": dataset,
        "collection_unit_id": unit,
        "chronology_id": chronology,
        "window_cal_bp_half_open": list(WINDOW),
        "source_dois": ["10.21233/0msh-1a51", "10.21233/A5HN-WW50"],
        "attribution": [
            "Neotoma Paleoecology Database",
            "European Pollen Database",
            "Marie-José Gaillard-Lemdahl (pollen)",
            "Anna-Kari Trondman (chronology)",
        ],
        "rights": "CC BY 4.0; the alternative DOI also carries a Local Contexts Open to Collaborate notice. These public source terms do not license private workbooks.",
        "scope": "Literal native records; omitted records are unknown, not observed absence. The two roles are not established as additive or biologically equivalent.",
        **summarize_algal_observations(
            matches[0]["samples"], native["selected_sample_ids"]
        ),
    }


def _cereal_union_bounds(
    first: int | None, second: int | None
) -> dict[str, int | None]:
    """Bound the conditional union without treating unreported cells as zero."""
    known = [count for count in (first, second) if count is not None]
    return {
        "lower": max(known) if known else None,
        "upper": sum(known) if len(known) == 2 else None,
    }


def read_sedge_review(repository: Path) -> dict[str, Any]:
    """Compare source-owned sedge and family rows without a denominator rollup."""
    protocol_raw = (repository / PROTOCOL).read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("BOKE/KRAG pilot protocol identity differs")
    protocol = json.loads(protocol_raw)
    if protocol["window_cal_bp"] != list(WINDOW) or protocol["identities"]["KRAG"] != {
        "dataset_id": 23013,
        "site_id": 3204,
        "collection_unit_id": 16622,
        "chronology_id": 13366,
    }:
        raise ValueError("Pilot source identity differs")
    definitions = (
        repository / "data/neotoma/raw/bokesjon-core-sources/taxon-definitions"
    )
    chain = (
        (
            33953,
            26933,
            "AQVP",
            "d71b098aeb19ab2e6e89e4159ae06d1c9a8719fc0e28b55f34dff8aac17b3da6",
        ),
        (
            26933,
            40113,
            "AQVP",
            "a75e1f423a6f98e4a4827eb4e50518f117f429a3e7ad221ddd5e49cac0dd0ca9",
        ),
        (
            40113,
            40110,
            None,
            "ef593a791bf631377db2a464c378788d8d4e8bba72e8981425ac81a0a4b9d216",
        ),
        (
            40110,
            74,
            None,
            "790929877a8b36c544f92f93c24b02edb164468432ec6cc634eca62d202bb5b5",
        ),
        (
            74,
            None,
            None,
            "27b3703aba9095524683ea7f115afe509be5d91c26f64e60ed7f5c67885911c9",
        ),
    )
    for taxon, parent, group, digest in chain:
        path = definitions / f"taxon-{taxon}.json"
        raw = path.read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError("Taxon definition identity differs")
        rows = json.loads(raw)["data"]
        if len(rows) != 1 or rows[0]["taxonid"] != taxon:
            raise ValueError("Taxon definition owner differs")
        if parent is not None and rows[0]["highertaxonid"] != parent:
            raise ValueError("Taxon hierarchy differs")
        if group is not None and rows[0]["ecolgroup"] != group:
            raise ValueError("Taxon ecological group differs")
    filename, size, digest, dataset, unit, chronology = SOURCES["KRAG"]
    path = repository / "data/neotoma/raw/neotoma_pollen_dataset_downloads" / filename
    raw_source = _pinned_bytes(path, size, digest)
    native = audit_native_window(
        json.loads(raw_source),
        dataset_id=dataset,
        collection_unit_id=unit,
        chronology_id=chronology,
        window=WINDOW,
    )
    if native["site_id"] != 3204 or native["unassignable_age_sample_ids"]:
        raise ValueError("Native source identity or selection differs")
    axis = {}
    for taxon in (74, 427, 1947, 33953):
        matches = [row for row in native["taxon_axis"] if row["taxon_id"] == taxon]
        if len(matches) != 1:
            raise ValueError("Unique taxon row required")
        cells = matches[0]["cells"]
        if [c["sample_id"] for c in cells] != native["selected_sample_ids"]:
            raise ValueError("Taxon sample support differs")
        axis[taxon] = cells
    rows = []
    for index, sample in enumerate(native["samples"]):
        cells = {}
        for name, taxon in (
            ("family", 74),
            ("sedge", 33953),
            ("cereal_undifferentiated", 427),
            ("cereal_type", 1947),
        ):
            cell = axis[taxon][index]
            cells[name] = {"count": cell["count"], "state": cell["state"]}
        rows.append(
            {
                "sample_id": sample["sample_id"],
                "depth_cm": sample["depth"],
                "reported_pollen_nisp": sample["pollen_N"],
                "selected_age": next(
                    age
                    for age in sample["native_ages"]
                    if age["chronologyid"] == chronology
                ),
                **cells,
                "cereal_union_bounds": _cereal_union_bounds(
                    cells["cereal_undifferentiated"]["count"],
                    cells["cereal_type"]["count"],
                ),
            }
        )
    bounds = [row["cereal_union_bounds"] for row in rows]
    return {
        "schema_version": "krageholm-sedge-review.v1",
        "cereal_union_bounds": {
            "lower": (
                sum(bound["lower"] for bound in bounds if bound["lower"] is not None)
                if any(bound["lower"] is not None for bound in bounds)
                else None
            ),
            "upper": (
                sum(bound["upper"] for bound in bounds if bound["upper"] is not None)
                if all(bound["upper"] is not None for bound in bounds)
                else None
            ),
        },
        "cereal_ppe_excluded_unique_grains": None,
        "cereal_union_condition": "Conditional on categories counting grains from a shared universe within each sample and distinct sample owners counting disjoint grains; overlap is unknown. Omitted cells have unknown counts and no finite upper bound. The source does not establish a unique-grain total, terrestrial denominator, rye split or eligible PPE mapping.",
        "source_sha256": digest,
        "protocol_sha256": PROTOCOL_SHA256,
        "dataset_id": dataset,
        "collection_unit_id": unit,
        "chronology_id": chronology,
        "window_cal_bp_half_open": list(WINDOW),
        "taxon_chain": [item[0] for item in chain],
        "leaf_ecological_group": "AQVP",
        "taxon_names": {
            "74": "Cyperaceae",
            "33953": "Schoenoplectus lacustris subsp. lacustris-type",
            "427": "Poaceae (Cerealia) undiff.",
            "1947": "Poaceae (Cerealia-type)",
        },
        "reported_pollen_nisp": native["window_native_pollen_N"],
        "reported_cereal_nisp": sum(
            cell["count"]
            for row in rows
            for cell in (row["cereal_undifferentiated"], row["cereal_type"])
            if cell["count"] is not None
        ),
        "reported_sedge_nisp": sum(
            row["sedge"]["count"] for row in rows if row["sedge"]["count"] is not None
        ),
        "terrestrial_denominator": None,
        "interpretation": "Reported counts only; omitted cells are not zeros. Family co-occurrence and ancestry do not establish separate counts or terrestrial eligibility. Point-age selection does not establish certain window membership.",
        "samples": rows,
    }


def main() -> None:
    """Print a compact account from the pinned public sources."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--sedge-review", action="store_true")
    group.add_argument("--age-membership", action="store_true")
    group.add_argument("--sampled-age-depth", action="store_true")
    group.add_argument("--krageholm-chronology", action="store_true")
    parser.add_argument("--krageholm-point-checker", type=Path)
    parser.add_argument("--krageholm-marginal-checker", type=Path)
    group.add_argument("--algal-review", action="store_true")
    group.add_argument("--exact-shares", action="store_true")
    group.add_argument("--verify-exact-shares", type=Path)
    group.add_argument("--panel-composition", action="store_true")
    group.add_argument("--verify-panel-composition", type=Path)
    group.add_argument("--count-disposition-checker", type=Path)
    args = parser.parse_args()
    if (
        args.krageholm_point_checker or args.krageholm_marginal_checker
    ) and not args.krageholm_chronology:
        parser.error("KRAG checkers require --krageholm-chronology")
    submitted = args.verify_panel_composition or args.verify_exact_shares
    if submitted is not None:
        with submitted.open("rb") as stream:
            raw = stream.read(1_000_001)
        if len(raw) > 1_000_000:
            raise ValueError("Exact-share account exceeds the input limit")
        candidate = json.loads(raw, object_pairs_hook=_unique_json_fields)
        verify_exact_shares(
            args.repository,
            candidate,
            require_panel_composition=args.verify_panel_composition is not None,
        )
        scope = (
            "source-bound sample shares and pooled panel composition"
            if "exact_panel_scope" in candidate
            else "source-bound sample shares"
        )
        print(json.dumps({"status": "verified", "scope": scope}))
        return
    result = (
        read_sedge_review(args.repository)
        if args.sedge_review
        else read_algal_observations(args.repository)
        if args.algal_review
        else read_contributions(
            args.repository,
            sites=("BOKE",)
            if args.sampled_age_depth
            else ("KRAG",)
            if args.krageholm_chronology
            else ("BOKE", "KRAG"),
            include_age_membership=args.age_membership,
            include_sampled_age_depth=args.sampled_age_depth,
            include_exact_shares=args.exact_shares,
            include_panel_composition=args.panel_composition,
            include_krageholm_chronology=args.krageholm_chronology,
            krageholm_point_checker=args.krageholm_point_checker,
            krageholm_marginal_checker=args.krageholm_marginal_checker,
            count_disposition_checker=args.count_disposition_checker,
        )
    )
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
