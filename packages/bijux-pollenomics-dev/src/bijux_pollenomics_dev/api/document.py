"""Decode OpenAPI documents without losing mapping or scalar identity."""

from __future__ import annotations

from collections.abc import Hashable
import json
from typing import Any

import yaml


def _unique_object(pairs: list[tuple[object, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if not isinstance(key, str):
            raise ValueError("OpenAPI object keys must be strings")
        if key in result:
            raise ValueError(f"duplicate OpenAPI key: {key}")
        result[key] = value
    return result


class _OpenAPILoader(yaml.SafeLoader):
    def construct_mapping(
        self, node: yaml.MappingNode, deep: bool = False
    ) -> dict[Hashable, Any]:
        pairs = self.construct_pairs(node, deep)  # type: ignore[no-untyped-call]
        result: dict[Hashable, Any] = {}
        result.update(_unique_object(pairs))
        return result


def _timestamp_text(loader: _OpenAPILoader, node: yaml.Node) -> str:
    if not isinstance(node, yaml.ScalarNode):
        raise ValueError("OpenAPI timestamp must be a scalar")
    return loader.construct_scalar(node)


# OpenAPI dates are JSON strings, even when a YAML scalar looks like a date.
yaml.add_constructor(
    "tag:yaml.org,2002:timestamp", _timestamp_text, Loader=_OpenAPILoader
)


def load_document(text: str, *, is_json: bool = False) -> dict[str, Any]:
    """Load a JSON-compatible OpenAPI object with unique keys."""
    try:
        document = (
            json.loads(text, object_pairs_hook=_unique_object)
            if is_json
            else yaml.load(text, Loader=_OpenAPILoader)  # nosec B506
        )
        if not isinstance(document, dict):
            raise ValueError("OpenAPI document must be an object")
        canonical_document(document)
    except (yaml.YAMLError, TypeError, RecursionError) as error:
        raise ValueError(f"OpenAPI document is invalid: {error}") from error
    return document


def canonical_document(document: dict[str, Any]) -> str:
    """Sort object members and preserve JSON scalar types and array order."""
    return json.dumps(document, sort_keys=True, separators=(",", ":"), allow_nan=False)
