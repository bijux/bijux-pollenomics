# Conditional land use and open vegetation on one Swedish-centred grid

[Conditional allocations](hypothetical-allocations.csv) · [Hypothetical paths](hypothetical-use.svg) · [Machine-readable account](account.json) · [Receipt](receipt.json)

The source is one published LandClim II REVEALS grid, 779, covering 13–14° E and 55–56° N. The modeled open-land cover (OL) is 60.625294% for 100–350 BP and 43.755410% for 0–100 BP; the modeled agricultural/cereal component (AL) is 6.969103% and 5.099505%, respectively. BP is relative to 1950. The youngest label follows the original coring support; it does not establish a uniform 0 BP core surface or matched calendar duration. These are whole-cell modeled window means, not raw pollen percentages, surveyed crop area, lake-level estimates or a Swedish land intersection.

OL includes AL, so adding the two would double count. The source cereal taxa are Secale and Cerealia.t (cereal type excluding rye); the latter does not separately identify wheat, barley or oats. AL is retained as its own printed source field. The tiny nonzero differences between its source decimals and the two printed taxon decimals are preserved in the machine account rather than silently set to zero. None of these source labels establishes crop area.

The finite exercise assumes AL is nested in OL and, separately, that this cereal component occupies managed land. It partitions the entire cell into used and unused fractions, allowing both to contain open vegetation. Under those assumptions alone, the sharp physical used-area interval is [AL, 100%] at each endpoint; the machine account supplies a common-area allocation attaining each bound. This is not an ecological or measured-use interval. Exact rational witnesses reproduce the same two represented OL and AL means for assumed used-area paths 40→80%, 80→40% and 40→40%. These are constructed physical allocations, **not measured land-use histories or evidence that any extreme allocation is ecologically plausible**. The source supplies no justified ecological range for the openness of used or unused land. Their physical ranges remain [0,1]; qualified vegetation structure and management evidence are required to narrow them.

A separate equal-openness control holds the open fraction at 60% as the used fraction varies: openness alone cannot identify use in that case. The exact overlap control gives a union of 60–100% for fractions 60% and 50%, not their sum of 110%; the machine account supplies nested and maximally separated common-area witnesses, and a disjoint witness on separately feasible inputs. A synthetic same-grazing-exposure control holds the used share and unused-land openness fixed: changing the assumed retained canopy on used land from 80% to 20% changes predicted whole-area openness from 20% to 50%. These classes and canopy assumptions are illustrative, not measured management responses. A zero minimum cereal share does not support a finite crop-area upper bound below the whole physical area; non-cereal crops remain possible when modeled cereal cover is zero. These are conditional controls, not estimates of these quantities in grid 779.

The account does not identify cropland, pasture or natural openness from OL and AL alone. Cereal pollen, reconstructed cereal cover, KK10 and HYDE use different quantities and require independently qualified taxonomy, denominator, physical and temporal matching before comparison. The table explicitly refuses unmatched model, archaeology and pollen comparisons. The native KK10 edition is identified, but a matched terrestrial denominator and interval semantics remain unqualified; the retained HYDE release and use rights remain unresolved. The account also separately withholds empirical recovery delay, cross-model reversals and linked regional extrema because the required matched evidence and dependencies are absent. Shared sources and unknown joint temporal and ecological uncertainty prevent independent validation; wetland change, disturbance, afforestation, naturally open woodland, browsing and clearing remain competing possibilities. The assumed partition cannot assign a cause or support a national conclusion.

Source: Fyfe, Ralph M.; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; and Gaillard, Marie-José (2021), *A full Holocene record of transient gridded vegetation cover in Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The receipt identifies the archive, grid, quality workbook and calculation owners by SHA-256. A digest establishes byte identity, not source accuracy or scientific validity.

With the locked development dependencies installed, regenerate from the repository root into a new destination:

```sh
uv sync --locked --group dev
uv run python -m bijux_pollenomics_dev.source_completion.land_use.openness_publication \
  --repository . --destination artifacts/land-use-openness
```

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Under the explicitly nested, common-denominator assumptions, exact feasible allocations reproduce the represented modeled endpoint means with increasing, decreasing or constant hypothetical used fractions.

**Unsupported claim.** These allocations do not establish plausible ecological ranges, observed use, historical causation, independent accuracy or national representation.

**Actual verification performed.** The retained grid values were cross-checked against the source archive, normalized grid and quality workbook; exact allocation controls and output replay were exercised.

**Remaining input or review.** Source-matched structure, management evidence, joint uncertainty and qualified cross-source comparisons remain unavailable. Resolver: qualified palaeoecology and data custodians. Reopen when: matched independent evidence and source-use decisions are available.

**Cause category.** data|comparability|qualified review

**Consequence.** Physical feasibility is not evidence that a land-use history occurred or is ecologically plausible.

**Precise next acceptance route.** Qualify source- and time-matched ecological openness ranges and independent land-use evidence before drawing narrower or causal conclusions.

**Negative or refused result.** Unmatched KK10, HYDE, archaeological and raw pollen contrasts remain refused; absence of source evidence is not a zero.

**Matched denominator.** One whole source grid and two modeled native windows; this is not a Swedish land-area or site denominator.

Retained evidence: [allocations](hypothetical-allocations.csv), [account](account.json) and [receipt](receipt.json).
<!-- scientific-verification-and-limits:end -->
