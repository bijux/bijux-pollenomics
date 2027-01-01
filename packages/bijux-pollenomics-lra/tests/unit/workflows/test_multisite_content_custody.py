"""Multisite bundles retain their producer's complete computed content."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace
from pathlib import Path
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.api import (
    MultisiteRevealsInput,
    PublicationRevealsConfig,
    run_reveals_multisite,
)
from bijux_pollenomics_lra.outputs import publication
from bijux_pollenomics_lra.outputs.checksums import _write_checksum_manifest


def computed(inputs: MultisiteRevealsInput) -> Any:
    draws = {"recent": np.tile([[0, 0], [0, 1], [1, 0], [1, 1]], (250, 1))}
    return run_reveals_multisite(
        inputs, PublicationRevealsConfig("synthetic-bp"), bootstrap_indices=draws
    )


@pytest.mark.parametrize(
    "field",
    [
        "cover_scaled",
        "cover_closed",
        "standard_error",
        "site_count",
        "availability",
        "site_cover",
        "site_standard_error",
        "deposition",
        "regional_draws",
        "diagnostics",
        "manifest",
    ],
)
def test_changed_result_content_refuses_before_writing(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    field: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = computed(publication_inputs)
    if field == "cover_scaled":
        result.cover.iloc[0] *= 100
    elif field == "cover_closed":
        result.cover.iloc[0] = [0.2, 0.3, 0.5]
    elif field == "standard_error":
        result.standard_error.iloc[0, 0] += 0.1
    elif field == "site_count":
        result.site_count.iloc[0] += 1
    elif field == "availability":
        availability = result.availability.copy(deep=True)
        availability.iloc[0, 0] = not bool(availability.iloc[0, 0])
        result.availability = availability
    elif field == "site_cover":
        result.site_cover["small"].iloc[0, 0] += 0.1
    elif field == "site_standard_error":
        result.site_standard_error["small"].iloc[0, 0] += 0.1
    elif field == "deposition":
        result.deposition["small"].iloc[0, 0] += 0.1
    elif field == "regional_draws":
        draws = result.regional_cover_draws["recent"].copy()
        draws[0] = [0.2, 0.3, 0.5]
        result.regional_cover_draws = {"recent": draws}
    elif field == "diagnostics":
        result.diagnostics.append({"status": "changed"})
    else:
        result.manifest = replace(
            result.manifest, parameters={**result.manifest.parameters, "mutated": True}
        )
    destination = tmp_path / field
    writer = publication.write_multisite_result
    calls: list[Path] = []

    def record_writer(value: Any, path: Path) -> Path:
        calls.append(path)
        return writer(value, path)

    monkeypatch.setattr(publication, "write_multisite_result", record_writer)
    with pytest.raises(ValueError):
        result.write(destination)
    assert calls == [destination]
    assert not destination.exists()


def test_valid_snapshot_writes_identity_and_unsealed_replacements_refuse(
    publication_inputs: MultisiteRevealsInput, tmp_path: Path
) -> None:
    import json

    result = computed(publication_inputs)
    assert result._content_identity is not None
    copied = deepcopy(result)
    destination = copied.write(tmp_path / "valid")
    identity = json.loads(
        (destination / "computation-content-identity.json").read_text()
    )
    assert identity["sha256"] == result._content_identity
    with pytest.raises(AttributeError):
        result._content_identity = "0" * 64
    replacement = replace(result)
    assert replacement._content_identity is None
    with pytest.raises(ValueError, match="unverified"):
        replacement.write(tmp_path / "replacement")
    assert not (tmp_path / "replacement").exists()


def test_original_mutation_during_staging_refuses_without_overwrite(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = computed(publication_inputs)
    original = publication._write_multisite_files

    def mutate(snapshot: Any, *args: Any) -> None:
        result.cover.iloc[0] = [0.2, 0.3, 0.5]
        original(snapshot, *args)

    monkeypatch.setattr(publication, "_write_multisite_files", mutate)
    destination = tmp_path / "race"
    with pytest.raises(ValueError, match="changed during publication"):
        result.write(destination)
    assert not destination.exists()


def test_staged_file_mutation_even_with_rehashed_checksums_refuses(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = computed(publication_inputs)
    original = _write_checksum_manifest

    def mutate(destination: Path) -> Path:
        (destination / "regional-cover.csv").write_text("altered\n")
        return original(destination)

    monkeypatch.setattr(publication, "_write_checksum_manifest", mutate)
    destination = tmp_path / "tamper"
    with pytest.raises(ValueError, match="changed before checksums"):
        result.write(destination)
    assert not destination.exists()


@pytest.mark.parametrize("field", ["draws", "bootstrap"])
def test_mutated_staging_buffers_cannot_rebind_checksums(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    field: str,
) -> None:
    result = computed(publication_inputs)
    original = publication._write_multisite_files

    def mutate(
        snapshot: Any, destination: Path, bins: Any, indices: Any, diagnostics: bytes
    ) -> None:
        if field == "draws":
            bins[0][2][0] = [0.2, 0.3, 0.5]
        else:
            indices["recent"][0, 0] = 1 - indices["recent"][0, 0]
        original(snapshot, destination, bins, indices, diagnostics)

    monkeypatch.setattr(publication, "_write_multisite_files", mutate)
    destination = tmp_path / field
    with pytest.raises(ValueError, match="differ from computed content"):
        result.write(destination)
    assert not destination.exists()


def test_rehashed_staged_file_after_writer_is_still_refused(
    publication_inputs: MultisiteRevealsInput,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    result = computed(publication_inputs)
    original = publication._write_multisite_files

    def mutate(snapshot: Any, destination: Path, *args: Any) -> None:
        original(snapshot, destination, *args)
        (destination / "regional-cover.csv").write_text("altered\n")
        _write_checksum_manifest(destination)

    monkeypatch.setattr(publication, "_write_multisite_files", mutate)
    destination = tmp_path / "rehash"
    with pytest.raises(ValueError, match="differ from computed content"):
        result.write(destination)
    assert not destination.exists()
