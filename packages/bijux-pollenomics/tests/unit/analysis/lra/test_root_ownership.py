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


def test_batch_refuses_source_overlap_before_attempt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.batches.execution import run_lra_batch
    from bijux_pollenomics.analysis.lra.batches.models import (
        LRABatchItem,
        LRABatchLimits,
    )
    from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal

    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        monkeypatch.setenv(name, "1")
    source = tmp_path / "source"
    source.mkdir()
    sentinel = source / "evidence"
    sentinel.write_bytes(b"source")
    with pytest.raises(LRARefusal, match="overlap"):
        run_lra_batch(
            [LRABatchItem("item", {})],
            input_root=source,
            cache_root=tmp_path / "cache",
            report_root=source / "attempt",
            limits=LRABatchLimits(max_workers=1),
            cancel_requested=lambda: True,
        )
    assert sentinel.read_bytes() == b"source"
    assert not (source / "attempt").exists()


def test_cache_refuses_overlap_before_reservation(tmp_path: Path) -> None:
    from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
    from bijux_pollenomics.analysis.lra.execution.cache import run_lra_cached

    source = tmp_path / "source"
    source.mkdir()
    lock = source / ".another.cache.lock"
    lock.write_bytes(b"other owner")
    with pytest.raises(LRARefusal, match="overlap"):
        run_lra_cached({}, input_root=source, cache_root=source)
    assert lock.read_bytes() == b"other owner"
    assert list(source.iterdir()) == [lock]


def test_batch_allows_nested_report_in_independent_cache(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.analysis.lra.batches.execution import run_lra_batch
    from bijux_pollenomics.analysis.lra.batches.models import (
        LRABatchItem,
        LRABatchLimits,
    )

    for name in (
        "OMP_NUM_THREADS",
        "OPENBLAS_NUM_THREADS",
        "MKL_NUM_THREADS",
        "NUMEXPR_NUM_THREADS",
        "VECLIB_MAXIMUM_THREADS",
    ):
        monkeypatch.setenv(name, "1")
    source = tmp_path / "source"
    source.mkdir()
    cache = tmp_path / "cache"
    report = cache / "reports" / "attempt"
    result = run_lra_batch(
        [LRABatchItem("item", {})],
        input_root=source,
        cache_root=cache,
        report_root=report,
        limits=LRABatchLimits(max_workers=1),
        cancel_requested=lambda: True,
    )
    assert result.items[0].item_status == "not_run"
    assert (report / "receipt.json").is_file()
