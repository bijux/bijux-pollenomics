"""Typed identities for computation-owned numerical result content.

This encoding is deliberately separate from the historical input identity.
It rejects unknown objects rather than relying on their string representations.
"""

from __future__ import annotations

from contextlib import suppress
import hashlib
import struct
from typing import Any, cast

import numpy as np
import pandas as pd

CONTENT_IDENTITY_VERSION = "lra-typed-content-sha256-v1"


class UnsupportedContentIdentity(TypeError):
    """A result cannot be represented by this typed identity version."""


def content_sha256(value: object) -> str:
    """Hash a typed, ordered tree without coercing labels or nonfinite values."""
    digest = hashlib.sha256()
    digest.update(CONTENT_IDENTITY_VERSION.encode("ascii") + b"\0")
    active: set[int] = set()

    def part(tag: bytes, data: bytes = b"") -> None:
        digest.update(tag)
        digest.update(len(data).to_bytes(8, "big"))
        digest.update(data)

    def immutable_cell(item: Any) -> bool:
        if item is None or type(item) in (bool, int, float, str):
            return True
        if isinstance(item, np.generic):
            return type(item) is item.dtype.type and item.dtype.kind in "biufSU"
        if type(item) is tuple:
            return all(immutable_cell(part) for part in item)
        return False

    def encode(item: Any) -> None:
        if item is None:
            part(b"n")
        elif type(item) is bool:
            part(b"b", b"1" if item else b"0")
        elif type(item) is int:
            part(b"i", str(item).encode("ascii"))
        elif type(item) is float:
            part(b"f", struct.pack(">d", item))
        elif type(item) is str:
            part(b"s", item.encode("utf-8"))
        elif isinstance(item, np.generic):
            if type(item) is not item.dtype.type or item.dtype.kind not in "biufSU":
                raise UnsupportedContentIdentity(
                    "Unsupported NumPy scalar in result identity"
                )
            part(b"g", item.dtype.str.encode("ascii"))
            part(b"v", item.tobytes())
        elif type(item) is np.ndarray:
            if item.dtype.kind not in "biufSUO":
                raise UnsupportedContentIdentity(
                    "Unsupported array dtype in result identity"
                )
            part(b"a", item.dtype.str.encode("ascii"))
            encode(tuple(item.shape))
            if item.dtype.kind == "O":
                if id(item) in active:
                    raise UnsupportedContentIdentity("Cyclic result identity")
                active.add(id(item))
                for element in item.flat:
                    if id(element) in active:
                        raise UnsupportedContentIdentity("Cyclic result identity")
                    if not immutable_cell(element):
                        raise UnsupportedContentIdentity(
                            "Mutable object cells cannot be safely snapshotted"
                        )
                    encode(element)
                active.remove(id(item))
            elif item.size == 0:
                part(b"v")
            else:
                raw = memoryview(cast(Any, np.ascontiguousarray(item))).cast("B")
                digest.update(b"v")
                digest.update(len(raw).to_bytes(8, "big"))
                digest.update(raw)
        elif isinstance(item, pd.DataFrame):
            if type(item) is not pd.DataFrame:
                raise UnsupportedContentIdentity(
                    "Unsupported DataFrame subclass in result identity"
                )
            if id(item) in active:
                raise UnsupportedContentIdentity("Cyclic result identity")
            active.add(id(item))
            part(b"D")
            encode(item.index)
            encode(item.columns)
            for position in range(item.shape[1]):
                encode(item.iloc[:, position])
            active.remove(id(item))
        elif isinstance(item, pd.Series):
            if type(item) is not pd.Series or not isinstance(
                item.dtype, (np.dtype, pd.StringDtype)
            ):
                raise UnsupportedContentIdentity(
                    "Unsupported Series in result identity"
                )
            if id(item) in active:
                raise UnsupportedContentIdentity("Cyclic result identity")
            active.add(id(item))
            part(b"S", str(item.dtype).encode("utf-8"))
            encode(item.name)
            encode(item.index)
            encode(item.to_numpy(copy=True))
            active.remove(id(item))
        elif isinstance(item, pd.Index):
            if type(item) not in (pd.Index, pd.RangeIndex, pd.MultiIndex):
                raise UnsupportedContentIdentity(
                    "Unsupported index class in result identity"
                )
            if not isinstance(item.dtype, (np.dtype, pd.StringDtype)):
                raise UnsupportedContentIdentity(
                    "Unsupported index dtype in result identity"
                )
            part(b"I", type(item).__name__.encode("ascii"))
            part(b"d", str(item.dtype).encode("utf-8"))
            encode(tuple(item.names))
            labels = tuple(item.tolist())
            if not all(immutable_cell(label) for label in labels):
                raise UnsupportedContentIdentity(
                    "Mutable index labels cannot be safely snapshotted"
                )
            encode(labels)
        elif type(item) in (list, tuple):
            marker = id(item)
            if marker in active:
                raise UnsupportedContentIdentity("Cyclic result identity")
            active.add(marker)
            part(b"l" if type(item) is list else b"t", len(item).to_bytes(8, "big"))
            for child in item:
                encode(child)
            active.remove(marker)
        elif type(item) is dict:
            marker = id(item)
            if marker in active:
                raise UnsupportedContentIdentity("Cyclic result identity")
            active.add(marker)
            part(b"m", len(item).to_bytes(8, "big"))
            for key, child in item.items():
                encode(key)
                encode(child)
            active.remove(marker)
        else:
            raise UnsupportedContentIdentity(
                f"Unsupported result identity type: {type(item).__name__}"
            )

    encode(value)
    return digest.hexdigest()


def multisite_content_sha256(result: Any) -> str:
    """Bind every emitted multisite result field and its complete manifest."""
    return content_sha256(
        {
            "kind": "multisite-reveals",
            "manifest": result.manifest.as_dict(),
            "cover": result.cover,
            "standard_error": result.standard_error,
            "site_cover": result.site_cover,
            "site_standard_error": result.site_standard_error,
            "site_count": result.site_count,
            "availability": result.availability,
            "deposition": result.deposition,
            "bootstrap_indices": result.bootstrap_indices,
            "regional_cover_draws": result.regional_cover_draws,
            "site_ids": result.site_ids,
            "bin_ids": result.bin_ids,
            "bin_bounds_bp": result.bin_bounds_bp,
            "taxon_ids": result.taxon_ids,
            "diagnostics": result.diagnostics,
            "regional_parameter_sha256": result.regional_parameter_sha256,
        }
    )


def seal_multisite_result(result: Any) -> Any:
    """Record the producer's content identity before exposing mutable tables."""
    if result._content_identity is not None:
        raise ValueError("Multisite computation content was already sealed")
    result._content_identity = multisite_content_sha256(result)
    return result


def reveals_content_sha256(result: Any) -> str:
    """Bind the entire standalone REVEALS output to its scientific manifest."""
    return content_sha256(
        {
            "kind": "reveals",
            "manifest": result.manifest.scientific_identity(),
            "table": result.table,
            "deposition": result.deposition,
            "samples": result.samples,
        }
    )


def seal_reveals_result(result: Any) -> Any:
    """Record the output identity once before handing a result to the caller."""
    if result._content_identity is not None:
        raise ValueError("REVEALS computation content was already sealed")
    with suppress(UnsupportedContentIdentity):
        result._content_identity = reveals_content_sha256(result)
    return result


def love_content_sha256(result: Any) -> str:
    """Bind all LOVE output surfaces and their scientific manifest."""
    return content_sha256(
        {
            "kind": "love",
            "manifest": result.manifest.scientific_identity(),
            "method": result.method,
            "cover": result.cover,
            "pollen_percentages": result.pollen_percentages,
            "outlier": result.outlier,
            "outlier_quantile": result.outlier_quantile,
            "objective_values": result.objective_values,
            "diagnostics": [diagnostic.as_dict() for diagnostic in result.diagnostics],
            "samples": result.samples,
            "auxiliary": result.auxiliary,
        }
    )


def seal_love_result(result: Any) -> Any:
    if result._content_identity is not None:
        raise ValueError("LOVE computation content was already sealed")
    with suppress(UnsupportedContentIdentity):
        result._content_identity = love_content_sha256(result)
    return result


def lra_content_sha256(result: Any) -> str:
    return content_sha256(
        {
            "kind": "lra",
            "manifest": result.manifest.scientific_identity(),
            "regional": result.regional._content_identity,
            "local": result.local._content_identity,
        }
    )


def series_content_sha256(result: Any) -> str:
    return content_sha256(
        {
            "kind": "lra-series",
            "manifest": result.manifest.scientific_identity(),
            "runs": [(key, run._content_identity) for key, run in result.runs.items()],
        }
    )


def seal_lra_result(result: Any) -> Any:
    if result._content_identity is not None:
        raise ValueError("LRA computation content was already sealed")
    if (
        result.regional._content_identity is None
        or result.local._content_identity is None
    ):
        return result
    with suppress(UnsupportedContentIdentity):
        result._content_identity = lra_content_sha256(result)
    return result


def seal_series_result(result: Any) -> Any:
    if result._content_identity is not None:
        raise ValueError("LRA series computation content was already sealed")
    if any(run._content_identity is None for run in result.runs.values()):
        return result
    with suppress(UnsupportedContentIdentity):
        result._content_identity = series_content_sha256(result)
    return result
