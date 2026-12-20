"""Retained map bootstrap declarations remain distinguishable from reader support."""

from __future__ import annotations

from html.parser import HTMLParser
import json
from pathlib import Path
from typing import Any

import pytest

from tests.support.repository import REPOSITORY_ROOT


class BootstrapReader(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.active = False
        self.blocks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "script" and dict(attrs).get("id") == "atlas-static-bootstrap":
            self.active = True
            self.blocks.append("")

    def handle_data(self, data: str) -> None:
        if self.active:
            self.blocks[-1] += data

    def handle_endtag(self, tag: str) -> None:
        if tag == "script":
            self.active = False


@pytest.mark.parametrize(
    ("path", "index_version"),
    [
        ("docs/report/regions/nordic/nordic_map.html", None),
        ("docs/report/regions/europe-plus/europe-plus_map.html", None),
        ("docs/report/world/world_map.html", None),
        (
            "data/atlas/sample-chronology-source-view-capture/served/context-frames/native/map.html",
            "atlas-static-indexes.v4",
        ),
        (
            "data/atlas/source-view-capture/served/context-frames/native/map.html",
            "atlas-static-indexes.v4",
        ),
        (
            "data/atlas/sample-chronology-source-view-capture/served/sample-chronology/index.html",
            "atlas-static-indexes.v5",
        ),
        (
            "data/atlas/sample-chronology-source-view-capture/source/docs/report/regions/nordic/nordic_map.html",
            "atlas-static-indexes.v3",
        ),
        (
            "data/atlas/source-view-capture/source/docs/report/regions/nordic/nordic_map.html",
            "atlas-static-indexes.v3",
        ),
    ],
)
def test_retained_map_declares_its_original_bootstrap_and_index(
    path: str, index_version: str | None
) -> None:
    reader = BootstrapReader()
    reader.feed((Path(REPOSITORY_ROOT) / path).read_text(encoding="utf-8"))
    assert len(reader.blocks) == 1
    bootstrap: dict[str, Any] = json.loads(reader.blocks[0])
    supported = {
        "atlas-static-bootstrap.v1": {
            "atlas-static-indexes.v1",
            "atlas-static-indexes.v2",
            "atlas-static-indexes.v3",
            "atlas-static-indexes.v5",
        },
        "atlas-static-bootstrap.v2": {
            "atlas-static-indexes.v1",
            "atlas-static-indexes.v2",
            "atlas-static-indexes.v3",
            "atlas-static-indexes.v5",
        },
        "atlas-static-bootstrap.v3": {"atlas-static-indexes.v4"},
    }
    version = bootstrap["schema_version"]
    index = bootstrap["compatibility"]["index_schema"]
    assert version in supported and index in supported[version]
    if index_version is not None:
        assert version == (
            "atlas-static-bootstrap.v3"
            if index_version == "atlas-static-indexes.v4"
            else "atlas-static-bootstrap.v2"
        )
        assert index == index_version
