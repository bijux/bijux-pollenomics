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


def test_qualified_aliases_remain_distinct_in_this_exact_token_comparison() -> None:
    manifest = build_species_project_manifest("horse")
    original = manifest.projects[0]
    qualified = replace(original, project_accession="ENA:" + original.project_accession)
    previous = replace(manifest, projects=(original,))
    current = replace(manifest, projects=(qualified,))
    result = build_species_manifest_diff(previous, current)
    assert [row.project_accession for row in result.removed_projects] == [
        original.project_accession
    ]
    assert [row.project_accession for row in result.added_projects] == [
        qualified.project_accession
    ]
