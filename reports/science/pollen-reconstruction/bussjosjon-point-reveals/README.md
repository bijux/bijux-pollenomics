# Bussjösjön: a conditional point-age REVEALS calculation

The public Neotoma pollen dataset 53995 identifies Bussjösjön site 28869, core
39238 and contributor Joachim Regnéll. Its dataset records identify
[10.21233/PQFT-GY26](https://doi.org/10.21233/PQFT-GY26) and
[10.21233/mhqn-eq25](https://doi.org/10.21233/mhqn-eq25). The retained native
source is `part-008.json`, SHA-256
`9cdcb2d394bc8ef23bf2b4b5e3f1f3ae5916aae16db71542c58f4b80a2dd1134`.
The [Neotoma data-use policy](https://www.neotomadb.org/data/data-use-and-embargo-policy)
and contributor attribution apply to the public source; no private workbook is
included or treated as licensed by that policy.

Under the named calibrated-BP chronology 38418, the first declared nonnegative
window `[0,100)` contains samples 552110 and 552109, with point ages 14.4 and
54.2 years BP (relative to 1950 CE) and no reported age bounds. Their literal
Betula/Ulmus counts are `20/5` and `32/3`: the pooled **60 panel grains** are part of **1,838 total
reported pollen grains**, leaving **1,778 outside the panel**. Across all 69
source owners, three have negative point ages, 60 have nonnegative ages and
both selected labels, and six have nonnegative ages but lack the complete
panel. All 69 lack a literal `Poaceae` datum; the separately named
Betula/Poaceae panel therefore has zero eligible source samples, not measured
zero grass pollen.

With the declared 138 m lake diameter, 100 km extent, neutral GPM and public
LandClim parameters, the [host reader product](product/manifest.json) gives
**56.550% Betula and 43.450% Ulmus** on this two-taxon modeled panel. Its
manifest SHA-256 is
`f0dc74089d56975832fab3bdefa1b6e943f3b6c547d02052f06541e0c514b848`.
The [request](product/request.json) records the source, selected chronology,
sample IDs, counts, denominator and parameter evidence. Two cold executions
agree on scientific and numerical bytes; a separate Decimal calculation from
the emitted factors reproduces the displayed values, and an altered count is
refused by source binding.

These are conditional panel results, not full vegetation cover or measured
accuracy. Point membership does not establish an age interval, and the static
basin does not establish historical geometry. Identical deterministic draws do
not estimate uncertainty. Source permissions, taxon applicability, physical
support and qualified scientific acceptance remain separate.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The current reader accepts a source-bound, conditional two-taxon point-age calculation for the named window.

**Unsupported claim.** Full landscape cover, historical basin identity, interval uncertainty, or accuracy against independent measured vegetation.

**Actual verification performed.** Two reader executions, raw count reconciliation, Decimal closure from emitted factors, and a changed-count refusal.

**Remaining input or review.** Chronology bounds, physical basin applicability, parameter transfer and qualified review remain open. Resolver: source and scientific reviewers. Reopen when: the relevant source support and decisions are supplied.

**Cause category.** data|assumption|comparability|qualified review

**Consequence.** Keep the two-taxon panel and its 1,778 excluded grains visible; do not extend the result to the complete vegetation assemblage.

**Precise next acceptance route.** Qualify source chronology and basin support, parameter applicability and a separately matched measured reference before making stronger claims.

**Negative or refused result.** The literal Betula/Poaceae panel has zero eligible owners; an altered pooled count is refused.

**Matched denominator.** Two source owners, 60 selected panel grains and 1,838 reported pollen grains in `[0,100)` cal BP.

Retained evidence: [reader product](product/manifest.json), [request](product/request.json), [numerical result](product/numerical/reconstruction.csv).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
