"""The core members produced for each country AADR publication bundle."""

from __future__ import annotations


def country_aadr_artifact_names(country_slug: str, version: str) -> dict[str, str]:
    """Name the required bundle, sample, locality and summary artifacts."""
    stem = f"{country_slug}_aadr_{version}"
    return {
        "readme": "README.md",
        "bundle_manifest": f"{stem}_bundle.json",
        "samples_csv": f"{stem}_samples.csv",
        "localities_csv": f"{stem}_localities.csv",
        "samples_geojson": f"{stem}_samples.geojson",
        "samples_markdown": f"{stem}_samples.md",
        "summary_json": f"{stem}_summary.json",
    }
