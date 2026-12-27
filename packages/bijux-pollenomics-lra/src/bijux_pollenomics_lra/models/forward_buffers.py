"""Independent immutable binary64 buffers for forward-model evidence."""

from __future__ import annotations

from dataclasses import fields
from typing import Any, ClassVar, cast

import numpy as np


class ImmutableBufferViews:
    """Expose fresh array views, keeping stored bytes and shape immutable."""

    __slots__ = ("_buffers_sealed",)
    _buffer_fields: ClassVar[frozenset[str]] = frozenset()

    def __getattribute__(self, name: str) -> object:
        value = object.__getattribute__(self, name)
        if name in object.__getattribute__(self, "_buffer_fields"):
            try:
                sealed = object.__getattribute__(self, "_buffers_sealed")
            except AttributeError:
                sealed = False
            if sealed:
                data, shape = value
                return np.frombuffer(data, dtype=float).reshape(shape)
        return value

    def __reduce__(self) -> tuple[type, tuple[Any, ...]]:
        """Revalidate and reseal buffers after copying or pickle round trips."""
        return type(self), tuple(
            getattr(self, field.name) for field in fields(cast(Any, self)) if field.init
        )


def immutable_float_storage(values: np.ndarray) -> tuple[bytes, tuple[int, ...]]:
    """Snapshot a float array, reusing an exactly matching immutable backing."""
    array = np.asarray(values, dtype=float)
    owner: object = array
    while isinstance(owner, np.ndarray) and owner.base is not None:
        owner = owner.base
    if type(owner) is bytes and array.flags.c_contiguous and len(owner) == array.nbytes:
        return owner, array.shape
    return array.tobytes(order="C"), array.shape
