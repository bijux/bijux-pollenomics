"""Result writers must not associate files from different executions."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest

from bijux_pollenomics_lra.models.configuration import (
    LoveConfig,
    LRAConfig,
    RevealsConfig,
)
from bijux_pollenomics_lra.models.results import (
    LoveResult,
    LRAResult,
    LRASeriesResult,
    RevealsResult,
)
from bijux_pollenomics_lra.outputs import serialization
from bijux_pollenomics_lra.outputs.serialization import _snapshot_reveals_for_write
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.paired import run_lra


@pytest.fixture(scope="module")
def paired_result() -> LRAResult:
    local, regional, data, rings = load_love_example()
    config = LRAConfig(
        RevealsConfig("lake", 300, iterations=3, stochastic=False),
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=3,
            stochastic=False,
            analytical_cover_policy="source-raw",
            retain_samples=True,
        ),
        seed=42,
    )
    return run_lra(local, regional, data["ppes"], rings, config)


def snapshot(directory: Path) -> dict[str, bytes]:
    return {
        p.relative_to(directory).as_posix(): p.read_bytes()
        for p in directory.rglob("*")
        if p.is_file()
    }


def result_for(
    kind: str, paired: LRAResult
) -> RevealsResult | LoveResult | LRAResult | LRASeriesResult:
    if kind == "reveals":
        return paired.regional
    if kind == "love":
        return paired.local
    if kind == "paired":
        return paired
    return LRASeriesResult({"1": paired}, paired.manifest)


@pytest.mark.parametrize("kind", ["reveals", "love", "paired", "series"])
def test_existing_bundle_is_preserved_before_new_run(
    kind: str, paired_result: LRAResult, tmp_path: Path
) -> None:
    result = result_for(kind, paired_result)
    target = tmp_path / kind
    result.write(target, allow_unverified=isinstance(result, LRASeriesResult))
    sentinel = target / "prior-diagnostic.json"
    sentinel.write_text("prior result", encoding="utf-8")
    before = snapshot(target)
    second: RevealsResult | LoveResult | LRAResult | LRASeriesResult = result
    if isinstance(result, LoveResult):
        second = replace(result, samples={})
    elif isinstance(result, RevealsResult):
        second = replace(result, samples=None)
    with pytest.raises(FileExistsError, match="existing bundle"):
        second.write(target)
    assert snapshot(target) == before


@pytest.mark.parametrize("kind", ["reveals", "love", "paired", "series"])
def test_empty_destination_is_supported_and_symlink_refused(
    kind: str, paired_result: LRAResult, tmp_path: Path
) -> None:
    result = result_for(kind, paired_result)
    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    with pytest.raises(FileExistsError, match="existing bundle"):
        result.write(alias)
    assert not list(real.iterdir())
    result.write(real, allow_unverified=isinstance(result, LRASeriesResult))
    assert (real / "checksums.json").is_file()


def test_destination_created_during_snapshot_is_preserved(
    paired_result: LRAResult, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    destination = tmp_path / "competing"
    original = _snapshot_reveals_for_write

    def snapshot_then_create(
        result: RevealsResult, *, allow_unverified: bool
    ) -> tuple[RevealsResult, bool]:
        captured = original(result, allow_unverified=allow_unverified)
        destination.mkdir()
        (destination / "sentinel").write_text("other writer")
        return captured

    monkeypatch.setattr(
        serialization, "_snapshot_reveals_for_write", snapshot_then_create
    )
    with pytest.raises(FileExistsError, match="existing bundle"):
        paired_result.regional.write(destination)
    assert (destination / "sentinel").read_text() == "other writer"
    assert [path.name for path in destination.iterdir()] == ["sentinel"]


def test_retained_draws_cannot_be_misattributed_to_later_unretained_run(
    tmp_path: Path,
) -> None:
    from bijux_pollenomics_lra.workflows.local import run_love

    local, regional, data, rings = load_love_example()
    first = run_love(
        local,
        regional,
        data["ppes"],
        rings,
        LoveConfig(
            "analytical", "lake", 300, 12.9, 10, repeats=3, seed=17, retain_samples=True
        ),
    )
    second = run_love(
        local,
        regional,
        data["ppes"],
        rings,
        LoveConfig(
            "analytical",
            "lake",
            300,
            12.9,
            10,
            repeats=3,
            seed=19,
            retain_samples=False,
        ),
    )
    target = tmp_path / "love"
    first.write(target)
    assert (target / "monte_carlo_samples.npz").is_file()
    before = snapshot(target)
    assert not second.samples
    with pytest.raises(FileExistsError, match="existing bundle"):
        second.write(target)
    assert snapshot(target) == before
