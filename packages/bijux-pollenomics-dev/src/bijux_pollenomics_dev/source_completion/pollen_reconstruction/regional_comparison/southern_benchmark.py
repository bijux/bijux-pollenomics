"""Qualify one retained Swedish regional case against a published local study."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from bijux_pollenomics.core.filesystem import read_regular_file

from .retained import verify_retained

_REPORT = Path("reports/science/pollen-reconstruction/swedish-regional-comparison")
_REPORT_SHA256 = "cc6662bb00d0cd5b01978c80d0455034af5d41ed9c3296c42d0d1936939d90b1"
# O'Dwyer et al. (2021), Table 1: selected windows in calibrated BP.
_WINDOWS = (
    (-60, 0),
    (0, 50),
    (50, 100),
    (100, 200),
    (500, 600),
    (700, 800),
    (1000, 1100),
    (1400, 1500),
    (1900, 2000),
    (2200, 2300),
    (2500, 2600),
    (3000, 3500),
    (4000, 4500),
    (5000, 5500),
    (7000, 7500),
)


def window_relation(left: tuple[int, int], right: tuple[int, int]) -> str:
    """Compare numeric bounds with the article endpoint convention unresolved."""
    if left[0] >= left[1] or right[0] >= right[1]:
        raise ValueError("window bounds must increase")
    if left == right:
        return "same_bounds"
    if max(left[0], right[0]) < min(left[1], right[1]):
        return "overlap_not_equal"
    return "no_positive_width_overlap"


def assess(repository: Path) -> dict[str, Any]:
    """Reopen the maintained case before recording its bounded comparison refusal."""
    root = repository.resolve()
    directory = root / _REPORT
    report = verify_retained(root, directory, expected_report_sha256=_REPORT_SHA256)
    product = directory / "host-product"
    manifest_bytes = read_regular_file(
        product / "manifest.json", max_bytes=8 * 1024 * 1024
    )
    if (
        hashlib.sha256(manifest_bytes).hexdigest()
        != report["current_product_manifest_sha256"]
    ):
        raise ValueError("retained product manifest identity differs")
    manifest = json.loads(manifest_bytes)
    request_bytes = read_regular_file(
        product / "request.json", max_bytes=8 * 1024 * 1024
    )
    if hashlib.sha256(request_bytes).hexdigest() != manifest["files"]["request.json"]:
        raise ValueError("retained product request identity differs")
    request = json.loads(request_bytes)
    bins = request["temporal_matching"]["bins"]
    if len(bins) != 1 or request["operation"] != "reveals":
        raise ValueError("retained regional comparison scope differs")
    sample = request["regional"]["samples"]
    if len(sample) != 1:
        raise ValueError("one retained regional sample is required")
    span = (bins[0]["younger_bp"], bins[0]["older_bp"])
    if span != (0, 100) or request["taxa"] != ["Betula", "Fraxinus", "Ulmus"]:
        raise ValueError("retained regional window or taxon axis differs")
    if sample[0]["native_source"]["dataset_id"] != 54001:
        raise ValueError("retained dataset identity differs")
    return {
        "article": "https://doi.org/10.1007/s10021-020-00594-5",
        "article_scope": "41 local LOVE records and 25 pollen types support interpolated land-cover classes",
        "article_source": "Table 1, Table 2 and methods. The article is CC BY 4.0. Rights for supplementary and underlying data require separate review.",
        "retained_report_sha256": _REPORT_SHA256,
        "retained_product_manifest_sha256": report["current_product_manifest_sha256"],
        "retained_dataset": 54001,
        "retained_operation": request["operation"],
        "retained_taxa": request["taxa"],
        "retained_window_bp": list(span),
        "selected_article_windows": [
            {"window_bp": list(window), "relation": window_relation(span, window)}
            for window in _WINDOWS
        ],
        "decision": "refused",
        "reasons": [
            "the retained regional REVEALS panel has three taxa. The article uses local LOVE land-cover classes and interpolated surfaces",
            "the retained 0–100 BP bounds overlap two article windows with different bounds. The article endpoint convention remains unresolved",
            "same-core ancestry, chronology and pollen denominator crosswalks remain unresolved",
            "the article leave-one-out RMSE assesses interpolation of LOVE estimates. Independent observed-cover error for this product remains unmeasured",
        ],
        "limitations": "Cerealia-t and Secale cereale occur in both article open-land and arable classes. Permission for underlying data and supplementary use requires separate review. This refusal applies to the retained case. Future matched comparisons require independently qualified common support.",
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(assess(args.repository), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
