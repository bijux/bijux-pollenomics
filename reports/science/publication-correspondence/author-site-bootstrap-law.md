# Conditional site-bootstrap population for an author example

The author example for grid 512 contains nine prepared site files. In its
second archive time window, six have positive counts. The conditional
experiment here holds their count vectors, lake radii, deposition model,
fall speeds and relative pollen productivity values fixed. It draws six site
identities independently and uniformly with replacement from these six
eligible sites. The archive time-window label is not an independent
qualification of the paper's temporal support.

For any nonempty roster of size *n*, an ordered draw has probability
1/*n*ⁿ under this assumption. A multiplicity vector `(m₁, …, mₙ)` of
nonnegative integers summing to *n* represents
`n! / (m₁! ⋯ mₙ!)` distinct ordered draws: choose the positions for the
first owner, then those for each remaining owner. Its probability is this
count divided by *n*ⁿ. Every ordered word has exactly one such vector, and
the classes are disjoint and exhaustive, so their probabilities sum to one.
This is a counting argument, not a verification of an implementation's random
number generator or a claim about ecological independence.

For the six-site example, the check enumerates all 46,656 ordered draws and
finds 462 distinct multiplicity vectors; each observed class count equals its
factorial expression. It passes every ordered draw through the actual Python
publication consumer, retaining each closed per-draw value. Enumerating
ordered draws rather than one representative per class also retains the
consumer's binary64 addition order. The consumer's batch summary assumes
1,000 rows, so the final short batch is padded and only its unpadded per-row
values are used. The displayed population mean and variance are computed
exactly from those represented binary64 values; the displayed standard
deviation is the square root of that variance rounded for display.

For the retained Betula axis, in cover fractions:

| Quantity | Value |
| --- | ---: |
| All-draw population mean of closed values | 0.000645633820318 |
| All-draw population standard deviation | 0.000375379302590 |
| Saved 1,000-draw mean of closed values | 0.000665373601274 |
| Saved 1,000-draw source Qa-ratio mean | 0.000656400155823 |
| Saved 1,000-draw source standard deviation | 0.000436791409710 |

The saved finite run is a single realized input, not the complete distribution.
Its source mean is a ratio of accumulated unclosed Qa values, not the
arithmetic mean of the closed draw values; its source variance uses the
historical 999 denominator and accumulation. Neither finite summary is
identified with the population mean or spread. These comparisons are
conditional numerical statements about the prepared data and represented
consumer outputs, not independent measurements of vegetation.

The source-bound test reads the separately held author-reference capsule under
`BIJUX_LANDCLIM_AUTHOR_REFERENCE`; it checks the pinned receipt and all files
named by it before use, aligns the 31 source and prepared taxon labels, retains
site identities and validates the saved draw indices. It does not publish the
capsule. It also refuses omitted or duplicated words, altered roster identities,
wrong weights and denominator, and a nonfinite zero-count consumer case. The
mathematical argument is general; exhaustive implementation checks are limited
to rosters of size one through six, with the source consumer case at size six.
This is not a Lean proof or a floating-point refinement proof.

The historical production roster, random seed and ecological sampling law
remain unqualified. Lawful access to the source capsule and suitable scientific
review are separate requirements; the receipt does not confer redistribution
rights or establish biological accuracy.
