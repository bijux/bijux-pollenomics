"""Bounded-memory identities for retained paired regional draw arrays."""

from __future__ import annotations

import hashlib
import json
import math

import numpy as np

from bijux_pollenomics_lra.provenance.identity import sha256_object
from bijux_pollenomics_lra.provenance.typed_identity import (
    TYPED_IDENTITY_VERSION,
    typed_sha256_object,
)


def _json(value: object) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def paired_handoff_digests(
    values: np.ndarray, *, chunk_size: int = 16_384
) -> tuple[str, str]:
    """Match both existing identities while limiting float-array encoding memory.

    Unsupported representations retain the existing identity implementations
    and their refusal behavior. Chunking does not authenticate the source.
    """
    if chunk_size <= 0:
        raise ValueError("Digest chunk size must be positive")
    if (
        type(values) is not np.ndarray
        or values.dtype.kind != "f"
        or values.dtype.itemsize > 8
        or values.dtype.fields is not None
        or values.dtype.metadata is not None
    ):
        return sha256_object(values), typed_sha256_object(values)
    shape = _json(list(values.shape))
    canonical = hashlib.sha256()
    typed = hashlib.sha256()
    canonical.update(b'{"__type__":"ndarray","data":[')
    typed.update(
        b"["
        + _json(TYPED_IDENTITY_VERSION)
        + b',["ndarray",'
        + _json(values.dtype.name)
        + b","
        + shape
        + b",["
    )
    for start in range(0, values.size, chunk_size):
        if start:
            canonical.update(b",")
            typed.update(b",")
        chunk = values.flat[start : start + chunk_size].tolist()
        canonical_values = [
            "NaN"
            if math.isnan(v)
            else "Infinity"
            if v == math.inf
            else "-Infinity"
            if v == -math.inf
            else v
            for v in chunk
        ]
        typed_values = [["float", "nan" if math.isnan(v) else v.hex()] for v in chunk]
        canonical.update(_json(canonical_values)[1:-1])
        typed.update(_json(typed_values)[1:-1])
    canonical.update(
        b'],"dtype":' + _json(str(values.dtype)) + b',"shape":' + shape + b"}"
    )
    typed.update(b"]]]")
    return canonical.hexdigest(), typed.hexdigest()
