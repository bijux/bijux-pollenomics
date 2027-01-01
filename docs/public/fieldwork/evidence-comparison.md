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
dominance gives a strictly larger utility: increasing one or more coordinates
without decreasing any moves from the dominated vector to the dominating
vector. A dominated candidate therefore cannot be a unique utility maximizer.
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
