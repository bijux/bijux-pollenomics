"""Verify the reader-facing boundary of the rendered publication artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from urllib.parse import unquote, urlsplit

_REQUIRED_READER_FILES = (
    "public/pollenomics/interfaces/atlas-walkthrough/index.html",
    "public/pollenomics/interfaces/cli-surface/index.html",
    "assets/javascripts/mermaid-init.js",
)
_EXCLUDED_ROOTS = {"badges", "badges.html", "badges.md", "internal"}
_EXCLUDED_FILES = {"public/pollenomics/science/landclim-peak-openness/render.py"}


def verify_reader_boundary(site: Path) -> None:
    """Refuse excluded HTML or search entries and require retained reader files."""
    missing = [path for path in _REQUIRED_READER_FILES if not (site / path).is_file()]
    if missing:
        raise ValueError(f"Required public reader files are missing: {missing}")
    unexpected = sorted(
        path
        for path in _EXCLUDED_ROOTS | _EXCLUDED_FILES
        if (site / path).exists() or (site / path).is_symlink()
    )
    if unexpected:
        raise ValueError(f"Excluded reader paths were built: {unexpected}")

    index = json.loads((site / "search/search_index.json").read_bytes())
    locations = {
        unquote(urlsplit(row["location"]).path).lstrip("/") for row in index["docs"]
    }
    excluded = sorted(
        path
        for path in locations
        if path.rstrip("/") in _EXCLUDED_FILES
        or path.partition("/")[0] in _EXCLUDED_ROOTS
    )
    if excluded:
        raise ValueError(f"Excluded reader paths were indexed: {excluded}")
    if "public/pollenomics/interfaces/atlas-walkthrough/" not in locations:
        raise ValueError(
            "The public Atlas walkthrough is missing from the search index"
        )


def main() -> int:
    """Check a built site before it can be published."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("site", type=Path)
    try:
        verify_reader_boundary(parser.parse_args().site)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.exit(1, f"Publication reader boundary refused: {error}\n")
    print("Publication reader boundary verified")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
