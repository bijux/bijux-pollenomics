"""Compare retained Neotoma versions without inventing cross-epoch identities."""

from __future__ import annotations

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
from typing import Any

from .archive.reader import read_neotoma_source_archive_resource


def _sample_roster(samples: object) -> tuple[dict[int, dict[str, Any]], dict[str, int]]:
    if not isinstance(samples, list):
        raise ValueError("Native sample roster must be a list")
    identified: dict[int, dict[str, Any]] = {}
    unresolved = {"missing": 0, "null": 0}
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError("Native sample must be an object")
        if "sampleid" not in sample:
            unresolved["missing"] += 1
            continue
        sample_id = sample["sampleid"]
        if sample_id is None:
            unresolved["null"] += 1
        elif type(sample_id) is not int or sample_id <= 0:
            raise ValueError("Native sample identity must be a positive integer")
        elif sample_id in identified:
            raise ValueError("Duplicate native sample identity")
        else:
            identified[sample_id] = sample
    return identified, unresolved


def _chronology_ids(
    entries: object, *, allow_null_wrapper: bool = False
) -> tuple[list[int], dict[str, int]]:
    if not isinstance(entries, list):
        raise ValueError("Native chronology roster must be a list")
    values: list[int] = []
    unresolved = {"missing": 0, "null": 0, "null_wrapper": 0}
    for entry in entries:
        if not isinstance(entry, dict) or "chronology" not in entry:
            raise ValueError("Native chronology entry must contain a wrapper")
        if entry["chronology"] is None and allow_null_wrapper:
            unresolved["null_wrapper"] += 1
            continue
        if not isinstance(entry["chronology"], dict):
            raise ValueError("Native chronology entry must contain an object")
        if "chronologyid" not in entry["chronology"]:
            unresolved["missing"] += 1
            continue
        value = entry["chronology"]["chronologyid"]
        if value is None:
            unresolved["null"] += 1
        elif type(value) is not int or value <= 0 or value in values:
            raise ValueError("Invalid or duplicate native chronology identity")
        else:
            values.append(value)
    return sorted(values), unresolved


def _field(obj: dict[str, Any], name: str) -> dict[str, Any]:
    return {"present": True, "value": obj[name]} if name in obj else {"present": False}


def _changed_fields(
    left: dict[str, Any], right: dict[str, Any], *, ignore: set[str] | None = None
) -> dict[str, Any]:
    out = {}
    for key in sorted((left.keys() | right.keys()) - (ignore or set())):
        a, b = _field(left, key), _field(right, key)
        if (
            a["present"]
            and b["present"]
            and isinstance(a["value"], dict)
            and isinstance(b["value"], dict)
        ):
            nested = _changed_fields(a["value"], b["value"])
            if nested:
                out[key] = {"object_fields": nested}
        elif json.dumps(a, sort_keys=True, allow_nan=False) != json.dumps(
            b, sort_keys=True, allow_nan=False
        ):
            out[key] = {"current": a, "doi_frozen": b}
    return out


def _index_controls(
    obj: dict[str, Any],
) -> tuple[dict[int, list[dict[str, Any]]], dict[str, int]] | None:
    controls = obj.get("chroncontrols")
    if controls is None:
        return None
    if not isinstance(controls, list):
        raise ValueError("chronology control roster must be a list, null or missing")
    values: dict[int, list[dict[str, Any]]] = {}
    unresolved = {"missing": 0, "null": 0}
    for item in controls:
        if not isinstance(item, dict):
            raise ValueError("control must be an object")
        if "chroncontrolid" not in item:
            unresolved["missing"] += 1
            continue
        identity = item["chroncontrolid"]
        if identity is None:
            unresolved["null"] += 1
        elif type(identity) is not int or identity <= 0:
            raise ValueError("invalid control ID")
        else:
            values.setdefault(identity, []).append(item)
    return values, unresolved


def _controls_delta(left: dict[str, Any], right: dict[str, Any]) -> dict[str, Any]:
    a, b = _index_controls(left), _index_controls(right)
    if a is None or b is None:
        return {
            "status": "roster_unavailable",
            "current": _field(left, "chroncontrols"),
            "doi_frozen": _field(right, "chroncontrols"),
        }
    a_ids, a_unknown = a
    b_ids, b_unknown = b
    ambiguous = {
        key
        for key in a_ids.keys() | b_ids.keys()
        if len(a_ids.get(key, [])) > 1 or len(b_ids.get(key, [])) > 1
    }
    common = (a_ids.keys() & b_ids.keys()) - ambiguous
    return {
        "status": "compared_reported_ids",
        "overlapping_ids": [
            {
                "reported_id": k,
                "changed_fields": _changed_fields(
                    a_ids[k][0], b_ids[k][0], ignore={"chroncontrolid"}
                ),
            }
            for k in sorted(common)
        ],
        "current_only_ids": sorted(a_ids.keys() - b_ids.keys() - ambiguous),
        "frozen_only_ids": sorted(b_ids.keys() - a_ids.keys() - ambiguous),
        "ambiguous_ids": sorted(ambiguous),
        "unresolved_ids": {"current": a_unknown, "doi_frozen": b_unknown},
    }


def _chronology_entries(
    entries: list[dict[str, Any]], *, allow_null_wrapper: bool = False
) -> dict[int, dict[str, Any]]:
    """Index only valid native identities, after the shared roster validation."""
    _chronology_ids(entries, allow_null_wrapper=allow_null_wrapper)
    return {
        entry["chronology"]["chronologyid"]: entry["chronology"]
        for entry in entries
        if isinstance(entry["chronology"], dict)
        and entry["chronology"].get("chronologyid") is not None
    }


def _overlapping_chronologies(
    first: list[dict[str, Any]], second: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    left = _chronology_entries(first)
    right = _chronology_entries(second, allow_null_wrapper=True)
    return [
        {
            "reported_id": identity,
            "changed_fields": _changed_fields(
                left[identity],
                right[identity],
                ignore={"chronologyid", "chroncontrols"},
            ),
            "control_ids": _controls_delta(left[identity], right[identity]),
        }
        for identity in sorted(left.keys() & right.keys())
    ]


def _observations(samples: object) -> dict[str, Any]:
    if not isinstance(samples, list):
        raise ValueError("Native sample roster must be a list")
    units: Counter[str] = Counter()
    count = 0
    taxon_ids: Counter[str] = Counter()
    datum_rosters: Counter[str] = Counter()
    for sample in samples:
        if not isinstance(sample, dict):
            raise ValueError("Native sample must be an object")
        if "datum" not in sample:
            datum_rosters["missing"] += 1
            continue
        if sample["datum"] is None:
            datum_rosters["null"] += 1
            continue
        if not isinstance(sample["datum"], list):
            raise ValueError(
                "Native sample datum roster must be a list, null or missing"
            )
        datum_rosters["reported"] += 1
        for datum in sample["datum"]:
            if not isinstance(datum, dict):
                raise ValueError("Native datum must be an object")
            count += 1
            if "taxonid" not in datum:
                taxon_ids["missing"] += 1
            elif datum["taxonid"] is None:
                taxon_ids["null"] += 1
            elif type(datum["taxonid"]) is int and datum["taxonid"] > 0:
                taxon_ids["reported"] += 1
            else:
                raise ValueError("Native taxon ID is invalid")
            if "units" not in datum:
                units["missing"] += 1
            elif datum["units"] is None:
                units["null"] += 1
            elif isinstance(datum["units"], str):
                units["literal:" + datum["units"]] += 1
            else:
                raise ValueError("Native datum units must be text, null or missing")
    return {
        "datum_rows_in_reported_rosters": count,
        "datum_roster_counts": {
            key: datum_rosters[key] for key in ("reported", "missing", "null")
        },
        "taxon_id_counts": {
            key: taxon_ids[key] for key in ("reported", "missing", "null")
        },
        "unit_counts": dict(sorted(units.items())),
    }


def _unordered_field(obj: dict[str, Any], name: str) -> dict[str, Any]:
    field = _field(obj, name)
    if not field["present"] or field["value"] is None:
        return field
    values = field["value"]
    if not isinstance(values, list) or not all(
        isinstance(item, dict) for item in values
    ):
        raise ValueError("Native age roster must be a list of objects, null or missing")
    return {
        "present": True,
        "value": sorted(
            values, key=lambda item: json.dumps(item, sort_keys=True, allow_nan=False)
        ),
    }


def _datum_count(sample: dict[str, Any]) -> dict[str, Any]:
    if "datum" not in sample:
        return {"present": False}
    value = sample["datum"]
    if value is None:
        return {"present": True, "value": None}
    if not isinstance(value, list):
        raise ValueError("Native sample datum roster must be a list, null or missing")
    return {"present": True, "value": len(value)}


def _datum_index(
    sample: dict[str, Any],
) -> tuple[dict[str, list[dict[str, Any]]], dict[str, int]] | None:
    rows = sample.get("datum")
    if rows is None:
        return None
    if not isinstance(rows, list):
        raise ValueError("Native sample datum roster must be a list, null or missing")
    indexed: dict[str, list[dict[str, Any]]] = {}
    unresolved = {"missing_taxon_id": 0, "null_taxon_id": 0}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Native datum must be an object")
        if "taxonid" not in row:
            unresolved["missing_taxon_id"] += 1
            continue
        if row["taxonid"] is None:
            unresolved["null_taxon_id"] += 1
            continue
        if type(row["taxonid"]) is not int or row["taxonid"] <= 0:
            raise ValueError("Native taxon ID is invalid")
        identity = {
            "taxonid": row["taxonid"],
            **{
                name: _field(row, name)
                for name in ("element", "elementtype", "context")
            },
        }
        key = json.dumps(
            identity, sort_keys=True, separators=(",", ":"), allow_nan=False
        )
        indexed.setdefault(key, []).append(row)
    return indexed, unresolved


def _overlapping_sample_datums(
    left: dict[str, Any], right: dict[str, Any]
) -> dict[str, Any]:
    first, second = _datum_index(left), _datum_index(right)
    if first is None or second is None:
        return {
            "status": "roster_unavailable",
            "current": _datum_count(left),
            "doi_frozen": _datum_count(right),
        }
    a, a_unknown = first
    b, b_unknown = second
    keys = set(a) | set(b)
    ambiguous = {
        key for key in keys if len(a.get(key, ())) > 1 or len(b.get(key, ())) > 1
    }
    common = (set(a) & set(b)) - ambiguous
    comparisons = []
    for key in sorted(common):
        changes = {}
        for name in ("value", "units"):
            one, two = _field(a[key][0], name), _field(b[key][0], name)
            if json.dumps(one, sort_keys=True, allow_nan=False) != json.dumps(
                two, sort_keys=True, allow_nan=False
            ):
                changes[name] = {"current": one, "doi_frozen": two}
        comparisons.append(
            {"reported_identity": json.loads(key), "changed_fields": changes}
        )

    def occurrences(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        values = [
            {name: _field(row, name) for name in ("value", "units")} for row in rows
        ]
        return sorted(
            values, key=lambda value: json.dumps(value, sort_keys=True, allow_nan=False)
        )

    return {
        "status": "compared_reported_ids",
        "overlapping_ids": comparisons,
        "current_only_ids": [
            json.loads(key) for key in sorted(set(a) - set(b) - ambiguous)
        ],
        "frozen_only_ids": [
            json.loads(key) for key in sorted(set(b) - set(a) - ambiguous)
        ],
        "ambiguous_ids": [json.loads(key) for key in sorted(ambiguous)],
        "ambiguous_occurrences": [
            {
                "reported_identity": json.loads(key),
                "current_count": len(a.get(key, ())),
                "doi_frozen_count": len(b.get(key, ())),
                "current_occurrences": occurrences(a.get(key, [])),
                "doi_frozen_occurrences": occurrences(b.get(key, [])),
            }
            for key in sorted(ambiguous)
        ],
        "unresolved_taxon_ids": {"current": a_unknown, "doi_frozen": b_unknown},
    }


def _sample_fields(
    left: dict[int, dict[str, Any]], right: dict[int, dict[str, Any]]
) -> list[dict[str, Any]]:
    results = []
    for sample_id in sorted(set(left) & set(right)):
        changes = {}
        for name in ("depth", "thickness", "samplename", "analysisdate"):
            a, b = _field(left[sample_id], name), _field(right[sample_id], name)
            if json.dumps(a, sort_keys=True, allow_nan=False) != json.dumps(
                b, sort_keys=True, allow_nan=False
            ):
                changes[name] = {"current": a, "doi_frozen": b}

        a, b = (
            _unordered_field(left[sample_id], "ages"),
            _unordered_field(right[sample_id], "ages"),
        )
        if json.dumps(a, sort_keys=True, allow_nan=False) != json.dumps(
            b, sort_keys=True, allow_nan=False
        ):
            changes["ages"] = {"current": a, "doi_frozen": b}

        a, b = _datum_count(left[sample_id]), _datum_count(right[sample_id])
        if a != b:
            changes["datum_count"] = {"current": a, "doi_frozen": b}
        results.append(
            {
                "reported_id": sample_id,
                "changed_fields": changes,
                "datum_ids": _overlapping_sample_datums(
                    left[sample_id], right[sample_id]
                ),
            }
        )
    return results


def _partition(left: set[int], right: set[int]) -> dict[str, list[int]]:
    return {
        "both_reported_ids": sorted(left & right),
        "current_only_ids": sorted(left - right),
        "frozen_only_ids": sorted(right - left),
    }


def compare_payloads(current: dict[str, Any], frozen: dict[str, Any]) -> dict[str, Any]:
    """Compare explicit native IDs and field presence, keeping epochs distinct.

    A repeated ID is an ID overlap, not proof of physical correspondence.
    Datum rows remain unpaired when a version does not supply a native taxon ID;
    equal counts and depth are never used as record identities.
    """
    current_rows, frozen_rows = current.get("data"), frozen.get("data")
    if (
        not isinstance(current_rows, list)
        or len(current_rows) != 1
        or not isinstance(frozen_rows, list)
        or len(frozen_rows) != 1
    ):
        raise ValueError("Each source must contain exactly one native dataset")
    try:
        live_site = current["data"][0]["site"]
        live_cu = live_site["collectionunit"]
        live_samples = live_cu["dataset"]["samples"]
        frozen_download = frozen["data"][0]["download"]
        frozen_site = frozen_download["data"]["dataset"]["site"]
        frozen_samples = frozen_download["data"]["samples"]
        live_chronologies = live_cu["chronologies"]
        frozen_chronologies = frozen_download["chronologies"]["chronologies"]
    except (IndexError, KeyError, TypeError) as error:
        raise ValueError("Unsupported native resource shape") from error
    live_by_id, live_unresolved = _sample_roster(live_samples)
    frozen_by_id, frozen_unresolved = _sample_roster(frozen_samples)
    live_chron, live_chron_unresolved = _chronology_ids(live_chronologies)
    frozen_chron, frozen_chron_unresolved = _chronology_ids(
        frozen_chronologies, allow_null_wrapper=True
    )
    return {
        "sample_ids": _partition(set(live_by_id), set(frozen_by_id)),
        "overlapping_id_fields": _sample_fields(live_by_id, frozen_by_id),
        "sample_count": {
            "current": len(live_samples),
            "doi_frozen": len(frozen_samples),
        },
        "sample_identity_unresolved": {
            "current": live_unresolved,
            "doi_frozen": frozen_unresolved,
        },
        "chronology_ids": _partition(set(live_chron), set(frozen_chron)),
        "overlapping_chronology_fields": _overlapping_chronologies(
            live_chronologies, frozen_chronologies
        ),
        "chronology_identity_unresolved": {
            "current": live_chron_unresolved,
            "doi_frozen": frozen_chron_unresolved,
        },
        "observations": {
            "current": _observations(live_samples),
            "doi_frozen": _observations(frozen_samples),
            "cross_epoch_datum_correspondence": "reported_id_comparisons_only; physical correspondence unresolved",
        },
        "geography": {
            "current": _field(live_site, "geography"),
            "doi_frozen": _field(frozen_site, "geography"),
        },
        "limitations": "Native IDs and literal fields are epoch-qualified. ID overlap, equal counts, row order and depth do not establish physical correspondence; no source is preferred and no scientific admission is asserted.",
    }


def _check_reported_rosters(
    current: dict[str, Any],
    frozen: dict[str, Any],
    result: dict[str, Any],
    checker: Path,
) -> None:
    live_site = current["data"][0]["site"]
    frozen_download = frozen["data"][0]["download"]
    live_samples, _ = _sample_roster(live_site["collectionunit"]["dataset"]["samples"])
    frozen_samples, _ = _sample_roster(frozen_download["data"]["samples"])
    live_chronologies, _ = _chronology_ids(live_site["collectionunit"]["chronologies"])
    frozen_chronologies, _ = _chronology_ids(
        frozen_download["chronologies"]["chronologies"], allow_null_wrapper=True
    )
    rosters = []
    for name, first, second in (
        ("sample_ids", sorted(live_samples), sorted(frozen_samples)),
        ("chronology_ids", live_chronologies, frozen_chronologies),
    ):
        partition = result[name]
        rosters.append(
            {
                "current": first,
                "frozen": second,
                "both": partition["both_reported_ids"],
                "currentOnly": partition["current_only_ids"],
                "frozenOnly": partition["frozen_only_ids"],
            }
        )
    live_entries = _chronology_entries(live_site["collectionunit"]["chronologies"])
    frozen_entries = _chronology_entries(
        frozen_download["chronologies"]["chronologies"], allow_null_wrapper=True
    )
    rows = result["overlapping_chronology_fields"]
    if [row["reported_id"] for row in rows] != sorted(
        live_entries.keys() & frozen_entries.keys()
    ):
        raise ValueError("Overlapping chronology roster differs")
    for row in rows:
        identity = row["reported_id"]
        controls = row["control_ids"]
        left_controls = _index_controls(live_entries[identity])
        right_controls = _index_controls(frozen_entries[identity])
        if left_controls is None or right_controls is None:
            if controls["status"] != "roster_unavailable":
                raise ValueError("Chronology control availability differs")
            continue
        if controls["status"] != "compared_reported_ids":
            raise ValueError("Chronology control availability differs")
        ambiguous = {
            key
            for key in left_controls[0].keys() | right_controls[0].keys()
            if len(left_controls[0].get(key, [])) > 1
            or len(right_controls[0].get(key, [])) > 1
        }
        if controls["ambiguous_ids"] != sorted(ambiguous):
            raise ValueError("Ambiguous chronology control IDs differ")
        rosters.append(
            {
                "current": sorted(left_controls[0].keys() - ambiguous),
                "frozen": sorted(right_controls[0].keys() - ambiguous),
                "both": [item["reported_id"] for item in controls["overlapping_ids"]],
                "currentOnly": controls["current_only_ids"],
                "frozenOnly": controls["frozen_only_ids"],
            }
        )
    completed = subprocess.run(
        [str(checker)],
        input=json.dumps({"rosters": rosters}).encode(),
        capture_output=True,
        check=False,
        timeout=60,
    )
    if (completed.returncode, completed.stdout) != (
        0,
        b"native-roster-delta-accepted\n",
    ):
        raise ValueError("Formal native roster delta checker refused")


def compare_archive_versions(
    directory: Path,
    *,
    expected_manifest_sha256: str,
    dataset_id: int,
    checker: Path | None = None,
) -> dict[str, Any]:
    """Read one authenticated source pair and compare its represented native IDs."""
    sides = {
        version: read_neotoma_source_archive_resource(
            directory,
            expected_manifest_sha256=expected_manifest_sha256,
            dataset_id=dataset_id,
            version=version,
            include_native_body=True,
        )
        for version in ("current", "doi_frozen")
    }
    current, frozen = sides["current"], sides["doi_frozen"]
    if (current["dataset_id"], current["site_id"], current["collection_unit_id"]) != (
        frozen["dataset_id"],
        frozen["site_id"],
        frozen["collection_unit_id"],
    ):
        raise ValueError("Version-pair source owner differs")
    if (current["parser_profile"], frozen["parser_profile"]) != (
        "current_native_hierarchy.v1",
        "doi_frozen_dataset_wrapper.v1",
    ):
        raise ValueError("Version-pair native profiles are unsupported")
    result = compare_payloads(current["native_payload"], frozen["native_payload"])
    if checker is not None:
        _check_reported_rosters(
            current["native_payload"], frozen["native_payload"], result, checker
        )
    return {
        "formal_roster_partition_checked": checker is not None,
        "archive_manifest_sha256": expected_manifest_sha256,
        "dataset_id": dataset_id,
        "site_id": current["site_id"],
        "collection_unit_id": current["collection_unit_id"],
        "sources": {
            version: {
                "epoch_kind": side["epoch_kind"],
                "body_sha256": sha256(side["native_body"]).hexdigest(),
                "scientific_admission": side["scientific_admission"],
                "source": side["source"],
            }
            for version, side in sides.items()
        },
        **result,
    }
