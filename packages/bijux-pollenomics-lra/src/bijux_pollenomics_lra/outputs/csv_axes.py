"""Admission of unambiguous indexed CSV columns."""

from collections.abc import Iterable


def validate_indexed_csv_axes(index_label: str, columns: Iterable[object]) -> None:
    """Refuse headers whose rendered names cannot distinguish the index and data."""
    labels = [index_label, *(str(column) for column in columns)]
    if len(set(labels)) != len(labels):
        raise ValueError("CSV index and data column labels must be distinct")
