"""Live source publication must not turn absent chronology populations into zero."""

from __future__ import annotations

from pathlib import Path

import pytest

from bijux_pollenomics.collection.sources.neotoma import collection
from bijux_pollenomics.collection.sources.neotoma.site_inventory.source_projection import (
    require_download_chronology_populations,
)

from .native_products import collect


@pytest.mark.parametrize(
    "site",
    [
        {"collectionunit": {}},
        {"collectionunit": {"chronologies": None}, "chronologies": None},
        {"collectionunit": {"chronologies": "unknown"}},
        {"collectionunit": {"chronologies": "unknown"}, "chronologies": []},
        {"collectionunit": {"chronologies": [{"chronologyid": 1}, None]}},
    ],
)
def test_unknown_or_malformed_populations_are_refused(site: dict[str, object]) -> None:
    with pytest.raises(ValueError, match="chronology population"):
        require_download_chronology_populations([{"site": site}])


@pytest.mark.parametrize(
    "site",
    [
        {"collectionunit": {"chronologies": []}},
        {"collectionunit": {"chronologies": []}, "chronologies": "unused"},
        {"collectionunit": {"chronologies": [{"chronology": {"chronologyid": None}}]}},
        {"collectionunit": {}, "chronologies": []},
        {
            "collectionunit": {"chronologies": None},
            "chronologies": [{"chronologyid": 1}],
        },
    ],
)
def test_explicit_arrays_and_existing_fallback_are_accepted(
    site: dict[str, object],
) -> None:
    require_download_chronology_populations([{"site": site}])


def test_missing_chronologies_cannot_publish_or_touch_sentinel(
    tmp_path: Path, source: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = tmp_path / "prior-evidence.txt"
    sentinel.write_text("prior source evidence")
    monkeypatch.setattr(
        collection,
        "fetch_neotoma_dataset_download_rows",
        lambda _: [{"site": {"dataset": {"datasetid": 201}, "collectionunit": {}}}],
    )
    final = tmp_path / "neotoma"
    with pytest.raises(ValueError, match="chronology population"):
        collect(final)
    assert source == ["inventory"]
    assert sentinel.read_text() == "prior source evidence"
    assert not final.exists()
    assert not (
        tmp_path / ".neotoma.staging/raw/neotoma_pollen_dataset_inventory.json"
    ).exists()
