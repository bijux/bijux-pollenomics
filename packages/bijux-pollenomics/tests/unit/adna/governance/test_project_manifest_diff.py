"""Manifest comparison must not discard repeated project evidence by order."""

from dataclasses import replace

import pytest

from bijux_pollenomics.adna.governance.reviews import (
    build_species_manifest_diff,
    build_species_project_manifest,
)


@pytest.mark.parametrize("side", ["previous", "current"])
@pytest.mark.parametrize("identical", [False, True])
@pytest.mark.parametrize("reverse", [False, True])
def test_duplicate_accessions_are_refused_in_either_order(
    side: str, identical: bool, reverse: bool
) -> None:
    manifest = build_species_project_manifest("horse")
    row = manifest.projects[0]
    duplicate = row if identical else replace(row, notes=row.notes + " changed")
    rows = (row, duplicate)
    if reverse:
        rows = tuple(reversed(rows))
    invalid = replace(manifest, projects=rows)
    with pytest.raises(
        ValueError, match=f"Duplicate project accession in {side} manifest"
    ):
        build_species_manifest_diff(
            invalid if side == "previous" else manifest,
            invalid if side == "current" else manifest,
        )


def test_empty_real_manifest_and_order_independent_changes() -> None:
    manifest = build_species_project_manifest("horse")
    assert len(manifest.projects) >= 3
    empty = replace(manifest, projects=())
    assert not build_species_manifest_diff(empty, empty).added_projects
    same = build_species_manifest_diff(
        manifest, replace(manifest, projects=tuple(reversed(manifest.projects)))
    )
    assert (
        not same.added_projects
        and not same.removed_projects
        and not same.changed_projects
    )
    one, two, three = manifest.projects[:3]
    before = replace(manifest, projects=(one, two))
    after = replace(
        manifest, projects=(replace(two, notes=two.notes + " changed"), three)
    )
    result = build_species_manifest_diff(before, after)
    assert [r.project_accession for r in result.added_projects] == [
        three.project_accession
    ]
    assert [r.project_accession for r in result.removed_projects] == [
        one.project_accession
    ]
    assert len(result.changed_projects) == 1
    assert result.changed_projects[0].project_accession == two.project_accession
    assert result.changed_projects[0].changed_fields == ("notes",)
    assert (
        result.as_dict()
        == build_species_manifest_diff(
            replace(before, projects=tuple(reversed(before.projects))),
            replace(after, projects=tuple(reversed(after.projects))),
        ).as_dict()
    )


@pytest.mark.parametrize("side", ["previous", "current"])
@pytest.mark.parametrize("reverse", [False, True])
@pytest.mark.parametrize(
    "spelling", ["ENA:PRJEB10854", "ena: PRJEB10854", " PRJEB10854 "]
)
def test_recognized_project_aliases_in_one_manifest_are_refused(
    side: str, reverse: bool, spelling: str
) -> None:
    manifest = build_species_project_manifest("horse")
    row = replace(manifest.projects[0], project_accession="PRJEB10854")
    alias = replace(row, project_accession=spelling)
    rows = (alias, row) if reverse else (row, alias)
    bad = replace(manifest, projects=rows)
    valid = replace(manifest, projects=(row,))
    with pytest.raises(ValueError, match=f"aliases in {side} manifest"):
        build_species_manifest_diff(
            bad if side == "previous" else valid, bad if side == "current" else valid
        )


@pytest.mark.parametrize("reverse", [False, True])
def test_recognized_alias_across_snapshots_is_refused(reverse: bool) -> None:
    manifest = build_species_project_manifest("horse")
    row = replace(manifest.projects[0], project_accession="PRJEB10854")
    raw = replace(manifest, projects=(row,))
    qualified = replace(
        manifest, projects=(replace(row, project_accession="ENA:PRJEB10854"),)
    )
    with pytest.raises(ValueError, match="aliases across manifests"):
        build_species_manifest_diff(
            qualified if reverse else raw, raw if reverse else qualified
        )
    assert not build_species_manifest_diff(qualified, qualified).changed_projects


def test_distinct_families_and_unrecognized_tokens_remain_distinct() -> None:
    manifest = build_species_project_manifest("horse")
    row = manifest.projects[0]
    tokens = ("PRJEB10854", "SRP10854", "ENA:not-an-accession", "not-an-accession")
    complete = replace(
        manifest,
        projects=tuple(replace(row, project_accession=token) for token in tokens),
    )
    result = build_species_manifest_diff(complete, complete)
    assert (
        not result.added_projects
        and not result.removed_projects
        and not result.changed_projects
    )


def test_tracked_species_builders_remain_comparable() -> None:
    from bijux_pollenomics.adna.species.tracked_species import TRACKED_ADNA_SPECIES

    for species in TRACKED_ADNA_SPECIES:
        manifest = build_species_project_manifest(species)
        result = build_species_manifest_diff(manifest, manifest)
        assert not result.added_projects
        assert not result.removed_projects
        assert not result.changed_projects
