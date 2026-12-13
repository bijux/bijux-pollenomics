"""Attach exact pytest node identities to a consumer's JUnit cases."""

from __future__ import annotations

import pytest


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Expose one unambiguous node identity for independent result accounting."""
    for item in items:
        if any(name == "formal_nodeid" for name, _ in item.user_properties):
            raise pytest.UsageError("Formal node identity was already assigned")
        item.user_properties.append(("formal_nodeid", item.nodeid))
