"""Retain qualified frozen null chronology wrappers without inventing IDs."""

from collections.abc import Callable
from hashlib import sha256
import os
from pathlib import Path
from typing import Any

import pytest

from bijux_pollenomics.collection.sources.neotoma.resource_catalogue import (
    version_delta,
)
from bijux_pollenomics.collection.sources.neotoma.resource_catalogue.archive import (
    write_neotoma_source_archive,
)


def test_archive_comparison_preserves_unresolved_frozen_chronologies(
    catalogue_sources: Callable[..., dict[str, Any]],
    publish_catalogue: Callable[..., tuple[Path, str, dict[str, Path]]],
    tmp_path: Path,
) -> None:
    """Exercise capture, qualified reader, comparison and optional partition checker."""
    inputs = catalogue_sources(
        frozen_dataset_wrapper=True,
        frozen_chronology_metadata=[
            {"chronology": None},
            {"chronology": {"chronologyid": None, "chroncontrols": []}},
            {"chronology": {"chroncontrols": []}},
        ],
    )
    catalogue, pin, captures = publish_catalogue(inputs)
    output = tmp_path / "archive"
    write_neotoma_source_archive(
        output,
        catalogue_directory=catalogue,
        expected_catalogue_manifest_sha256=pin,
        capture_sources=captures,
    )
    manifest = sha256((output / "manifest.json").read_bytes()).hexdigest()
    checker_env = os.environ.get("BIJUX_LRA_NEOTOMA_ROSTER_DELTA_CHECKER")
    checker = Path(checker_env) if checker_env else None
    result = version_delta.compare_archive_versions(
        output, expected_manifest_sha256=manifest, dataset_id=201, checker=checker
    )
    assert result["formal_roster_partition_checked"] is (checker is not None)
    assert result["chronology_ids"] == {
        "both_reported_ids": [],
        "current_only_ids": [],
        "frozen_only_ids": [],
    }
    assert result["chronology_identity_unresolved"]["doi_frozen"] == {
        "missing": 1,
        "null": 1,
        "null_wrapper": 1,
    }
    assert result["overlapping_chronology_fields"] == []


@pytest.mark.parametrize(
    ("bad", "reason"),
    [
        ([{}], "unresolved_frozen_schema"),
        ([{"chronology": []}], "unresolved_frozen_schema"),
        (
            [
                {"chronology": {"chronologyid": 7, "chroncontrols": []}},
                {"chronology": {"chronologyid": 7, "chroncontrols": []}},
            ],
            "duplicate native chronology identity",
        ),
    ],
)
def test_archive_refuses_malformed_or_duplicate_chronologies(
    catalogue_sources: Callable[..., dict[str, Any]],
    publish_catalogue: Callable[..., tuple[Path, str, dict[str, Path]]],
    tmp_path: Path,
    bad: object,
    reason: str,
) -> None:
    """The archive must not convert malformed or duplicate rows to identities."""
    inputs = catalogue_sources(
        frozen_dataset_wrapper=True, frozen_chronology_metadata=bad
    )
    catalogue, pin, captures = publish_catalogue(inputs)
    output = tmp_path / "archive"
    write_neotoma_source_archive(
        output,
        catalogue_directory=catalogue,
        expected_catalogue_manifest_sha256=pin,
        capture_sources=captures,
    )
    manifest = sha256((output / "manifest.json").read_bytes()).hexdigest()
    with pytest.raises(ValueError, match=reason):
        version_delta.compare_archive_versions(
            output, expected_manifest_sha256=manifest, dataset_id=201
        )


def test_archive_refuses_foreign_frozen_owner(
    catalogue_sources: Callable[..., dict[str, Any]],
    publish_catalogue: Callable[..., tuple[Path, str, dict[str, Path]]],
    tmp_path: Path,
) -> None:
    """A frozen body with a different native owner remains unqualified."""
    inputs = catalogue_sources(frozen_dataset_wrapper=True, frozen_site_offset=1)
    catalogue, pin, captures = publish_catalogue(inputs)
    output = tmp_path / "archive"
    write_neotoma_source_archive(
        output,
        catalogue_directory=catalogue,
        expected_catalogue_manifest_sha256=pin,
        capture_sources=captures,
    )
    manifest = sha256((output / "manifest.json").read_bytes()).hexdigest()
    with pytest.raises(ValueError, match="unresolved_frozen_schema"):
        version_delta.compare_archive_versions(
            output, expected_manifest_sha256=manifest, dataset_id=201
        )
