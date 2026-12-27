"""The publisher must bind its executing owners to the selected checkout."""

from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.temporal_pooling import (
    products,
    publication,
    synthetic,
)


def test_foreign_same_directory_owner_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    root = next(
        path
        for path in Path(__file__).resolve().parents
        if (path / "packages/bijux-pollenomics-lra/pyproject.toml").is_file()
    )
    publication._validate_owners(root)
    monkeypatch.setattr(
        products, "__file__", str(Path(products.__file__).with_name("synthetic.py"))
    )
    with pytest.raises(ValueError, match="owner differs"):
        publication._validate_owners(root)


def test_replaced_love_callable_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    root = next(
        path
        for path in Path(__file__).resolve().parents
        if (path / "packages/bijux-pollenomics-lra/pyproject.toml").is_file()
    )
    monkeypatch.setattr(synthetic, "run_love", lambda *args, **kwargs: None)
    with pytest.raises(ValueError, match="callable differs"):
        publication._validate_owners(root)


def test_changed_checked_owner_bytes_are_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(publication, "_owner_hashes", lambda root: {"owner": "changed"})
    with pytest.raises(ValueError, match="changed during review"):
        publication._require_unchanged_owners(Path("."), {"owner": "original"})
