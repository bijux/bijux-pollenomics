"""Replay qualified retained panel owners when their external source is selected."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity.qualified import (
    inspect_qualified_source,
)

ROOT = next(
    path for path in Path(__file__).resolve().parents if (path / "formal").is_dir()
)


def test_qualified_retained_accounts_and_checker() -> None:
    source = os.environ.get("BIJUX_SHARED_PANEL_SOURCE_ROOT")
    checker = os.environ.get("BIJUX_LRA_SHARED_PRODUCTIVITY_CHECKER")
    if not source or not checker:
        pytest.skip("qualified panel sources and compiled checker not supplied")
    result = inspect_qualified_source(ROOT, Path(source), Path(checker))
    assert set(result.panels) == {"Poaceae", "Ulmus"}
    assert all(len(panel["all"].identities) == 45 for panel in result.panels.values())
    assert set(result.weighted_panels) == set(result.panels)
    for taxon in result.panels:
        for grid, saved in result.panels[taxon].items():
            weighted = result.weighted_panels[taxon][grid]
            allowance = result.uniform_allowance[taxon][grid]
            assert saved.identities == weighted.identities
            assert allowance >= 0
            assert weighted.lower <= saved.upper + allowance
            assert saved.lower <= weighted.upper + allowance
    assert len(result.identities) >= 48


def test_qualified_account_refuses_wrong_loaded_consumer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity import (
        qualified,
    )

    source = os.environ.get("BIJUX_SHARED_PANEL_SOURCE_ROOT")
    checker = os.environ.get("BIJUX_LRA_SHARED_PRODUCTIVITY_CHECKER")
    if not source or not checker:
        pytest.skip("qualified panel sources and compiled checker not supplied")
    monkeypatch.setattr(qualified, "products", lambda *_args: {})
    with pytest.raises(ValueError, match="another checkout"):
        qualified.inspect_qualified_source(ROOT, Path(source), Path(checker))


def test_weighted_source_uniform_allowance_at_multiple_multipliers() -> None:
    from fractions import Fraction

    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity import (
        qualified,
    )
    from bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity import (
        source as retained,
    )

    source = os.environ.get("BIJUX_SHARED_PANEL_SOURCE_ROOT")
    if not source:
        pytest.skip("qualified panel sources not supplied")
    _, weighted, allowances = qualified._verify(ROOT, Path(source))
    snapshots = retained._read(ROOT)
    archive = retained._archive(snapshots[retained.ARCHIVE])
    for taxon in weighted:
        saved = {
            row.identity: row for row in retained._panel(snapshots, taxon, archive)
        }
        for row in weighted[taxon]:
            for multiplier in (Fraction(1, 100), Fraction(1), Fraction(100)):

                def response(q: Fraction, a: Fraction) -> Fraction:
                    return q / (q + a * (1 - q))

                assert (
                    abs(
                        response(row.cover, multiplier)
                        - response(saved[row.identity].cover, multiplier)
                    )
                    <= allowances[taxon][row.identity]
                )
