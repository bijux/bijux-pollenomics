"""Membership differences preserve recorded country decisions and source support."""

import csv
import hashlib
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.swedish_register.country_difference import (
    write_difference,
)
from bijux_pollenomics_dev.source_completion.swedish_register.model import (
    reconcile_register,
)
from bijux_pollenomics_dev.source_completion.swedish_register.parquet import (
    write_register,
)


def test_country_difference_retains_both_sides_and_support(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    sites = [
        {
            "site_id": "s1",
            "source_site_id": 1,
            "country_code": "SE",
            "source_payload": {"sitename": "Assigned"},
            "boundary_version": "natural-earth:5.1.1",
            "country_decision_status": "assigned",
        },
        {
            "site_id": "s2",
            "source_site_id": 2,
            "country_code": "UNASSIGNED",
            "source_payload": {"sitename": "Query"},
            "country_ambiguity_reason": "near_boundary",
        },
        {
            "site_id": "s3",
            "source_site_id": 3,
            "country_code": "SE",
            "source_payload": {"sitename": "Shared"},
        },
    ]
    units = [{"site_id": "s2", "collection_unit_id": "u", "country_code": "UNASSIGNED"}]
    dataset = {
        "site_id": "s2",
        "collection_unit_id": "u",
        "dataset_id": "d",
        "country_code": "UNASSIGNED",
    }
    sample = dict(dataset, sample_id="p")
    screen = [
        dict(
            sample,
            screen_status="refused",
            lra_admission_status="refused",
            reason_codes=["age_missing"],
            owned_comparable_age_claim_ids=[],
        )
    ]
    register = reconcile_register(sites, units, [dataset], [sample], screen, {2, 3})
    source = tmp_path / "artifacts/register.parquet"
    write_register(
        register,
        repository=tmp_path,
        output=source,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="c" * 64,
        query_sha256="b" * 64,
        query_captured_at="2026-10-01T00:00:00Z",
    )
    digest = hashlib.sha256(source.read_bytes()).hexdigest()
    output = tmp_path / "artifacts/country-difference.csv"
    assert write_difference(tmp_path, source, digest, output) == 2
    with output.open(newline="", encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    assert [row["relation"] for row in rows] == ["assigned_only", "query_only"]
    assert (
        rows[0]["source_name"] == "Assigned"
        and rows[0]["boundary_version"] == "natural-earth:5.1.1"
    )
    assert (
        rows[1]["country_ambiguity_reason"] == "near_boundary"
        and rows[1]["samples"] == "1"
    )
    assert all(row["register_sha256"] == digest for row in rows)
    with pytest.raises(FileExistsError):
        write_difference(tmp_path, source, digest, output)
    with pytest.raises(ValueError, match="expected identity"):
        write_difference(tmp_path, source, "0" * 64, tmp_path / "artifacts/wrong.csv")


def test_spreadsheet_formula_source_name_is_refused(tmp_path: Path) -> None:
    (tmp_path / "artifacts").mkdir()
    sites = [
        {
            "site_id": "s",
            "source_site_id": 1,
            "country_code": "SE",
            "source_payload": {"sitename": " =1+1"},
        }
    ]
    register = reconcile_register(sites, [], [], [], [], set())
    source = tmp_path / "artifacts/register.parquet"
    write_register(
        register,
        repository=tmp_path,
        output=source,
        source_snapshot="snapshot",
        relational_manifest_sha256="a" * 64,
        screen_sha256="c" * 64,
        query_sha256="b" * 64,
        query_captured_at="2026-10-01T00:00:00Z",
    )
    output = tmp_path / "artifacts/country-difference.csv"
    with pytest.raises(ValueError, match="unsafe"):
        write_difference(
            tmp_path, source, hashlib.sha256(source.read_bytes()).hexdigest(), output
        )
    assert not output.exists()
