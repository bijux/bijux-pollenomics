"""Account for possible SEAD chronology matches without asserting common assays."""

from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
from typing import Any

_TABLES = {
    "dendrochronology": "tbl_dendro_dates",
    "dating_range": "tbl_analysis_dating_ranges",
}
_CAPTURE = "data/sead/raw/acquisitions/sead-full-evidence-39bfff6a-ce80714e/payloads/"
_CLAIMS = "data/sead/normalized/chronology_claims.json"
_REVIEW = "docs/report/source-relations/sead/chronology-claim-review/claims.csv"
_SOURCES = {
    _CLAIMS: "8699d529912a90affd546b6a357fca1015fe2dda81621667286e6e95c537a470",
    _REVIEW: "e3ec1cc2c01cb9addea5247a1d116b4009b436fdab9f062efcb4ffde0a9c6546",
    _CAPTURE
    + "tbl_geochronology.json": "2d702ed777d0a5586e0d8d0c3e5a481516c844029023170797fad0a93920659f",
    _CAPTURE
    + "tbl_analysis_entities.json": "511208fed7e47db0eb166f56857092ab3a47390a03c743f32bce4ec6101705a5",
    _CAPTURE
    + "tbl_analysis_values.json": "4cc48ca1836cd128e303b56920ee826bfb362771d578f8a019e7c8f0a3de4bbf",
    _CAPTURE
    + "tbl_dendro_dates.json": "3ef1c9fd7ce62c7ff6f15524b5d8de70106c71ece825bc0db16061d5fd332ee2",
    _CAPTURE
    + "tbl_analysis_dating_ranges.json": "94d23e550507a99f56dc80c0cefa697c0a8c299537ef55779b1e73756f85d829",
    _CAPTURE
    + "tbl_physical_samples.json": "591d9daa71af52f5772d50d888601ccef95db1a1e4ad87a82d922c85c15fe818",
    _CAPTURE
    + "tbl_sample_groups.json": "aa7e68c8aaafb2b7499f6b163a4abeba4e5dffccd411a8158fad283b4fb15065",
    _CAPTURE
    + "tbl_sites.json": "b5cb28e935fdd2293999ffce7fe72c064571d4f7fc9e98b5e8bc4681a2b93479",
}


def claim_overlap(
    reviews: list[dict[str, str]], claims: list[dict[str, Any]]
) -> dict[str, Any]:
    """Join owned claims to reviewed BP endpoints and preserve every source row.

    A site/endpoints key expresses compatibility only. Neither an edge nor a
    maximum matching identifies the biological sample or proves independence.
    """
    by_id = {claim["chronology_claim_id"]: claim for claim in claims}
    review_ids = [row["chronology_claim_id"] for row in reviews]
    if (
        len(by_id) != len(claims)
        or len(set(review_ids)) != len(reviews)
        or set(by_id) != set(review_ids)
    ):
        raise ValueError("Claim and review identities must be unique and complete")
    grouped: dict[tuple[str, int, int], dict[str, list[dict[str, Any]]]] = defaultdict(
        lambda: {kind: [] for kind in _TABLES}
    )
    missing: Counter[str] = Counter()
    excluded: list[dict[str, Any]] = []
    for row in reviews:
        kind = row["claim_type"]
        if kind not in _TABLES:
            continue
        claim = by_id[row["chronology_claim_id"]]
        if (
            claim["claim_type"] != kind
            or claim["source_table"] != _TABLES[kind]
            or row["source_table"] != _TABLES[kind]
            or str(claim["source_record_id"]) != row["source_record_id"]
            or claim["chronology_eligibility"] != row["chronology_eligibility"]
            or claim["propagation_eligibility"] != "refused"
            or row["propagation_eligibility"] != "refused"
        ):
            raise ValueError("Claim source identity or admission changed")
        if row["chronology_eligibility"] != "eligible":
            continue
        value = claim["source_age_value"]
        site = claim["site_uuid"]
        if not site or row["chronology_claim_id"].split(":")[1] != site:
            raise ValueError("Claim site identity differs")
        member = {
            "claim_id": row["chronology_claim_id"],
            "source_record_id": row["source_record_id"],
            "analysis_entity_id": claim.get("analysis_entity_id"),
            "physical_sample_id": claim.get("physical_sample_id"),
            "source_age_value": value,
        }
        start, end = value.get("time_start_bp"), value.get("time_end_bp")
        if start is None or end is None:
            if row["captured_bp_endpoints"]:
                raise ValueError("Review claims endpoints absent from source")
            missing[kind] += 1
            excluded.append(
                {
                    "site_uuid": site,
                    "claim_type": kind,
                    "reason": "missing_endpoint",
                    **member,
                }
            )
            continue
        if type(start) is not int or type(end) is not int or start > end:
            raise ValueError("Invalid source-owned endpoints")
        if row["captured_bp_endpoints"] != f"{start};{end}":
            raise ValueError("Reviewed and source-owned endpoints differ")
        grouped[(site, start, end)][kind].append(member)
    result: list[dict[str, Any]] = []
    for (site, start, end), sides in sorted(grouped.items()):
        dendro, dating = sides["dendrochronology"], sides["dating_range"]
        result.append(
            {
                "site_uuid": site,
                "start_bp": start,
                "end_bp": end,
                "dendrochronology": sorted(dendro, key=lambda item: item["claim_id"]),
                "dating_range": sorted(dating, key=lambda item: item["claim_id"]),
                "maximum_possible_pairings": min(len(dendro), len(dating)),
            }
        )
    return {
        "groups": result,
        "excluded_missing_endpoints": sorted(
            excluded, key=lambda item: item["claim_id"]
        ),
        "missing_endpoints": dict(sorted(missing.items())),
        "dendro_rows": sum(len(x["dendrochronology"]) for x in result),
        "dating_range_rows": sum(len(x["dating_range"]) for x in result),
        "dendro_with_candidate": sum(
            len(x["dendrochronology"]) for x in result if x["dating_range"]
        ),
        "dendro_with_multiple_candidates": sum(
            len(x["dendrochronology"]) for x in result if len(x["dating_range"]) > 1
        ),
        "maximum_possible_pairings": sum(
            x["maximum_possible_pairings"] for x in result
        ),
        "scope": "Matching endpoints do not establish common measurement or independence; propagation remains refused.",
    }


def withdrawal_overlap(
    account: dict[str, Any],
    *,
    source_table: str | None = None,
    claim_id: str | None = None,
) -> dict[str, int]:
    """Count remaining possible pairings after one table or one row withdrawal."""
    if (source_table is None) == (claim_id is None):
        raise ValueError("Select exactly one table or one claim")
    if source_table is not None and source_table not in _TABLES.values():
        raise ValueError("Unknown source table")
    removed = 0
    matchable = 0
    remaining: Counter[str] = Counter()
    for group in account["groups"]:
        counts = {}
        for kind, table in _TABLES.items():
            kept = []
            for row in group[kind]:
                if source_table == table or claim_id == row["claim_id"]:
                    removed += 1
                else:
                    kept.append(row)
            counts[kind] = len(kept)
            remaining[kind] += len(kept)
        matchable += min(counts.values())
    for row in account["excluded_missing_endpoints"]:
        kind = row["claim_type"]
        if source_table == _TABLES[kind] or claim_id == row["claim_id"]:
            removed += 1
        else:
            remaining[kind] += 1
    if not removed or (claim_id is not None and removed != 1):
        raise ValueError("Withdrawal must identify an existing source owner")
    return {
        "removed_claims": removed,
        "dendrochronology": remaining["dendrochronology"],
        "dating_range": remaining["dating_range"],
        "maximum_possible_pairings": matchable,
    }


def laboratory_groups(
    rows: list[dict[str, Any]],
    entities: list[dict[str, Any]],
    physical_samples: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Retain each geochronology row and its recorded physical-sample owner."""
    by_entity = {row["analysis_entity_id"]: row for row in entities}
    if len(by_entity) != len(entities) or len(
        {row["geochron_id"] for row in rows}
    ) != len(rows):
        raise ValueError("Duplicate native row identity")
    sample_ids = {row["physical_sample_id"] for row in physical_samples}
    if len(sample_ids) != len(physical_samples):
        raise ValueError("Duplicate native physical sample identity")
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        lab = row.get("lab_number")
        lab = lab.strip() if isinstance(lab, str) else ""
        entity = by_entity.get(row.get("analysis_entity_id"))
        if entity is None or entity.get("physical_sample_id") not in sample_ids:
            raise ValueError("Geochronology physical sample owner is absent")
        groups[lab].append(
            {
                "geochron_id": row["geochron_id"],
                "analysis_entity_id": row.get("analysis_entity_id"),
                "physical_sample_id": entity.get("physical_sample_id")
                if entity
                else None,
                "dating_lab_id": row.get("dating_lab_id"),
                "age": row.get("age"),
                "error_older": row.get("error_older"),
                "error_younger": row.get("error_younger"),
            }
        )
    return [
        {
            "lab_number": lab or None,
            "rows": sorted(items, key=lambda item: item["geochron_id"]),
        }
        for lab, items in sorted(groups.items())
    ]


def validate_native_owners(
    account: dict[str, Any],
    entities: list[dict[str, Any]],
    tables: dict[str, list[dict[str, Any]]],
) -> None:
    """Bind represented claims to native rows and recorded physical samples."""

    def index(rows: list[dict[str, Any]], key: str) -> dict[Any, dict[str, Any]]:
        result = {row[key]: row for row in rows}
        if len(result) != len(rows):
            raise ValueError(f"Duplicate native {key}")
        return result

    entity = index(entities, "analysis_entity_id")
    values = index(tables["tbl_analysis_values"], "analysis_value_id")
    dendro = index(tables["tbl_dendro_dates"], "dendro_date_id")
    dating = index(tables["tbl_analysis_dating_ranges"], "analysis_dating_range_id")
    samples = index(tables["tbl_physical_samples"], "physical_sample_id")
    sample_groups = index(tables["tbl_sample_groups"], "sample_group_id")
    sites = index(tables["tbl_sites"], "site_id")
    excluded_groups = [
        {
            "site_uuid": row["site_uuid"],
            **{kind: [row] if row["claim_type"] == kind else [] for kind in _TABLES},
        }
        for row in account["excluded_missing_endpoints"]
    ]
    for group in [*account["groups"], *excluded_groups]:
        for kind in _TABLES:
            for claim in group[kind]:
                native_id = int(claim["source_record_id"])
                native = (dendro if kind == "dendrochronology" else dating).get(
                    native_id
                )
                if native is None:
                    raise ValueError("Claim native row is absent")
                if kind == "dendrochronology":
                    owner = native["analysis_entity_id"]
                    fields = ("age_type_id", "age_older", "age_younger", "age_range")
                else:
                    value = values.get(native["analysis_value_id"])
                    if value is None:
                        raise ValueError("Claim analysis value is absent")
                    owner = value["analysis_entity_id"]
                    fields = (
                        "age_type_id",
                        "low_value",
                        "high_value",
                        "analysis_value_id",
                    )
                if (
                    owner != claim["analysis_entity_id"]
                    or owner not in entity
                    or entity[owner].get("physical_sample_id")
                    != claim["physical_sample_id"]
                    or any(
                        native.get(field) != claim["source_age_value"].get(field)
                        for field in fields
                    )
                ):
                    raise ValueError("Claim native owner or age values differ")
                sample = samples.get(claim["physical_sample_id"])
                sample_group = (
                    sample_groups.get(sample.get("sample_group_id")) if sample else None
                )
                site = sites.get(sample_group.get("site_id")) if sample_group else None
                if site is None or site.get("site_uuid") != group["site_uuid"]:
                    raise ValueError(
                        "Claim site does not match its native sample owner"
                    )


def retained_account(root: Path) -> dict[str, Any]:
    """Read only the declared retained epoch, refusing changed source bytes."""
    sources = {name: (root / name).read_bytes() for name in _SOURCES}
    if any(
        hashlib.sha256(sources[name]).hexdigest() != digest
        for name, digest in _SOURCES.items()
    ):
        raise ValueError("Retained SEAD source identity changed")
    bundle = json.loads(sources[_CLAIMS])
    for table in (
        "tbl_geochronology",
        "tbl_analysis_entities",
        "tbl_analysis_values",
        "tbl_dendro_dates",
        "tbl_analysis_dating_ranges",
        "tbl_physical_samples",
        "tbl_sample_groups",
        "tbl_sites",
    ):
        if (
            bundle["table_payload_sha256"][table]
            != _SOURCES[_CAPTURE + table + ".json"]
        ):
            raise ValueError("Acquisition and normalized claim epochs differ")
    reviews = list(
        csv.DictReader(io.StringIO(sources[_REVIEW].decode("utf-8"), newline=""))
    )
    account = claim_overlap(reviews, bundle["claims"])
    geo = json.loads(sources[_CAPTURE + "tbl_geochronology.json"])["rows"]
    entities = json.loads(sources[_CAPTURE + "tbl_analysis_entities.json"])["rows"]
    tables = {
        table: json.loads(sources[_CAPTURE + table + ".json"])["rows"]
        for table in (
            "tbl_dendro_dates",
            "tbl_analysis_dating_ranges",
            "tbl_analysis_values",
            "tbl_physical_samples",
            "tbl_sample_groups",
            "tbl_sites",
        )
    }
    validate_native_owners(account, entities, tables)
    account["laboratory_groups"] = laboratory_groups(
        geo, entities, tables["tbl_physical_samples"]
    )
    account["source_table_withdrawals"] = {
        table: withdrawal_overlap(account, source_table=table)
        for table in _TABLES.values()
    }
    account["source_sha256"] = _SOURCES
    account["source_scope_id"] = bundle["source_scope_id"]
    return account


def main() -> None:
    """Write a source-bound account of possible chronology claim matches."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = retained_account(args.source)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(
            result,
            stream,
            ensure_ascii=False,
            sort_keys=True,
            indent=2,
            allow_nan=False,
        )
        stream.write("\n")


if __name__ == "__main__":
    main()
