"""On-demand source-bound Swedish count-transfer sensitivity account."""

from __future__ import annotations

from fractions import Fraction
from pathlib import Path
from typing import Any

from .count_transfer import apply_transfers, hellinger_means, minimum_reversal
from .sensitivity import score_panel
from .source_account import SOURCE_SHA256, load_retained


def assess_retained_transfer(source: Path, *, budget: int) -> dict[str, Any]:
    """Compute the bounded MAE witness and separate Hellinger diagnostics.

    This authenticates the represented inputs to existing pins, not their raw
    source correctness, physical-site identity or biological plausibility.
    """
    data = load_retained(source)
    bound = minimum_reversal(data.counts, data.nearest, budget)
    altered = apply_transfers(data.counts, bound.witness)

    def metrics(counts: Any) -> dict[str, Any]:
        score = score_panel(counts, data.nearest, tuple(range(len(data.taxa))))
        h_nearest, h_mean = hellinger_means(counts, data.nearest, data.taxa)
        return {
            "nearest_mae": str(score.nearest),
            "training_mean_mae": str(score.training_mean),
            "nearest_hellinger": h_nearest,
            "training_mean_hellinger": h_mean,
        }

    return {
        "schema_version": "swedish-count-transfer-sensitivity.v1",
        "source_sha256": SOURCE_SHA256.copy(),
        "scope": "one count-conserving two-taxon transfer at one site per bin; fixed bins and geometry",
        "roster": {
            "datasets": data.ids,
            "site_ids": data.site_ids,
            "bins": data.bins,
            "taxa": data.taxa,
        },
        "nearest_donors": {
            site: data.ids[data.nearest[i]] for i, site in enumerate(data.ids)
        },
        "mae_witness_budget": budget,
        "minimum_strict_mae_reversal": bound.minimum_reversal,
        "baseline": metrics(data.counts),
        "witness": metrics(altered) if bound.minimum_reversal is not None else None,
        "transfers": [
            {
                "bin_id": data.bins[t.bin_index],
                "dataset_id": data.ids[t.site_index],
                "site_id": data.site_ids[t.site_index],
                "from_taxon": data.taxa[t.from_taxon],
                "to_taxon": data.taxa[t.to_taxon],
                "grains": t.grains,
                "row_total": sum(data.counts[t.site_index][t.bin_index]),
                "row_fraction": str(
                    Fraction(t.grains, sum(data.counts[t.site_index][t.bin_index]))
                ),
            }
            for t in bound.witness
        ],
        "hellinger_scope": "stable binary64 equal-site/bin mean on the same full taxon support; not an optimum or bound",
    }


def main() -> None:
    """Print a fresh account for an explicitly supplied pinned source."""
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--budget", required=True, type=int)
    args = parser.parse_args()
    print(
        json.dumps(assess_retained_transfer(args.source, budget=args.budget), indent=2)
    )


if __name__ == "__main__":
    main()
