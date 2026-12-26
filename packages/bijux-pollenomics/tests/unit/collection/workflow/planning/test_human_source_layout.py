"""Human layout descriptions must reflect inspected source availability."""

import json
from pathlib import Path

import pytest

from bijux_pollenomics.collection.workflow.planning.layout import (
    ensure_homo_sapiens_adna_layout,
    render_homo_sapiens_readme,
)


def _readme(root: Path) -> str:
    return (root / "adna/species/homo_sapiens/README.md").read_text()


def test_empty_layout_does_not_claim_captured_source(tmp_path: Path) -> None:
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    text = _readme(tmp_path)
    assert "| missing |" in text
    assert "| present |" not in text
    assert "| present through the governed symlink |" not in text
    assert "does not establish source validity or redistribution rights" in text


def test_render_without_a_root_describes_a_plan() -> None:
    text = render_homo_sapiens_readme("v99.1")
    assert "planned; not inspected" in text
    assert "| present |" not in text


def test_conflicting_link_preserves_existing_readme_and_tree(tmp_path: Path) -> None:
    species = tmp_path / "adna/species/homo_sapiens"
    (species / "raw/aadr").mkdir(parents=True)
    note = species / "README.md"
    note.write_text("source custodian's note\n")
    before = sorted(
        path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*")
    )
    with pytest.raises(ValueError, match="symlink"):
        ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert note.read_text() == "source custodian's note\n"
    assert (
        sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*"))
        == before
    )


@pytest.mark.parametrize("conflict", ["normalized", "README.md", "raw"])
def test_managed_destination_conflicts_are_found_before_writes(
    tmp_path: Path, conflict: str
) -> None:
    species = tmp_path / "adna/species/homo_sapiens"
    species.mkdir(parents=True)
    blocker = species / conflict
    if conflict == "README.md":
        blocker.mkdir()
    else:
        blocker.write_text("preserve\n")
    before = sorted(
        path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*")
    )
    with pytest.raises(ValueError):
        ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert (
        sorted(path.relative_to(tmp_path).as_posix() for path in tmp_path.rglob("*"))
        == before
    )


def test_populated_release_is_readable_but_not_scientifically_admitted(
    tmp_path: Path,
) -> None:
    release = tmp_path / "aadr/v99.1"
    (release / "1240k").mkdir(parents=True)
    (release / "ho").mkdir()
    (release / "release_manifest.json").write_text(
        json.dumps({"source": "AADR", "requested_version": "v99.1"})
    )
    (release / "1240k/v99.1.1240K.aadr.PUB.anno").write_text("source header\n")
    (release / "ho/v99.1.HO.aadr.PUB.anno").write_text("source header\n")
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    text = _readme(tmp_path)
    assert "| readable; release label matches |" in text
    assert text.count("| readable file; contents not validated |") == 2
    assert "source validity or redistribution rights" in text


@pytest.mark.parametrize(
    "manifest", ["not JSON", "[]", '{"source":"AADR","requested_version":"v98"}']
)
def test_invalid_or_other_release_manifest_is_not_described_as_current(
    tmp_path: Path, manifest: str
) -> None:
    release = tmp_path / "aadr/v99.1"
    release.mkdir(parents=True)
    (release / "release_manifest.json").write_text(manifest)
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    text = _readme(tmp_path)
    assert "| invalid release identity |" in text
    assert "| readable; release label matches |" not in text


def test_dangling_source_link_remains_visible(tmp_path: Path) -> None:
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert "link target missing" in _readme(tmp_path)


def test_symlinked_managed_parent_cannot_redirect_publication(tmp_path: Path) -> None:
    outside = tmp_path / "separate"
    outside.mkdir()
    (tmp_path / "adna").symlink_to(outside, target_is_directory=True)
    with pytest.raises(ValueError, match="symlink"):
        ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert list(outside.iterdir()) == []


def test_unrecognized_readme_is_preserved_before_generation(tmp_path: Path) -> None:
    species = tmp_path / "adna/species/homo_sapiens"
    species.mkdir(parents=True)
    readme = species / "README.md"
    readme.write_text("source custodian's note\n")
    with pytest.raises(ValueError, match="unrecognized content"):
        ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert readme.read_text() == "source custodian's note\n"
    assert sorted(path.name for path in species.iterdir()) == ["README.md"]


def test_collection_checks_layout_before_collecting_sources(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.workflow import collection

    species = tmp_path / "adna/species/homo_sapiens"
    (species / "raw/aadr").mkdir(parents=True)

    def forbidden(**kwargs: object) -> None:
        pytest.fail("a known layout conflict must be checked before source acquisition")

    monkeypatch.setattr(collection, "download_aadr_anno_files", forbidden)
    with pytest.raises(ValueError, match="symlink"):
        collection.collect_data(tmp_path, ["aadr"], "v99.1")


@pytest.mark.parametrize(
    "content",
    [
        "# Homo Sapiens Ancient-DNA Evidence View\n\nsource custodian's note\n",
        render_homo_sapiens_readme("v99.1") + "source custodian's note\n",
        render_homo_sapiens_readme("v99.1").replace(
            "## Evidence Boundary", "## Reviewed by custodian"
        ),
    ],
)
def test_heading_or_changed_generated_body_does_not_authorize_overwrite(
    tmp_path: Path, content: str
) -> None:
    species = tmp_path / "adna/species/homo_sapiens"
    species.mkdir(parents=True)
    readme = species / "README.md"
    readme.write_text(content)
    with pytest.raises(ValueError, match="unrecognized content or edits"):
        ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert readme.read_text() == content
    assert list(species.iterdir()) == [readme]


def test_collection_rejects_root_readme_conflict_before_acquisition(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.collection.workflow import collection

    (tmp_path / "README.md").mkdir()

    def forbidden(**kwargs: object) -> None:
        pytest.fail("root README conflict must precede source acquisition")

    monkeypatch.setattr(collection, "download_aadr_anno_files", forbidden)
    with pytest.raises(ValueError, match="regular file"):
        collection.collect_data(tmp_path, ["aadr"], "v99.1")
    assert sorted(path.name for path in tmp_path.iterdir()) == ["README.md"]


def test_read_only_readme_is_detected_before_creating_layout(tmp_path: Path) -> None:
    import os

    species = tmp_path / "adna/species/homo_sapiens"
    species.mkdir(parents=True)
    readme = species / "README.md"
    readme.write_text(render_homo_sapiens_readme("v99.1"))
    readme.chmod(0o400)
    try:
        if os.access(readme, os.W_OK):
            pytest.skip("effective identity can write mode0400 files")
        with pytest.raises(ValueError, match="not writable"):
            ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
        assert list(species.iterdir()) == [readme]
    finally:
        readme.chmod(0o600)


def test_regeneration_updates_observed_availability(tmp_path: Path) -> None:
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert "| missing |" in _readme(tmp_path)
    release = tmp_path / "aadr/v99.1"
    release.mkdir(parents=True)
    (release / "release_manifest.json").write_text(
        json.dumps({"source": "AADR", "requested_version": "v99.1"})
    )
    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")
    assert "| readable; release label matches |" in _readme(tmp_path)


@pytest.mark.parametrize("edited", [False, True])
def test_exact_retained_human_readme_has_an_explicit_compatibility_route(
    tmp_path: Path, edited: bool
) -> None:
    fixture = (
        Path(__file__).resolve().parents[4]
        / "fixtures/collection/human_evidence_readme.md"
    )
    body = fixture.read_text()
    if edited:
        body += "source custodian's note\n"
    species = tmp_path / "adna/species/homo_sapiens"
    species.mkdir(parents=True)
    readme = species / "README.md"
    readme.write_text(body)
    if edited:
        with pytest.raises(ValueError, match="unrecognized content or edits"):
            ensure_homo_sapiens_adna_layout(tmp_path, "v66")
        assert readme.read_text() == body
    else:
        ensure_homo_sapiens_adna_layout(tmp_path, "v66")
        assert "bijux-layout:human-source-view:sha256=" in readme.read_text()
        assert "| present |" not in readme.read_text()


def test_retained_older_release_does_not_supply_requested_release(
    tmp_path: Path,
) -> None:
    older = tmp_path / "aadr/v98"
    (older / "1240k").mkdir(parents=True)
    manifest = older / "release_manifest.json"
    annotation = older / "1240k/v98.1240K.aadr.PUB.anno"
    manifest.write_text(json.dumps({"source": "AADR", "requested_version": "v98"}))
    annotation.write_text("older release annotation\n")
    original = {path: path.read_bytes() for path in (manifest, annotation)}

    ensure_homo_sapiens_adna_layout(tmp_path, "v99.1")

    text = _readme(tmp_path)
    assert "| `raw/aadr` | source directory exists |" in text
    assert "| `raw/aadr/v99.1/release_manifest.json` | missing |" in text
    assert "| `raw/aadr/v99.1/1240k/v99.1.1240K.aadr.PUB.anno` | missing |" in text
    assert "| readable; release label matches |" not in text
    assert "| readable file; contents not validated |" not in text
    assert all(path.read_bytes() == content for path, content in original.items())
    assert not (tmp_path / "aadr/v99.1").exists()


def test_portable_reader_is_uninspected_across_different_checkout_contents(
    tmp_path: Path,
) -> None:
    repository = Path(__file__).resolve().parents[7]
    tracked = repository / "data/adna/species/homo_sapiens/README.md"
    portable = tracked.read_text()
    assert portable == render_homo_sapiens_readme("v66")
    assert "planned; not inspected" in portable
    assert "| readable; release label matches |" not in portable
    assert "| readable file; contents not validated |" not in portable

    absent, populated = tmp_path / "absent", tmp_path / "populated"
    release = populated / "aadr/v66"
    (release / "1240k").mkdir(parents=True)
    (release / "ho").mkdir()
    (release / "release_manifest.json").write_text(
        json.dumps({"source": "AADR", "requested_version": "v66"})
    )
    (release / "1240k/v66.1240K.aadr.PUB.anno").write_text("1240K header\n")
    (release / "ho/v66.HO.aadr.PUB.anno").write_text("HO header\n")
    for root in (absent, populated):
        view = root / "adna/species/homo_sapiens"
        view.mkdir(parents=True)
        (view / "README.md").write_text(portable)
        ensure_homo_sapiens_adna_layout(root, "v66")

    assert "| missing |" in _readme(absent)
    assert "| readable; release label matches |" not in _readme(absent)
    assert "| readable; release label matches |" in _readme(populated)
    assert _readme(populated).count("| readable file; contents not validated |") == 2
    assert tracked.read_text() == portable
