"""Expose native sample contributions to the previously studied pooled window."""

from __future__ import annotations

import argparse
import hashlib
import json
from math import isfinite
from pathlib import Path
from typing import Any, cast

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


def read_contributions(repository: Path) -> dict[str, Any]:
    """Use the existing native-window audit on the exact public source parts."""
    protocol_raw = (repository / PROTOCOL).read_bytes()
    if hashlib.sha256(protocol_raw).hexdigest() != PROTOCOL_SHA256:
        raise ValueError("BOKE/KRAG pilot protocol identity differs")
    protocol = json.loads(protocol_raw)
    if protocol["window_cal_bp"] != list(WINDOW):
        raise ValueError("Pilot window differs")
    entries: dict[str, Any] = {}
    for name, (filename, size, digest, dataset, unit, chronology) in SOURCES.items():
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
        native = audit_native_window(
            json.loads(raw),
            dataset_id=dataset,
            collection_unit_id=unit,
            chronology_id=chronology,
            window=WINDOW,
        )
        del raw
        entries[name] = {
            "source": source.as_posix(),
            "sha256": digest,
            "dataset_id": dataset,
            "chronology_id": chronology,
            **summarize_contributions(native),
        }
    return {
        "schema_version": "bokesjon-native-sample-contributions.v1",
        "window_cal_bp_half_open": list(WINDOW),
        "protocol_sha256": PROTOCOL_SHA256,
        "screen": "At least twice the smallest positive within-site panel count; descriptive review flag, not an exclusion or scientific threshold.",
        "scope": "Previously exposed point-age selection; no historical membership, uncertainty law, terrestrial denominator, source rights beyond the public data, or scientific admission established.",
        "sites": entries,
    }


def main() -> None:
    """Print a compact account from the pinned public sources."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(read_contributions(args.repository), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
