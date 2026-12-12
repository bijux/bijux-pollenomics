"""Extended numeric values retain terminating, non-narrowed identity."""

from __future__ import annotations

import json
import os
import platform
import sys
from typing import Any

import numpy as np
import pytest

from bijux_pollenomics_lra.models.configuration import RevealsConfig
from bijux_pollenomics_lra.provenance.identity import canonical_json, sha256_object
from bijux_pollenomics_lra.resources.examples import load_love_example
from bijux_pollenomics_lra.workflows.regional import run_reveals


def test_legacy_float64_identities_remain_unchanged() -> None:
    assert sha256_object(np.float64(1.25)) == (
        "004a9e0878ff83e6b91f50d50dad439d2065c6cbb0d20f1f328b2fd75e085d6a"
    )
    assert sha256_object(np.array([1.25, -0.0], dtype=np.float64)) == (
        "c334c87c7213538416e698e256d0be2a0e5c2461152d26d19cf650fee3f866a1"
    )


@pytest.mark.parametrize("text", ["10", "-0", "0", "inf", "-inf", "nan"])
def test_longdouble_scalar_encoding_terminates_and_round_trips(text: str) -> None:
    value = np.longdouble(text)
    if not isinstance(value.item(), np.generic):
        pytest.skip("host converts longdouble to a native Python scalar")
    encoded: Any = json.loads(canonical_json(value))
    assert canonical_json(value) == canonical_json(value)
    assert encoded["__type__"] == "numpy-extended-float"
    assert encoded["dtype"] == value.dtype.str
    restored = np.longdouble(encoded["value"])
    if np.isnan(value):
        assert np.isnan(restored)
    else:
        assert restored == value
        assert np.signbit(restored) == np.signbit(value)
    assert sha256_object(np.array([value], dtype=np.longdouble)) == sha256_object(
        np.array([value], dtype=np.longdouble)
    )


def test_longdouble_neighbours_and_finite_extremes_round_trip() -> None:
    if not isinstance(np.longdouble(1).item(), np.generic):
        pytest.skip("host converts longdouble to a native Python scalar")
    one = np.longdouble(1)
    neighbour = np.nextafter(one, np.longdouble(2), dtype=np.longdouble)
    smallest = np.nextafter(np.longdouble(0), one, dtype=np.longdouble)
    for value in (
        one,
        neighbour,
        smallest,
        np.longdouble(np.finfo(np.longdouble).tiny),
        np.longdouble(np.finfo(np.longdouble).max),
    ):
        with np.errstate(over="ignore"):
            restored = np.longdouble(json.loads(canonical_json(value))["value"])
        assert restored == value
    assert one != neighbour
    assert sha256_object(one) != sha256_object(neighbour)


def test_neighbouring_extended_values_have_distinct_lossless_identities() -> None:
    if np.finfo(np.longdouble).eps >= np.finfo(np.float64).eps:
        pytest.skip("host longdouble has no extra precision beyond binary64")
    first = np.longdouble(1)
    second = np.nextafter(first, np.longdouble(2), dtype=np.longdouble)
    assert first != second and float(first) == float(second)
    assert np.longdouble(json.loads(canonical_json(first))["value"]) == first
    assert np.longdouble(json.loads(canonical_json(second))["value"]) == second
    assert sha256_object(first) != sha256_object(second)
    assert sha256_object(np.array([first])) != sha256_object(np.array([second]))


def test_hosted_linux_wide_longdouble_identity(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Require the hosted consumer gate to exercise genuinely wider values."""
    if os.environ.get("BIJUX_LRA_REQUIRE_HOSTED_WIDE") != "1":
        return
    with capsys.disabled():
        print(
            f"extended identity platform={sys.platform} machine={platform.machine()} "
            f"python={platform.python_version()} numpy={np.__version__} "
            f"longdouble_nmant={np.finfo(np.longdouble).nmant} "
            f"float64_nmant={np.finfo(np.float64).nmant}",
            flush=True,
        )
    assert sys.platform == "linux" and platform.machine() == "x86_64"
    assert np.finfo(np.longdouble).nmant > np.finfo(np.float64).nmant
    first = np.longdouble(1)
    second = np.nextafter(first, np.longdouble(2), dtype=np.longdouble)
    assert first != second and float(first) == float(second)
    assert isinstance(first.item(), np.generic)
    for value in (first, second):
        assert np.longdouble(json.loads(canonical_json(value))["value"]) == value
    assert sha256_object(first) != sha256_object(second)
    assert sha256_object(np.array([first])) != sha256_object(np.array([second]))


def test_unhandled_recursive_complex_scalar_is_refused() -> None:
    value = np.clongdouble(1 + 2j)
    if not isinstance(value.item(), np.generic):
        pytest.skip("host converts this scalar without NumPy recursion")
    with pytest.raises(TypeError, match="NumPy scalar"):
        canonical_json(value)


def test_extended_special_values_have_distinct_numeric_identities() -> None:
    if not isinstance(np.longdouble(1).item(), np.generic):
        pytest.skip("host converts longdouble to a native Python scalar")
    values = [np.longdouble(text) for text in ("0", "-0", "inf", "-inf", "nan")]
    assert len({sha256_object(value) for value in values}) == len(values)
    assert sha256_object(values[-1]) != sha256_object("nan")


@pytest.mark.parametrize("ownership", ["borrowed", "snapshot"])
@pytest.mark.parametrize("draw_kind", ["ppe_draws", "pollen_draws"])
def test_reveals_manifest_accepts_represented_longdouble_draws(
    ownership: str, draw_kind: str
) -> None:
    _, pollen, inputs, _ = load_love_example()
    draws = np.full((1, 1, pollen.shape[1] - 1), 10, dtype=np.longdouble)
    config = RevealsConfig("lake", 300, iterations=1, stochastic=False)
    draw_options: dict[str, Any] = {draw_kind: draws}
    result = run_reveals(
        pollen, inputs["ppes"], config, input_ownership=ownership, **draw_options
    )
    assert result.manifest.inputs[draw_kind] == sha256_object(draws)
    assert result.table.shape[0] == 1
    typed = result.manifest.parameters["typed_input_identity"]
    if isinstance(np.longdouble(10).item(), np.generic):
        assert typed["refusals"][draw_kind]
    else:
        assert typed["digests"][draw_kind]
