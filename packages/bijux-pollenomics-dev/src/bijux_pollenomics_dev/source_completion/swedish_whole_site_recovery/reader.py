"""Read and reconcile a private whole-site recovery publication."""

from __future__ import annotations

import csv
from hashlib import sha256
from io import StringIO
import os
from pathlib import Path, PurePosixPath
import stat
from typing import Any, cast
import xml.etree.ElementTree as ET

from bijux_pollenomics.core.filesystem import read_regular_file

from ..swedish_source_use.neotoma_json import decode_neotoma_source
from .periods import period_design_digest


def _private_file(path: Path, *, maximum: int = 128 * 1024 * 1024) -> bytes:
    info = path.lstat()
    if not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
        raise ValueError("Private recovery peer is not a private regular file")
    return read_regular_file(path, max_bytes=maximum)


def _rows(raw: bytes) -> list[dict[str, str]]:
    stream = StringIO(raw.decode("utf-8"), newline="")
    reader = csv.DictReader(stream)
    if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames):
        raise ValueError("Recovery CSV has invalid columns")
    rows = list(reader)
    if any(None in row or any(value is None for value in row.values()) for row in rows):
        raise ValueError("Recovery CSV row has an invalid shape")
    return rows


def read_review(root: Path) -> dict[str, Any]:
    """Reopen peer hashes and source-owned populations without selecting ages."""
    info = root.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_mode & 0o077:
        raise ValueError("Recovery root is not a private directory")
    manifest = decode_neotoma_source(_private_file(root / "manifest.json"))
    if manifest.get("schema_version") != "swedish-whole-site-recovery.v1":
        raise ValueError("Recovery manifest schema is unavailable")
    if manifest.get("period_design_sha256") != period_design_digest():
        raise ValueError("Recovery period design differs from its maintained source")
    expected = manifest.get("product_sha256")
    if not isinstance(expected, dict):
        raise ValueError("Recovery manifest peer inventory is unavailable")
    peers: dict[str, bytes] = {}
    for name, digest in expected.items():
        if not isinstance(name, str) or not isinstance(digest, str):
            raise ValueError("Recovery manifest peer identity is invalid")
        relative = PurePosixPath(name)
        if (
            relative.is_absolute()
            or not relative.parts
            or relative.as_posix() != name
            or any(part in {"", ".", ".."} for part in relative.parts)
            or "\\" in name
        ):
            raise ValueError("Recovery manifest peer path is invalid")
        raw = _private_file(root.joinpath(*relative.parts))
        if sha256(raw).hexdigest() != digest:
            raise ValueError("Recovery peer differs from its manifest")
        peers[name] = raw
    actual: set[str] = set()
    for directory, dirs, files in os.walk(root, followlinks=False):
        for name in dirs:
            node = (Path(directory) / name).lstat()
            if not stat.S_ISDIR(node.st_mode) or node.st_mode & 0o077:
                raise ValueError("Recovery child directory is not private")
        for name in files:
            actual.add((Path(directory) / name).relative_to(root).as_posix())
    if actual != set(expected) | {"manifest.json"}:
        raise ValueError("Recovery directory differs from its peer inventory")
    fixed = {
        "whole-site-recovery.csv",
        "period-gains.csv",
        "sample-evidence.csv",
        "source-label-observations.csv",
        "screen-partition.json",
        "review.json",
        "scenario-controls.json",
        "index.html",
    }
    if not fixed.issubset(peers):
        raise ValueError("Recovery publication lacks required peers")
    review = decode_neotoma_source(peers["review.json"])
    partition = decode_neotoma_source(peers["screen-partition.json"])
    if partition != review.get("screen_partition"):
        raise ValueError("Recovery screen partition differs from its review")
    sites, samples, summary = (
        review.get("sites"),
        review.get("samples"),
        review.get("screen_summary"),
    )
    if (
        not isinstance(sites, list)
        or not isinstance(samples, list)
        or not isinstance(summary, dict)
    ):
        raise ValueError("Recovery review populations are unavailable")
    if summary != manifest.get("screen_summary"):
        raise ValueError("Recovery screen summary differs from its manifest")
    sample_ids = [row.get("sample_id") for row in samples if isinstance(row, dict)]
    site_ids = [row.get("site_id") for row in sites if isinstance(row, dict)]
    if (
        any(not isinstance(value, str) for value in sample_ids + site_ids)
        or len(sample_ids) != len(samples)
        or len(set(sample_ids)) != len(samples)
        or len(site_ids) != len(sites)
        or len(set(site_ids)) != len(sites)
    ):
        raise ValueError("Recovery site or sample identities are invalid")
    if sorted(cast(list[str], sample_ids)) != partition.get("whole_site_exclusions"):
        raise ValueError("Recovery samples differ from whole-site exclusions")
    groups = [
        partition.get(name)
        for name in ("candidates", "whole_site_exclusions", "partial_site_exclusions")
    ]
    if any(not isinstance(group, list) for group in groups):
        raise ValueError("Recovery screen groups are unavailable")
    flat = [value for group in cast(list[list[Any]], groups) for value in group]
    if (
        any(not isinstance(value, str) for value in flat)
        or len(flat) != len(set(flat))
        or len(flat) != summary.get("samples_before")
    ):
        raise ValueError("Recovery screen groups do not partition sample identities")
    count_fields = (
        "sites_before",
        "samples_before",
        "candidate_sites",
        "candidate_samples",
        "whole_loss_sites",
        "whole_loss_samples",
        "partial_loss_sites",
        "partial_loss_samples",
        "new_scientific_decisions",
        "newly_dated",
        "ambiguous_admissible_calendar_assignments",
        "unresolved_calendar_support",
    )
    if any(
        type(summary.get(field)) is not int or summary[field] < 0
        for field in count_fields
    ):
        raise ValueError("Recovery screen counts must be nonnegative integers")
    if (
        summary.get("whole_loss_sites") != len(sites)
        or summary.get("whole_loss_samples") != len(samples)
        or summary.get("candidate_samples") != len(partition["candidates"])
        or summary.get("partial_loss_samples")
        != len(partition["partial_site_exclusions"])
        or summary.get("new_scientific_decisions") != 0
        or summary.get("newly_dated") != 0
        or summary.get("ambiguous_admissible_calendar_assignments") != 0
        or summary.get("unresolved_calendar_support") != len(samples)
    ):
        raise ValueError("Recovery screen counts differ from source populations")
    by_site = {site["site_id"]: site for site in sites}
    by_sample = {sample["sample_id"]: sample for sample in samples}
    observed_use = manifest.get("observed_source_use")
    chronology_use = manifest.get("chronology_source_use")
    if (
        not isinstance(observed_use, dict)
        or observed_use.get("purpose") != "swedish-observed-site-profiles"
        or not isinstance(observed_use.get("permitted"), dict)
        or not isinstance(observed_use.get("metadata_authorities"), dict)
        or not isinstance(chronology_use, dict)
    ):
        raise ValueError("Recovery source-use records are unavailable")
    for sample in samples:
        site = by_site.get(sample.get("site_id"))
        if (
            site is None
            or sample.get("dataset_id") not in site.get("datasets", [])
            or sample.get("collection_unit_id") not in site.get("units", [])
            or sample.get("scientific_chronology_selection") != "not_supplied"
            or sample.get("recovery_disposition") != "unresolved_calendar_support"
            or sample.get("reporting_completeness") != "not_established"
        ):
            raise ValueError("Recovery sample owner or scientific status differs")
        if sample.get("reviewed_depth_scope") not in {
            "not_applicable",
            "source_note_unavailable_or_changed",
            "authorized_cm_depth_unavailable",
            "inside_reviewed_source_range",
            "outside_reviewed_source_range",
        }:
            raise ValueError("Recovery sample reviewed depth status is unknown")
        if (
            sample.get("count_use_status") not in {"permitted", "blocked"}
            or sample.get("metadata_use_status") not in {"permitted", "unavailable"}
            or sample.get("chronology_use_status") not in {"permitted", "refused"}
        ):
            raise ValueError("Recovery sample source-use status is unknown")
        dataset = sample["dataset_id"]
        count_permitted = dataset in observed_use.get("permitted", {})
        metadata_permitted = dataset in observed_use.get("metadata_authorities", {})
        chronology = chronology_use.get(dataset)
        if (
            (sample.get("count_use_status") == "permitted") != count_permitted
            or (sample.get("metadata_use_status") == "permitted") != metadata_permitted
            or not isinstance(chronology, dict)
            or sample.get("chronology_use_status") != chronology.get("status")
        ):
            raise ValueError(
                "Recovery sample disposition differs from source authority"
            )
        if chronology.get("status") == "permitted":
            authority = chronology.get("authority")
            if (
                not isinstance(authority, dict)
                or authority.get("purpose") != "swedish-chronology-review"
            ):
                raise ValueError("Recovery chronology authority purpose differs")
            records = authority.get("records")
            if not isinstance(records, list):
                raise ValueError(
                    "Recovery chronology authority records are unavailable"
                )
            requests = [
                item.get("request") for item in records if isinstance(item, dict)
            ]
            if any(not isinstance(item, dict) for item in requests):
                raise ValueError(
                    "Recovery chronology authority requests are unavailable"
                )
            checked_requests = cast(list[dict[str, Any]], requests)
            required = {
                (kind, use)
                for kind in ("chronology", "metadata")
                for use in ("analysis", "internal", "derivative")
            } | {("exports", "internal")}
            if (
                len(requests) != len(records)
                or any(not isinstance(item, dict) for item in requests)
                or {
                    (item.get("data_class"), item.get("use"))
                    for item in checked_requests
                }
                != required
                or any(
                    item.get("purpose") != "swedish-chronology-review"
                    or not isinstance(item.get("source"), dict)
                    or item["source"].get("native_key") != dataset
                    for item in checked_requests
                )
            ):
                raise ValueError("Recovery chronology authority scopes differ")
            if not isinstance(sample.get("source_age_claims"), list):
                raise ValueError("Permitted chronology lacks its source claims")
        matches = sample.get("source_label_matches")
        if sample.get("count_use_status") == "blocked":
            if (
                matches is not None
                or sample.get("source_label_match_count") is not None
            ):
                raise ValueError("Refused counts expose source labels")
        elif (
            not isinstance(matches, list)
            or type(sample.get("source_label_match_count")) is not int
            or sample.get("source_label_match_count") != len(matches)
        ):
            raise ValueError("Recovery source-label count differs")
        if sample.get("chronology_use_status") == "refused" and (
            sample.get("source_age_claims") is not None
            or sample.get("chronology_source_support") is not None
        ):
            raise ValueError("Refused chronology exposes source fields")
    for site in sites:
        rows = [row for row in samples if row["site_id"] == site["site_id"]]
        if (
            type(site.get("sample_count")) is not int
            or site.get("sample_count") != len(rows)
            or site.get("scientific_chronology_selection") != "not_supplied"
        ):
            raise ValueError("Recovery source site count or selection differs")
        count_refusals = sum(row.get("count_use_status") == "blocked" for row in rows)
        chronology_refusals = sum(
            row.get("chronology_use_status") == "refused" for row in rows
        )
        permitted_matches = sum(
            len(row.get("source_label_matches") or []) for row in rows
        )
        expected_total = None if count_refusals else permitted_matches
        for field, value in (
            ("count_refused_samples", count_refusals),
            ("chronology_refused_samples", chronology_refusals),
            ("permitted_source_label_match_count", permitted_matches),
        ):
            if type(site.get(field)) is not int or site[field] != value:
                raise ValueError("Recovery source site totals differ from samples")
        actual_total = site.get("source_label_match_count")
        if actual_total != expected_total or (
            actual_total is not None and type(actual_total) is not int
        ):
            raise ValueError("Recovery source site totals differ from samples")
        dispositions = site.get("recovery_dispositions")
        if not isinstance(dispositions, dict) or any(
            type(value) is not int or value < 0 for value in dispositions.values()
        ):
            raise ValueError("Recovery decisions must be nonnegative integer counts")
        if site.get("recovery_dispositions") != {
            "newly_dated": 0,
            "ambiguous_admissible_calendar_assignments": 0,
            "unresolved_calendar_support": len(rows),
        }:
            raise ValueError(
                "Recovery decisions differ from the source site population"
            )
        counts = site.get("reviewed_depth_scope_counts")
        if (
            not isinstance(counts, dict)
            or any(type(value) is not int or value < 0 for value in counts.values())
            or sum(counts.values()) != len(rows)
        ):
            raise ValueError("Recovery source depth-scope counts differ")
        if counts != {
            key: sum(row.get("reviewed_depth_scope") == key for row in rows)
            for key in counts
        }:
            raise ValueError("Recovery source depth-scope partition differs")
    expected_peers = {
        "whole-site-recovery.csv",
        "period-gains.csv",
        "sample-evidence.csv",
        "source-label-observations.csv",
        "screen-partition.json",
        "review.json",
        "scenario-controls.json",
        "index.html",
    }
    for site in sites:
        site_id = site["site_id"]
        if not isinstance(site_id, str) or not site_id.startswith("neotoma:site:"):
            raise ValueError("Recovery site identity is invalid")
        suffix = site_id.removeprefix("neotoma:site:")
        if not suffix.isascii() or not suffix.isdecimal() or suffix.startswith("0"):
            raise ValueError("Recovery site identity is not canonical")
        name = f"sites/{suffix}/age-depth.svg"
        expected_peers.add(name)
        if ET.fromstring(peers[name]).tag != "{http://www.w3.org/2000/svg}svg":
            raise ValueError("Recovery age-depth panel is invalid")
    if set(peers) != expected_peers:
        raise ValueError("Recovery peer roster differs from source sites")
    site_rows = _rows(peers["whole-site-recovery.csv"])
    sample_rows = _rows(peers["sample-evidence.csv"])
    labels = _rows(peers["source-label-observations.csv"])
    if len(site_rows) != len(sites) or len(sample_rows) != len(samples):
        raise ValueError("Recovery CSV populations differ")
    if {row["site_id"] for row in site_rows} != set(site_ids) or {
        row["sample_id"] for row in sample_rows
    } != set(sample_ids):
        raise ValueError("Recovery CSV identities differ")
    label_count = 0
    for sample in samples:
        label_count += len(sample.get("source_label_matches") or [])
    if len(labels) != label_count or any(
        row["sample_id"] not in by_sample for row in labels
    ):
        raise ValueError("Recovery literal source-label population differs")
    expected_labels = {
        item["observation_id"]: (sample, item)
        for sample in samples
        for item in sample.get("source_label_matches") or []
    }
    if len(expected_labels) != label_count or len(
        {row["observation_id"] for row in labels}
    ) != len(labels):
        raise ValueError("Recovery literal source-label identities are duplicated")
    for row in labels:
        expected_item = expected_labels.get(row["observation_id"])
        if expected_item is None:
            raise ValueError("Recovery literal source-label identity differs")
        sample, item = expected_item
        if any(
            row[field] != str(sample[field])
            for field in ("site_id", "collection_unit_id", "dataset_id", "sample_id")
        ) or any(
            row[field] != ("" if item.get(field) is None else str(item[field]))
            for field in (
                "source_label",
                "source_element",
                "source_element_type",
                "source_unit",
                "source_value",
                "native_pollen_status",
                "source_locator",
                "source_payload_sha256",
                "source_variable_id",
                "numeric_status",
            )
        ):
            raise ValueError("Recovery literal source-label values differ")
    from .publication import build_products

    if build_products(review) != peers:
        raise ValueError("Recovery peers differ from their retained review records")
    return {
        "site_count": len(sites),
        "sample_count": len(samples),
        "source_label_match_count": len(labels),
        "screen_summary": summary,
    }
