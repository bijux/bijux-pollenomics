---
title: Comparing fieldwork evidence without a fixed utility
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Comparing fieldwork evidence without a fixed utility

An evidence comparison is not a fieldwork decision. It does not establish
physical suitability, representativeness, access, permission or safety. The
example below uses invented candidates and invented numerical scores; it is not
a ranking of Swedish lakes.

## Evidence and decision rule

The two attributes are numerical scores on explicitly declared synthetic scales.
Higher is better on both. Source identities are labels for the invented cases,
not lake identifiers. An ordinal category cannot be used as a numerical score
without a separately justified scale. Likewise, a missing value is unknown; it
is not zero and the corresponding pair is not classified by this comparison.

| Candidate | Chronology score | Proxy score |
| --- | ---: | ---: |
| synthetic-a | 1 | 0 |
| synthetic-b | 0 | 1 |
| synthetic-c | 0 | 0 |
| synthetic-d | unknown | 1 |
| synthetic-e | 1 | 0 |

A complete vector dominates another when it is at least as good on every
attribute and strictly better on one. Here `a` and `e` tie, each dominates `c`,
and `a` and `b` are incomparable. `d` remains unknown in every pair involving
it. Thus a table of observed comparisons is not a claim that `a`, `b` or `e`
is globally nondominated when the missing value is unresolved.

```mermaid
flowchart TD
    A["synthetic-a and synthetic-e: tied"] -->|"dominate"| C["synthetic-c"]
    B["synthetic-b"] -->|"dominates"| C
    A -.-|"incomparable"| B
    D["synthetic-d: chronology unknown"] -.-|"comparison unknown"| A
```

For any utility that is strictly increasing in the oriented coordinates,
dominance gives a strictly larger utility: replace the dominated vector’s coordinates one at a time with the
dominating values. No replacement decreases utility, and at least one strictly
increases it. A dominated candidate therefore cannot be a unique utility maximizer.
This argument requires the declared orientation and complete comparable values;
it does not assign a utility to an unknown value.

Positive linear weights give a narrower family of examples. Weights `(2, 1)`
favor `a` over `b`; `(1, 2)` favor `b`; `(1, 1)` tie them. Weights have inverse
units and require substantive justification. These examples do not show that
every incomparable candidate is optimal under every restricted weight family.

## Reproduce the synthetic comparison

From an installed Pollenomics checkout, run:

```sh
python -m bijux_pollenomics.analysis.fieldwork.evidence_richness.decision_support.synthetic_example \
  --output artifacts/fieldwork-evidence-comparison
```

The command requires a new output directory and produces a pairwise comparison
CSV, an explicit utility-scenario CSV and an SVG figure from the same synthetic
values. Unknown coordinates are listed separately in the figure. The independent
finite test enumerates small vectors and positive rational weights to check the
comparison and numerical utility difference; the general monotonicity argument
above is broader than that finite test.

## A declared finite preference region

The locality scorer supports another, separate comparison: a finite list of
explicitly named nonnegative weight vectors whose entries sum to one, with the
same status and missingness-penalty policy for every vector. The
`evaluate_profile_region` function runs the maintained scorer for every
candidate and every listed vector, so its rank extrema have actual profile
witnesses from a single shared candidate population. Pairwise results report
which listed profiles place either candidate ahead or leave them tied. The
comparison uses the maintained status, clipped score and four-decimal rounding;
equal status and score receive the same competition rank. The display may use
names to order tied rows, which is not evidence of a scientific preference.

The `simplex_grid` helper constructs all four-axis weight vectors on a declared
rational grid, with the same fixed policy. For example, two divisions produce
ten profiles. The helper bounds grid size and refuses invalid divisions.

This is an exhaustive result only for the supplied finite list. It does not
establish an order over an unsampled continuous weight region, and a
profile-dependent comparison is not a finding about field suitability.

## Synthetic calibration-design comparison

A finite two-coordinate model illustrates a different question: whether a
design optimized for one declared productivity contrast also improves the
weakest direction. Treat the coordinates as two already-defined relative
productivity contrasts after removing a global scale. Their units and the
information values below are synthetic. The model assumes independent repeated
observations and additive, diagonal information; those assumptions are not
established by the candidate identities.

Each observation costs one unit. Option `a` contributes diagonal information
`(4, 0)`, option `b` contributes `(0, 1)`, and at most two observations of
either option may be taken. The budget is two units. Exhaustive exact-rational
enumeration gives:

| Counts `(a, b)` | Diagonal information | Weakest information | Variance of first contrast |
| --- | --- | ---: | ---: |
| `(0, 0)` | `(0, 0)` | 0 | unavailable |
| `(0, 1)` | `(0, 1)` | 0 | unavailable |
| `(0, 2)` | `(0, 2)` | 0 | unavailable |
| `(1, 0)` | `(4, 0)` | 0 | 1/4 |
| `(1, 1)` | `(4, 1)` | 1 | 1/4 |
| `(2, 0)` | `(8, 0)` | 0 | 1/8 |

The maximin design is `(1, 1)`; the first-contrast design is `(2, 0)`. The
latter identifies the first coordinate in this declared model despite zero
information in the second. Tied designs are retained rather than discarded.
The independent test enumerates the full budgeted count set and checks both
objectives. The result is conditional on the chosen parameterization, units,
independence and diagonal information; it does not establish real calibration
precision, field access or sampling feasibility.

For a different design objective, a maximum first-contrast variance of `1/4`
selects `(1, 0)` as the unique least-cost design in this same finite model.
`minimum_cost_for_first_contrast` enumerates the declared budgeted allocations
and returns every equal-cost witness, or an empty result if none meets the
threshold. This precision statement applies only to the first coordinate; it
does not imply that the second coordinate is identified.

## Synthetic timing and landscape trade-offs

Consider a separate, finite design set with three lower-is-better losses:
timing, national cover and expansion area. Their synthetic units differ; a
weighted sum requires an explicit inverse-unit scaling for every axis. In this
example the full set is declared physically feasible by the synthetic model,
each design costs one unit and the budget is one. The joint loss vectors are
inputs to the model, not independent uncertainty distributions.

| Synthetic design | Timing loss | Cover loss | Expansion loss | Frontier |
| --- | ---: | ---: | ---: | --- |
| `a` | 0 | 2 | 0 | yes |
| `b` | 11/10 | 11/10 | 0 | yes |
| `c` | 2 | 0 | 0 | yes |
| `dominated` | 2 | 2 | 0 | no |
| `same-as-a` | 0 | 2 | 0 | yes, tied with `a` |

Every positive weighted-sum minimizer is nondominated: a dominating design
would have a strictly smaller sum. The converse does not hold. For positive
weights `w1` and `w2`, design `b` has loss `1.1(w1+w2)`, while the smaller
of the losses for `a` and `c` is at most `w1+w2`; hence `b` cannot minimize
any such sum despite being nondominated. The expansion term cancels in this
example. Equal-loss designs remain tied, and a budget of zero excludes every
cost-one design. A separate zero-cost control remains feasible under zero
budget.

The `design_frontier` routine enumerates the cost-feasible input population and
returns nondominated designs without assigning weights. `weighted_minima`
requires an explicit positive scaling with the matching unit for each axis and
preserves all ties. Missing or mismatched unit declarations are refused. This is an exact
finite synthetic result. Qualified Swedish candidates, timing and landscape
losses, covariance and real costs remain prerequisites for an applied comparison.
