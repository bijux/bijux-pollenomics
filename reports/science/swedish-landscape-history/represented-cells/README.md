# Matched represented-cell changes

This comparison uses published modeled REVEALS estimates from Fyfe et al. (2021), [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), CC BY 4.0. It compares the two most recent published windows, 0–100 BP and 100–350 BP, on three matched Swedish-centred cell rosters. Areas are complete spherical one-degree cell areas, not Swedish land intersections. The fixed eight-window, paired-endpoint and both-high-quality rosters contain 21, 24 and 11 cells respectively.

[Table](represented-change.csv) · [recent-window cell support](cell-support.csv) · [cohort comparison](cohort-comparison.svg) · [source and cell receipt](receipt.json)

The table records native published OL and AL, weighted numerators and denominators, cell identities and weights. Values are percentage points for younger minus older. The receipt preserves each contributing value. Omission witnesses minimize the **number of excluded cells**, not their total area; ties are deterministic and a strict sign reversal requires nonzero retained support and a nonzero opposite sign. These diagnostic exclusions are not a recommendation to remove sites.

Generate the artifacts from the retained inputs with:

```sh
python -m bijux_pollenomics_dev.landscape_history.landclim.represented_publication --repository . --output reports/science/swedish-landscape-history/represented-cells
```

Use a destination that does not already exist. The command refuses an existing destination and removes its own partial files on a handled failure. A sudden process or machine interruption can still leave a partial directory; inspect it before reuse. Source and direct calculation-owner bytes are compared before and after; this is not an atomic snapshot, does not exclude an intervening change restored before the final check, and does not authenticate transitive runtime dependencies.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The three represented cell cohorts have the reported weighted modeled changes on their matched source support.

**Unsupported claim.** The results do not estimate the whole Swedish land area, identify causes, or establish vegetation accuracy.

**Actual verification performed.** Pinned source identity and cell/window reconciliation were checked; focused controls independently recomputed a fixed-cohort mean and compared exclusion cardinalities with exhaustive small rosters.

**Remaining input or review.** Independent support-matched observations, source-age uncertainty and physical Swedish land intersections are not established. Resolver: qualified palaeoecology and reference-data reviewers. Reopen when: independent observations and a prespecified matching protocol are available.

**Cause category.** comparability|data|qualified review

**Consequence.** Interpret differences between cohorts as conditional changes of represented support, not a national land or causal effect.

**Precise next acceptance route.** Admit independently reviewed land intersections and observations on matching temporal and taxonomic support.

**Negative or refused result.** Unavailable source cells are not filled with zero or included in paired means. The recent-window support table retains their status with blank modeled values; grid 1285 is a no-data control in the youngest window.

**Matched denominator.** Fixed, endpoint and both-high rosters have 21, 24 and 11 matched cells, respectively.

Retained evidence: [cell-level receipt](receipt.json).
<!-- scientific-verification-and-limits:end -->
