# Partial orders for candidate evidence

For a fixed finite set of candidates and aligned, higher-is-better attributes,
A dominates B when A is at least as high on every attribute and strictly
higher on at least one. A strictly increasing utility must assign A a higher
value than B, so B cannot uniquely maximize that utility. Equal vectors are
tied by this comparison. The conclusion depends on the declared directions
and comparable units or an independently justified ordinal ordering.

The synthetic table uses dimensionless scores, not real fieldwork evidence:

| Candidate | attribute 1 | attribute 2 | status from complete rows |
| --- | ---: | ---: | --- |
| A | 1 | 0 | incomparable with B |
| B | 0 | 1 | incomparable with A |
| C | 0 | 0 | dominated by A and B |
| D | unknown | 1 | unresolved |

With positive weights `(3/4,1/4)`, A scores `3/4` and B `1/4`; reversing
the weights reverses their order. The [synthetic figure](pareto.svg) renders
these scenarios and can be regenerated with
`python -m bijux_pollenomics.analysis.fieldwork.preference.pareto`. Such a
reversal does not imply that every frontier point is uniquely optimal for a
restricted linear-utility family.

`compare` reports a known dominator only when all its and the compared
candidate's attributes are available. If no complete-row dominator is found
but any candidate has unknown attributes, the nondominance result remains
unresolved: missing values are not zero. `score` accepts only exact complete
values and strictly positive weights. These controls do not qualify the real
candidate measurements, lake representativeness, physical suitability,
permissions or field access. Fieldwork decisions remain with #1935.
