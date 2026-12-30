"""Regression coverage for data-collector replacement rollback."""

from __future__ import annotations

from pathlib import Path
import tempfile
from types import SimpleNamespace
from typing import cast
import unittest
from unittest.mock import patch

import pytest

from bijux_pollenomics.collection.sources.neotoma.publication.collection import (
    CollectionTreeWriter,
)
from bijux_pollenomics.collection.workflow.collection import (
    collect_data,
)
from bijux_pollenomics.collection.workflow.planning.layout import (
    write_data_directory_readme,
)

from .publication_support import assert_owned_candidate

pytestmark = pytest.mark.generated_artifacts


class ReplacementRollbackTests(unittest.TestCase):
    def test_aadr_success_retains_the_previous_owned_tree(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            prior = output_root / "aadr" / "v62.0" / "prior.anno"
            prior.parent.mkdir(parents=True)
            prior.write_bytes(b"prior source")
            candidates: list[Path] = []

            def download(*, output_root: Path, version: str) -> SimpleNamespace:
                assert_owned_candidate(output_root, prior.parents[1])
                candidates.append(output_root)
                fresh = output_root / version / "fresh.anno"
                fresh.parent.mkdir(parents=True)
                fresh.write_bytes(b"fresh source")
                return SimpleNamespace(downloaded_files=(fresh,))

            with patch(
                "bijux_pollenomics.collection.workflow.collection.download_aadr_anno_files",
                side_effect=download,
            ):
                collect_data(
                    output_root=output_root, sources=("aadr",), version="v62.0"
                )
            self.assertEqual(len(candidates), 1)
            self.assertEqual(
                (prior.parent / "fresh.anno").read_bytes(), b"fresh source"
            )
            self.assertFalse(prior.exists())
            retained = candidates[0].parent / "prior" / "v62.0" / "prior.anno"
            self.assertEqual(retained.read_bytes(), b"prior source")

    def test_aadr_failed_callback_preserves_prior_and_partial_candidate(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            prior = output_root / "aadr" / "v62.0" / "prior.anno"
            prior.parent.mkdir(parents=True)
            prior.write_bytes(b"prior source")
            candidates: list[Path] = []

            def download(*, output_root: Path, version: str) -> SimpleNamespace:
                assert_owned_candidate(output_root, prior.parents[1])
                candidates.append(output_root)
                partial = output_root / version / "partial.anno"
                partial.parent.mkdir(parents=True)
                partial.write_bytes(b"partial source")
                raise RuntimeError("controlled download failure")

            with (
                patch(
                    "bijux_pollenomics.collection.workflow.collection.download_aadr_anno_files",
                    side_effect=download,
                ),
                self.assertRaisesRegex(RuntimeError, "controlled download failure"),
            ):
                collect_data(
                    output_root=output_root, sources=("aadr",), version="v62.0"
                )
            self.assertEqual(len(candidates), 1)
            self.assertEqual(prior.read_bytes(), b"prior source")
            self.assertEqual(
                (candidates[0] / "v62.0" / "partial.anno").read_bytes(),
                b"partial source",
            )

    def test_existing_neotoma_source_is_refused_without_replacement(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "custom-data"
            prior = output_root / "neotoma" / "source" / "retained.txt"
            prior.parent.mkdir(parents=True)
            prior.write_bytes(b"retained source evidence")

            with (
                patch(
                    "bijux_pollenomics.collection.workflow.collection.fetch_country_boundaries",
                    return_value={"Sweden": {"features": []}},
                ),
                patch(
                    "bijux_pollenomics.collection.sources.neotoma.collection._collect_neotoma_data_into_dir"
                ) as collect_into_dir,
                patch("socket.socket.connect", side_effect=AssertionError("offline")),
                self.assertRaisesRegex(FileExistsError, "output already exists"),
            ):
                collect_data(output_root=output_root, sources=("neotoma",))
            collect_into_dir.assert_not_called()
            self.assertEqual(prior.read_bytes(), b"retained source evidence")
            self.assertFalse((output_root / ".neotoma.staging").exists())

    def test_failed_new_neotoma_collection_retains_partial_owned_staging(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"

            def fail_after_partial_write(*args: object, **kwargs: object) -> object:
                writer = cast(CollectionTreeWriter, kwargs["writer"])
                writer.write_bytes("normalized/partial.csv", b"partial")
                raise RuntimeError("upstream failure")

            with (
                patch(
                    "bijux_pollenomics.collection.workflow.collection.fetch_country_boundaries",
                    return_value={"Sweden": {"features": []}},
                ),
                patch(
                    "bijux_pollenomics.collection.sources.neotoma.collection._collect_neotoma_data_into_dir",
                    side_effect=fail_after_partial_write,
                ),
                patch("socket.socket.connect", side_effect=AssertionError("offline")),
                self.assertRaisesRegex(RuntimeError, "upstream failure"),
            ):
                collect_data(output_root=output_root, sources=("neotoma",))
            self.assertFalse((output_root / "neotoma").exists())
            partial = output_root / ".neotoma.staging" / "normalized" / "partial.csv"
            self.assertEqual(partial.read_bytes(), b"partial")

    def test_collect_data_preserves_root_contract_files_when_collection_fails(
        self,
    ) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            readme_path = output_root / "README.md"
            summary_path = output_root / "collection_summary.json"
            output_root.mkdir(parents=True, exist_ok=True)
            write_data_directory_readme(output_root, version="v62.0")
            original_readme = readme_path.read_bytes()
            summary_path.write_text('{"status": "kept"}', encoding="utf-8")

            with patch(
                "bijux_pollenomics.collection.workflow.collection.download_aadr_anno_files"
            ) as download_aadr:
                download_aadr.side_effect = RuntimeError("download failure")

                with self.assertRaisesRegex(RuntimeError, "download failure"):
                    collect_data(
                        output_root=output_root, sources=("aadr",), version="v62.0"
                    )

            self.assertEqual(readme_path.read_bytes(), original_readme)
            self.assertEqual(
                summary_path.read_text(encoding="utf-8"), '{"status": "kept"}'
            )

    def test_unrecognized_readme_is_preserved_before_download(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            output_root = Path(tmp) / "data"
            output_root.mkdir()
            readme = output_root / "README.md"
            readme.write_bytes(b"owner-authored content")
            with (
                patch(
                    "bijux_pollenomics.collection.workflow.collection.download_aadr_anno_files"
                ) as download,
                self.assertRaisesRegex(ValueError, "unrecognized content"),
            ):
                collect_data(output_root=output_root, sources=("aadr",))
            download.assert_not_called()
            self.assertEqual(readme.read_bytes(), b"owner-authored content")
