"""Regression coverage for data-collector source selection."""

from __future__ import annotations

from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.workflow.collection import (
    AVAILABLE_SOURCES,
    collect_data,
    normalize_requested_sources,
)

pytestmark = pytest.mark.generated_artifacts


class SourceSelectionTests(unittest.TestCase):
    def test_normalize_requested_sources_expands_all(self) -> None:
        self.assertEqual(normalize_requested_sources(["all"]), AVAILABLE_SOURCES)

    def test_normalize_requested_sources_deduplicates_preserving_order(self) -> None:
        self.assertEqual(
            normalize_requested_sources(["raa", "aadr", "raa"]),
            ("raa", "aadr"),
        )

    def test_collect_data_rejects_unsupported_sources_without_writing_output(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"

            with self.assertRaisesRegex(
                ValueError, "Unsupported data source: unsupported"
            ):
                collect_data(
                    output_root=output_root, sources=("unsupported",), version="v62.0"
                )

            self.assertFalse(output_root.exists())


@pytest.mark.parametrize(
    "sources",
    [("all", "typo"), ("typo", "all"), ("all", " "), ("", "all")],
)
def test_invalid_selector_refuses_before_any_collection(
    tmp_path: Path, sources
) -> None:
    with (
        patch(
            "bijux_pollenomics.collection.workflow.collection.download_aadr_anno_files"
        ) as aadr,
        patch(
            "bijux_pollenomics.collection.workflow.collection.resolve_country_boundaries"
        ) as boundaries,
        pytest.raises(ValueError),
    ):
        collect_data(output_root=tmp_path / "data", sources=sources)
    aadr.assert_not_called()
    boundaries.assert_not_called()
    assert not (tmp_path / "data").exists()


def test_redundant_valid_all_and_duplicates_have_declared_order() -> None:
    assert (
        normalize_requested_sources([" SEAD ", "all", "sead", "ALL"])
        == AVAILABLE_SOURCES
    )
    assert normalize_requested_sources([" SEAD ", "aadr", "sead"]) == ("sead", "aadr")


def test_aadr_uses_specialized_versioned_collector_before_boundaries(
    tmp_path: Path,
) -> None:
    from types import SimpleNamespace

    from bijux_pollenomics.collection.workflow import collection

    staging = tmp_path / "staging"
    with (
        patch.object(collection, "download_aadr_anno_files") as aadr,
        patch.object(collection, "collect_into_staging_dir") as stage,
        patch.object(
            collection, "resolve_country_boundaries", side_effect=RuntimeError("stop")
        ),
        pytest.raises(RuntimeError, match="stop"),
    ):
        aadr.return_value = SimpleNamespace(downloaded_files=(Path("annotation"),))
        stage.side_effect = lambda *, final_output_root, collect: collect(staging)
        collect_data(output_root=tmp_path / "data", sources=("aadr",), version="v62.0")
    aadr.assert_called_once_with(output_root=staging, version="v62.0")
    assert stage.call_args.kwargs["final_output_root"] == tmp_path / "data" / "aadr"
