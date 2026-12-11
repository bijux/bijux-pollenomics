"""Streaming handoff digests preserve established scientific identities."""

import numpy as np
import pytest

from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.paired_handoff import paired_handoff_digests
from bijux_pollenomics_lra.provenance.typed_identity import typed_sha256_object


@pytest.mark.parametrize("dtype", ["float16", "float32", "float64", ">f8"])
@pytest.mark.parametrize("layout", ["c", "f", "slice", "empty"])
def test_streamed_digests_match_existing_canonical_formats(
    dtype: str, layout: str
) -> None:
    values = np.array(
        [[0.0, -0.0, np.inf, -np.inf], [np.nan, 1.0, -3.25, 1e-30]], dtype=dtype
    )
    if layout == "f":
        values = np.asfortranarray(values)
    elif layout == "slice":
        values = values[:, ::2]
    elif layout == "empty":
        values = values[:0, :]
    actual = paired_handoff_digests(values, chunk_size=3)
    assert actual == (sha256_object(values), typed_sha256_object(values))


def test_large_stream_and_extreme_values_match_legacy_digests() -> None:
    rng = np.random.default_rng(984)
    values = rng.standard_normal((201, 205))
    values[0, :8] = [
        np.nextafter(0.0, 1.0),
        np.nextafter(0.0, -1.0),
        np.finfo(float).max,
        -np.finfo(float).max,
        0.0,
        -0.0,
        np.nan,
        np.inf,
    ]
    assert paired_handoff_digests(values) == (
        sha256_object(values),
        typed_sha256_object(values),
    )


@pytest.mark.parametrize(
    "values", [np.array(1.0), np.array([0.1, 0.2]), np.ones((2, 3, 4))]
)
def test_streamed_shape_encoding_matches_existing(values: np.ndarray) -> None:
    assert paired_handoff_digests(values, chunk_size=2) == (
        sha256_object(values),
        typed_sha256_object(values),
    )


def test_unsupported_dtype_preserves_typed_identity_refusal() -> None:
    from bijux_pollenomics_lra.provenance.typed_identity import TypedIdentityError

    values = np.array([[1.0]], dtype=np.dtype("f8", metadata={"unit": "fraction"}))
    with pytest.raises(TypedIdentityError):
        typed_sha256_object(values)
    with pytest.raises(TypedIdentityError):
        paired_handoff_digests(values)
