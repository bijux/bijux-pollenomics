"""Metadata preflight preserves its existing container traversal semantics."""

from collections.abc import Iterator

import numpy as np
import pytest

from bijux_pollenomics_lra.models.errors import ValidationError
from bijux_pollenomics_lra.workflows.reveals_input_capture import (
    reject_capture_metadata,
)


def _tagged_array() -> np.ndarray:
    return np.array([1], dtype=np.dtype("i8", metadata={"unit": "mm"}))


def test_nested_list_and_tuple_still_reject_dtype_metadata() -> None:
    with pytest.raises(ValidationError, match="dtype metadata"):
        reject_capture_metadata((), (([(_tagged_array(),)],),))


def test_nested_cycle_terminates_without_erasing_metadata() -> None:
    value: list[object] = []
    value.append(value)
    value.append(_tagged_array())
    with pytest.raises(ValidationError, match="dtype metadata"):
        reject_capture_metadata((), (value,))


class ListEqual(type):
    def __eq__(cls, other: object) -> bool:
        return other is list

    __hash__ = type.__hash__


class CustomContainer(metaclass=ListEqual):
    def __iter__(self) -> Iterator[np.ndarray]:
        return iter((_tagged_array(),))


def test_existing_metaclass_equality_traversal_is_preserved() -> None:
    value = CustomContainer()
    assert type(value) in (list, tuple)
    with pytest.raises(ValidationError, match="dtype metadata"):
        reject_capture_metadata((), (value,))


def test_list_subclass_remains_outside_existing_traversal() -> None:
    class CustomList(list[object]):
        pass

    reject_capture_metadata((), (CustomList([_tagged_array()]),))


def test_existing_metaclass_match_without_iterator_still_raises() -> None:
    class NonIterable(metaclass=ListEqual):
        pass

    with pytest.raises(TypeError):
        reject_capture_metadata((), (NonIterable(),))
