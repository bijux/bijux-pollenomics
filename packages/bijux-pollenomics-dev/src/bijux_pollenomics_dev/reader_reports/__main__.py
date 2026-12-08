"""Build portable paper PDFs or check their retained source bindings."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .export import export_reports
from .source import check_retained_sources, repository_file, repository_root


def main() -> None:
    """Build portable paper PDFs or check their retained source bindings."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--inventory", type=Path, required=True)
    parser.add_argument("--output", type=Path)
    parser.add_argument(
        "--check-retained-sources",
        action="store_true",
        help="Check current canonical Markdown against the existing export manifest",
    )
    parser.add_argument(
        "--paper-id",
        help="Export one inventory paper while retaining every source hash",
    )
    parser.add_argument(
        "--include-landclim-evidence",
        action="store_true",
        help="Include the bounded LandClim reviewer evidence with its paper export",
    )
    parser.add_argument(
        "--include-marquer-evidence",
        action="store_true",
        help="Include the bounded Marquer source workbook supplement",
    )
    parser.add_argument(
        "--source-date-epoch", help="Override SOURCE_DATE_EPOCH for this export"
    )
    parser.add_argument("--landclim-study", type=Path)
    parser.add_argument("--landclim-figures", type=Path)
    parser.add_argument("--landclim-indicators", type=Path)
    parser.add_argument("--landclim-source-tokens", type=Path)
    args = parser.parse_args()
    if args.check_retained_sources:
        if (
            args.output is not None
            or args.paper_id
            or args.source_date_epoch
            or args.include_landclim_evidence
            or args.include_marquer_evidence
            or args.landclim_study
            or args.landclim_figures
            or args.landclim_indicators
            or args.landclim_source_tokens
        ):
            parser.error("source binding checks do not compile or select a paper")
        root = repository_root(args.repository)
        manifest = json.loads(
            repository_file(root, "reports/exports/papers/manifest.json").read_bytes()
        )
        print(
            json.dumps(
                check_retained_sources(root, args.inventory, manifest), sort_keys=True
            )
        )
        return
    if args.output is None:
        parser.error("--output is required for PDF export")
    if (
        args.include_landclim_evidence
        and args.paper_id != "landclim-regional-reconstruction"
    ):
        parser.error(
            "LandClim evidence requires --paper-id landclim-regional-reconstruction"
        )
    supplied = (args.landclim_study, args.landclim_figures, args.landclim_indicators)
    if (any(supplied) or args.landclim_source_tokens) and (
        not args.include_landclim_evidence or not all(supplied)
    ):
        parser.error(
            "all LandClim evidence directories require --include-landclim-evidence"
        )
    if args.include_marquer_evidence and not args.include_landclim_evidence:
        parser.error("Marquer evidence requires --include-landclim-evidence")
    result = export_reports(
        args.repository,
        args.inventory,
        args.output,
        paper_id=args.paper_id,
        source_date_epoch=args.source_date_epoch,
        include_landclim_evidence=args.include_landclim_evidence,
        include_marquer_evidence=args.include_marquer_evidence,
        landclim_study=args.landclim_study,
        landclim_figures=args.landclim_figures,
        landclim_indicators=args.landclim_indicators,
        landclim_source_tokens=args.landclim_source_tokens,
    )
    print(result)


if __name__ == "__main__":
    main()
