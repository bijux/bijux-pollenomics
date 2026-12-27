"""Reuse requires complete bytes, live source evidence and exact implementation."""

from __future__ import annotations

from contextlib import ExitStack
import copy
import os
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from bijux_pollenomics.analysis.lra.engine.discovery import (
    OPTIMIZED_RING_TAXON_CAPABILITY,
)
from bijux_pollenomics.analysis.lra.engine.errors import LRARefusal
from bijux_pollenomics.analysis.lra.execution import cache
from bijux_pollenomics.analysis.lra.outputs.publication import LRAProduct
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

from ..outputs.test_publication import Result, binding
from ..support import request_fixture


def test_revised_cache_request_selects_optional_engine(tmp_path: Path) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source, "love")
    payload["method_profile"] = "ring-taxon-preserving"
    payload["configuration"]["love"].update(
        method="optimized", optimized_profile="ring-taxon-preserving"
    )
    payload["rings"].append(
        {
            **payload["rings"][0],
            "inner_m": 200,
            "outer_m": 400,
            "mean_m": 300,
        }
    )
    with (
        patch.object(cache, "load_engine", return_value=engine) as loader,
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", return_value=Result()),
        patch.object(
            cache,
            "publish_result",
            return_value=LRAProduct(tmp_path / "selected", "0" * 64, "1" * 64),
        ),
    ):
        cache.run_lra_cached(payload, input_root=source, cache_root=tmp_path / "cache")
    loader.assert_called_once_with(required_capability=OPTIMIZED_RING_TAXON_CAPABILITY)


def test_warm_cache_skips_computation_and_parameter_changes_do_not(
    tmp_path: Path,
) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", return_value=Result()) as reconstruct,
    ):
        first = cache.run_lra_cached(
            payload, input_root=source, cache_root=tmp_path / "cache"
        )
        warm = cache.run_lra_cached(
            payload, input_root=source, cache_root=tmp_path / "cache"
        )
        assert not first.cache_hit and warm.cache_hit
        assert first.product == warm.product
        assert reconstruct.call_count == 1
        changed = copy.deepcopy(payload)
        changed["parameters"][0]["ppe"] = 5
        other = cache.run_lra_cached(
            changed, input_root=source, cache_root=tmp_path / "cache"
        )
        assert other.cache_key != first.cache_key and not other.cache_hit
        assert reconstruct.call_count == 2


def test_verified_warm_hit_does_not_create_a_cache_lock(tmp_path: Path) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    root = tmp_path / "cache"
    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", return_value=Result()) as reconstruct,
    ):
        first = cache.run_lra_cached(payload, input_root=source, cache_root=root)
        # Model an existing product created before persistent reservations.
        (root / f".{first.cache_key}.cache.lock").unlink()
        original_open = os.open

        def refuse_lock(path: Any, *args: Any, **kwargs: Any) -> int:
            if os.fsdecode(path).endswith(".cache.lock") and args[0] & os.O_CREAT:
                raise AssertionError("A warm hit attempted to create a cache lock")
            return original_open(path, *args, **kwargs)

        with patch.object(os, "open", side_effect=refuse_lock):
            warm = cache.run_lra_cached(payload, input_root=source, cache_root=root)
        assert warm.cache_hit
        assert warm.product == first.product
        assert reconstruct.call_count == 1


def test_warm_hit_refuses_lock_appearing_during_verification(tmp_path: Path) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    root = tmp_path / "cache"
    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", return_value=Result()) as reconstruct,
    ):
        first = cache.run_lra_cached(payload, input_root=source, cache_root=root)
        lock = root / f".{first.cache_key}.cache.lock"
        lock.unlink()
        original_read = read_lra_product

        def acquire_after_read(path: Path) -> Any:
            verified = original_read(path)
            lock.write_text("another owner")
            return verified

        with (
            patch.object(cache, "read_lra_product", side_effect=acquire_after_read),
            pytest.raises(LRARefusal) as error,
        ):
            cache.run_lra_cached(payload, input_root=source, cache_root=root)
        assert error.value.reason_code == "lra_cache_busy"
        assert lock.read_text() == "another owner"
        assert reconstruct.call_count == 1


@pytest.mark.parametrize("change", ["source", "code", "runtime", "corrupt", "busy"])
def test_cache_invalidation_and_refusals(tmp_path: Path, change: str) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    root = tmp_path / "cache"
    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", return_value=Result()) as reconstruct,
        ExitStack() as stack,
    ):
        first = cache.run_lra_cached(payload, input_root=source, cache_root=root)
        if change == "source":
            (source / "raw_snapshot.txt").write_text("changed source")
        elif change == "code":
            (tmp_path / "installed/api.py").write_text("changed code")
        elif change == "runtime":
            stack.enter_context(patch.dict("os.environ", {"OMP_NUM_THREADS": "3"}))
        elif change == "corrupt":
            (first.product.directory / "numerical/reconstruction.csv").write_text(
                "corrupt"
            )
        else:
            (root / f".{first.cache_key}.cache.lock").write_text("active owner")
        if change in {"code", "runtime"}:
            second = cache.run_lra_cached(payload, input_root=source, cache_root=root)
            assert second.cache_key != first.cache_key and not second.cache_hit
            assert reconstruct.call_count == 2
        else:
            with pytest.raises(LRARefusal) as error:
                cache.run_lra_cached(payload, input_root=source, cache_root=root)
            assert (
                error.value.reason_code
                == {
                    "source": "evidence_digest_mismatch",
                    "corrupt": "invalid_lra_product",
                    "busy": "lra_cache_busy",
                }[change]
            )
            assert reconstruct.call_count == 1


def test_failed_calculation_leaves_no_hit_and_can_retry(tmp_path: Path) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    root = tmp_path / "cache"
    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(
            cache,
            "reconstruct",
            side_effect=[LRARefusal("no_solution", "failed"), Result()],
        ),
    ):
        with pytest.raises(LRARefusal, match="failed"):
            cache.run_lra_cached(payload, input_root=source, cache_root=root)
        markers = list(root.glob(".*.cache.lock"))
        assert len(markers) == 1
        marker_identity = markers[0].stat().st_ino
        recovered = cache.run_lra_cached(payload, input_root=source, cache_root=root)
        assert not recovered.cache_hit
        assert markers[0].stat().st_ino == marker_identity


def test_source_mutation_during_serialization_cannot_create_cache_hit(
    tmp_path: Path,
) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    root = tmp_path / "cache"

    def mutate() -> None:
        (source / "raw_snapshot.txt").write_text("changed while serializing")

    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", return_value=Result(mutate)),
        pytest.raises(LRARefusal) as error,
    ):
        cache.run_lra_cached(payload, input_root=source, cache_root=root)
    assert error.value.reason_code == "evidence_digest_mismatch"
    assert not [path for path in root.iterdir() if not path.name.startswith(".")]
    assert list(root.glob(".*.pending-*"))


def test_replaced_reservation_preserves_other_owner(tmp_path: Path) -> None:
    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    root = tmp_path / "cache"

    def replace_lock(*args: object) -> Result:
        del args
        locks = list(root.glob(".*.cache.lock"))
        assert len(locks) == 1
        locks[0].unlink()
        locks[0].write_text("other owner")
        return Result()

    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "reconstruct", side_effect=replace_lock),
        pytest.raises(LRARefusal) as error,
    ):
        cache.run_lra_cached(payload, input_root=source, cache_root=root)
    assert error.value.reason_code == "lra_cache_lock_changed"
    locks = list(root.glob(".*.cache.lock"))
    assert len(locks) == 1
    assert locks[0].read_text() == "other owner"
    assert not [path for path in root.iterdir() if not path.name.startswith(".")]


def test_moved_source_is_not_used_as_cache_parent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from bijux_pollenomics.core.filesystem import DirectoryAnchor

    engine = binding(tmp_path)
    source = tmp_path / "input"
    source.mkdir()
    payload = request_fixture(source)
    original_bytes = (source / "raw_snapshot.txt").read_bytes()
    moved = tmp_path / "moved-input"
    target = moved / "cache"

    def anchor(path: Path, **kwargs: Any) -> DirectoryAnchor:
        if path == target:
            source.rename(moved)
        return DirectoryAnchor(path, **kwargs)

    with (
        patch.object(cache, "load_engine", return_value=engine),
        patch.object(cache, "validate_engine_configuration"),
        patch.object(cache, "DirectoryAnchor", side_effect=anchor),
        pytest.raises((ValueError, OSError)),
    ):
        cache.run_lra_cached(payload, input_root=source, cache_root=target)
    assert (moved / "raw_snapshot.txt").read_bytes() == original_bytes
    assert not target.exists()
