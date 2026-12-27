"""LRA roots retain explicit non-alias and source ownership boundaries."""

from pathlib import Path

import pytest

from bijux_pollenomics.analysis.lra.ownership import canonical_root, roots_overlap


def test_relative_sibling_and_nested_roots(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    source = canonical_root(Path("source"))
    sibling = canonical_root(Path("other"))
    assert not roots_overlap(source, sibling)
    assert roots_overlap(source, source / "child")
    assert roots_overlap(source, source)


def test_aliases_and_dangling_links_refuse(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="noncanonical"):
        canonical_root(tmp_path / "uncreated" / ".." / "source")
    link = tmp_path / "dangling"
    link.symlink_to(tmp_path / "absent")
    with pytest.raises(ValueError, match="symlink"):
        canonical_root(link / "child")
