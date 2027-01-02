"""Reconcile native archive owners with the retained horse sample roster."""

from __future__ import annotations

from collections import Counter
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import re

import pytest

from bijux_pollenomics.adna.projects.registry.archive_samples import (
    read_archive_project_samples,
)
from bijux_pollenomics.adna.projects.sample_master.archive import (
    _build_archive_sample_accession_lookup,
)
from bijux_pollenomics.adna.projects.sample_master.service import (
    build_project_sample_master_rows,
)
from tests.support.repository import REPOSITORY_ROOT

pytestmark = pytest.mark.generated_artifacts


def test_retained_horse_archive_and_public_roster_are_order_invariant(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.adna.projects.sample_master import archive

    data = REPOSITORY_ROOT / "data"
    project = "PRJEB44430"
    source = data / "adna/governance/source_library/projects" / project
    payload = gzip.decompress((source / "archive_metadata.html.gz").read_bytes())
    assert sha256(payload).hexdigest() == (
        "e5b7e5e8c9db09e68d7652286d3d7c7ff14dca4485077d45b5a1db5150b0f798"
    )
    text = payload.decode("utf-8")
    records = list(csv.DictReader(text.splitlines(), delimiter="\t"))
    assert len(records) == 1966
    assert {row["study_accession"] for row in records} == {project}

    owners: dict[str, set[str]] = {}
    for row in records:
        for submitted in row["submitted_ftp"].split(";"):
            label = Path(submitted.strip()).name
            label = re.sub(r"\.fastq\.gz$", "", label, flags=re.IGNORECASE)
            label = re.sub(r"_(?:E\d+|i\d+).*?$", "", label)
            label = re.sub(r"[^a-z0-9]+", "", label.casefold())
            if label and row["sample_accession"].strip():
                owners.setdefault(label, set()).add(row["sample_accession"].strip())
    assert len(owners) == 264
    assert all(len(values) == 1 for values in owners.values())
    expected = {label: next(iter(values)) for label, values in owners.items()}
    encoded = json.dumps(sorted(expected.items()), separators=(",", ":")).encode()
    assert sha256(encoded).hexdigest() == (
        "8df3feb17265ea68fb94e8c2b08cb739f3e732e022ea748026bc88adf028b59a"
    )
    assert _build_archive_sample_accession_lookup(data, project) == expected

    reversed_path = tmp_path / "adna/governance/source_library/projects" / project
    reversed_path.mkdir(parents=True)
    lines = text.splitlines()
    (reversed_path / "archive_metadata.html").write_text(
        "\n".join([lines[0], *reversed(lines[1:])]) + "\n", encoding="utf-8"
    )
    assert _build_archive_sample_accession_lookup(tmp_path, project) == expected

    with (source / "sample_master.csv").open(encoding="utf-8", newline="") as stream:
        retained = Counter(
            (
                row["preferred_sample_label"],
                row["archive_native_sample_id"],
                row["repo_stable_sample_id"],
                row["sample_identity_resolution"],
            )
            for row in csv.DictReader(stream)
        )
    rebuilt = build_project_sample_master_rows(data, project)
    actual = Counter(
        (
            row.preferred_sample_label,
            row.archive_native_sample_id,
            row.repo_stable_sample_id,
            row.sample_identity_resolution,
        )
        for row in rebuilt
    )
    assert len(rebuilt) == sum(retained.values()) == 264
    assert actual == retained
    assert [
        row.preferred_sample_label
        for row in rebuilt
        if not row.archive_native_sample_id
    ] == ["CAR05_Hun_m2458"]

    original_reader = archive.read_source_artifact_text

    def read_reordered_capture(path: Path, *, encoding: str = "utf-8") -> str:
        if path == source / "archive_metadata.html.gz":
            return "\n".join([lines[0], *reversed(lines[1:])]) + "\n"
        return original_reader(path, encoding=encoding)

    monkeypatch.setattr(archive, "read_source_artifact_text", read_reordered_capture)
    assert (
        Counter(
            (
                row.preferred_sample_label,
                row.archive_native_sample_id,
                row.repo_stable_sample_id,
                row.sample_identity_resolution,
            )
            for row in build_project_sample_master_rows(data, project)
        )
        == retained
    )

    columns = lines[0].split("\t")
    fields = lines[1].split("\t")
    fields[columns.index("study_accession")] = "PRJEB999999"
    altered = "\n".join([lines[0], "\t".join(fields), *lines[2:]]) + "\n"

    def read_foreign_capture(path: Path, *, encoding: str = "utf-8") -> str:
        if path == source / "archive_metadata.html.gz":
            return altered
        return original_reader(path, encoding=encoding)

    monkeypatch.setattr(archive, "read_source_artifact_text", read_foreign_capture)
    with pytest.raises(ValueError, match="unverified study ownership"):
        build_project_sample_master_rows(data, project)


def test_retained_foreign_studies_are_not_inferred_as_project_aliases() -> None:
    source = (
        REPOSITORY_ROOT
        / "data/adna/governance/source_library/projects/PRJEB90141/archive_metadata.html.gz"
    )
    with pytest.raises(ValueError, match="unverified study ownership"):
        read_archive_project_samples(source, expected_project="PRJEB90141")


def test_retained_world_horse_members_preserve_archive_and_citation_ownership() -> None:
    """Trace represented horse members without inferring specimen equivalence."""
    data = REPOSITORY_ROOT / "data"
    project = "PRJEB44430"
    source = data / "adna/governance/source_library/projects" / project
    archive_samples = {
        sample.archive_native_sample_id
        for sample in read_archive_project_samples(
            source / "archive_metadata.html.gz", expected_project=project
        )
    }
    master = {
        row.repo_stable_sample_id: row
        for row in build_project_sample_master_rows(data, project)
    }
    layer = json.loads(
        (
            REPOSITORY_ROOT / "docs/report/world/world_animal_localities.geojson"
        ).read_text(encoding="utf-8")
    )
    represented: set[str] = set()
    for feature in layer["features"]:
        properties = feature["properties"]
        members = {
            member
            for member in properties.get("sample_ids", [])
            if member.startswith("prjeb44430:")
        }
        if not members:
            continue
        assert project in properties["project_accessions"]
        if set(properties["project_accessions"]) == {project}:
            assert properties["paper_doi"] == "10.1038/s41586-021-04018-9"
        assert properties["species_latin_name"] == "Equus caballus"
        assert {f"equus_caballus:sample:{member}" for member in members} <= set(
            properties["sample_record_ids"]
        )
        assert {
            (support["sample_id"], support["source_release"])
            for support in properties["sample_chronologies"]
            if support["sample_id"] in members
        } == {(member, project) for member in members}
        assert represented.isdisjoint(members)
        represented.update(members)
        for member in members:
            row = master[member]
            assert row.project_accession == project
            assert row.archive_native_sample_id in archive_samples
            assert row.sample_identity_resolution == "final"
    assert represented
