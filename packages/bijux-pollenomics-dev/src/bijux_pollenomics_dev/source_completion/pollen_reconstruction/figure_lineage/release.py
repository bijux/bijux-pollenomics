"""Publish and independently verify the private Swedish figure lineage bundle."""

from __future__ import annotations

import argparse
from dataclasses import asdict
import hashlib
from html import escape
import json
from pathlib import Path
import subprocess
from typing import Any

from bijux_pollenomics.core.filesystem import BoundedInputTree, OwnedTreeWriter
from bijux_pollenomics_dev.ci.report_rebuild.artifact_paths import (
    require_absent_artifact_output,
)

from . import reverse
from .owners import LAND_USE, LocalSources, collect
from .records import Record

_SCHEMA = "swedish-figure-lineage.v2"
_PUBLICATION_LIMIT = 4 * 1024 * 1024


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _view(records: list[Record], index: dict[str, Any]) -> str:
    nav = []
    details = []
    for record in records:
        result_id = escape(record.result_id, quote=True)
        link = escape(record.mark_id or record.result_id, quote=True)
        nav.append(f'<li><a href="#{link}">{escape(record.label)}</a>.</li>')
        value = (
            f'<output id="{link}">{escape(record.value)} {escape(record.unit.replace("_", " "))}</output>'
            if record.value is not None
            else "No numeric mark."
        )
        details.append(
            f'<article id="{result_id}"><h2>{escape(record.label)}</h2>'
            f"<p>{escape(record.layer)} · {escape(record.status)} · {value}</p>"
            f"<p>{escape(record.scope)}</p><details><summary>Source and ownership</summary>"
            f"<pre>{escape(json.dumps(record.lineage, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False))}</pre>"
            "</details></article>"
        )
    sources = []
    for entry in index["sources"]:
        identity = entry["source"]
        links = ", ".join(
            f'<a href="#{escape(row["result_id"], quote=True)}">{escape(row["result_id"])}</a>'
            for row in entry["results"]
        )
        version = (
            identity.get("source_revision_sha256") or identity["source_snapshot_sha256"]
        )
        sources.append(
            f"<li>{escape(identity['native_key'])} · {escape(identity['relation'])} "
            f"· SHA-256 {escape(version)}: {links}</li>"
        )
    return "\n".join(
        (
            '<!doctype html><html lang="en"><head><meta charset="utf-8">',
            '<meta name="viewport" content="width=device-width, initial-scale=1">',
            "<title>Swedish figure lineage</title><style>body{font:1rem/1.5 system-ui;max-width:76rem;margin:auto;padding:1.5rem} pre{white-space:pre-wrap;overflow-wrap:anywhere} article{border-top:1px solid;padding-block:0.5rem}</style></head>",
            "<body><main><h1>Swedish figure lineage</h1>",
            "<p>Private review bundle for the listed results. Published grid cells, native counts and conditional reconstruction values retain their own units and evidence boundaries.</p>",
            '<nav aria-label="Results"><ul>',
            *nav,
            "</ul></nav>",
            "<h2>Selected native source relations</h2>",
            "<p>These links cover the listed private records. Unmatched source keys and records without native identities have unresolved dependencies.</p>",
            "<ul>",
            *sources,
            "</ul>",
            *details,
            "</main></body></html>",
            "",
        )
    )


def _revision(repository: Path) -> str:
    return subprocess.check_output(
        ["git", "-C", str(repository), "rev-parse", "HEAD"], text=True
    ).strip()


def _products(
    repository: Path, peers: Path, local_sources: LocalSources | None
) -> dict[str, bytes]:
    revision = _revision(repository)
    records = collect(repository, peers, local_sources)
    if len({record.result_id for record in records}) != len(records):
        raise ValueError("Duplicate figure lineage result identity")
    if any(
        (record.value is None) != (record.status in {"unavailable", "refused"})
        for record in records
    ):
        raise ValueError("Lineage mark does not agree with result availability")
    if _revision(repository) != revision:
        raise ValueError("Lineage source checkout changed during replay")
    index = reverse.build(records)
    products = {
        "lineage.jsonl": "".join(
            _json({**asdict(record), "mark_id": record.mark_id}) + "\n"
            for record in records
        ).encode(),
        "reverse-index.json": (_json(index) + "\n").encode(),
        "trace-view.html": _view(records, index).encode(),
    }
    manifest = {
        "schema": _SCHEMA,
        "repository_revision": revision,
        "scope": "private_selected_result_lineage",
        "local_operator_authority_supplied": local_sources is not None,
        "result_count": len(records),
        "products_sha256": {
            name: hashlib.sha256(body).hexdigest() for name, body in products.items()
        },
    }
    products["manifest.json"] = (_json(manifest) + "\n").encode()
    return products


def publish(
    repository: Path,
    directory: Path,
    *,
    land_use_peers: Path | None = None,
    local_sources: LocalSources | None = None,
) -> None:
    """Write a fresh private bundle only after all selected owners replay."""
    root = repository.resolve(strict=True)
    output = require_absent_artifact_output(root, directory)
    parent = output.parent.stat(follow_symlinks=False)
    products = _products(root, land_use_peers or root / LAND_USE, local_sources)
    with OwnedTreeWriter(
        output,
        max_bytes=_PUBLICATION_LIMIT,
        max_files=len(products),
        private=True,
        expected_parent=(parent.st_dev, parent.st_ino),
    ) as writer:
        for name, body in products.items():
            writer.write_bytes(name, body)
        writer.validate_publication_attachment(output)


def _verified_products(
    repository: Path,
    directory: Path,
    *,
    land_use_peers: Path | None = None,
    local_sources: LocalSources | None = None,
) -> dict[str, bytes]:
    """Replay owners and compare the complete private bundle."""
    root = repository.resolve(strict=True)
    if directory.is_symlink() or not directory.is_dir():
        raise ValueError("Figure lineage bundle must be a real directory")
    expected = _products(root, land_use_peers or root / LAND_USE, local_sources)
    with BoundedInputTree(
        directory, max_bytes=_PUBLICATION_LIMIT, max_files=len(expected)
    ) as tree:
        if tree.files.keys() != expected.keys() or set(tree.directories) != {""}:
            raise ValueError("Figure lineage bundle inventory differs")
        for name, body in expected.items():
            if tree.read(directory / name) != body:
                raise ValueError(f"Figure lineage differs from source replay: {name}")
        tree.validate()
    return expected


def verify(
    repository: Path,
    directory: Path,
    *,
    land_use_peers: Path | None = None,
    local_sources: LocalSources | None = None,
) -> dict[str, object]:
    """Replay independent owners and compare the manifest, exact rows and view."""
    expected = _verified_products(
        repository,
        directory,
        land_use_peers=land_use_peers,
        local_sources=local_sources,
    )
    manifest: dict[str, object] = json.loads(expected["manifest.json"])
    return manifest


def lookup(
    repository: Path,
    directory: Path,
    native_key: str,
    *,
    land_use_peers: Path | None = None,
    local_sources: LocalSources | None = None,
) -> dict[str, Any]:
    """Reauthorize the bundle and return selected relations and their source records."""
    products = _verified_products(
        repository,
        directory,
        land_use_peers=land_use_peers,
        local_sources=local_sources,
    )
    result = reverse.lookup(json.loads(products["reverse-index.json"]), native_key)
    identities = {
        item["result_id"] for match in result["matches"] for item in match["results"]
    }
    result["records"] = [
        row
        for line in products["lineage.jsonl"].splitlines()
        if (row := json.loads(line))["result_id"] in identities
    ]
    return result


def main() -> None:
    """Write or independently verify the selected private figure lineage."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("publish", "verify"))
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--bundle", type=Path, required=True)
    parser.add_argument("--land-use-peers", type=Path)
    parser.add_argument("--raw-root", type=Path)
    parser.add_argument("--normalized-root", type=Path)
    parser.add_argument("--policy", type=Path)
    parser.add_argument("--capture-receipt", type=Path)
    parser.add_argument("--trusted-capture-sha256")
    parser.add_argument("--public-responses", type=Path)
    args = parser.parse_args()
    local_args = {
        name: getattr(args, name)
        for name in (
            "raw_root",
            "normalized_root",
            "policy",
            "capture_receipt",
            "trusted_capture_sha256",
            "public_responses",
        )
    }
    present = [value is not None for value in local_args.values()]
    if any(present) and not all(present):
        parser.error("The private local comparison requires all six source arguments")
    local = LocalSources(**local_args) if all(present) else None
    if args.action == "publish":
        publish(
            args.repository,
            args.bundle,
            land_use_peers=args.land_use_peers,
            local_sources=local,
        )
    else:
        print(
            _json(
                verify(
                    args.repository,
                    args.bundle,
                    land_use_peers=args.land_use_peers,
                    local_sources=local,
                )
            )
        )


if __name__ == "__main__":
    main()
