# Finite evidence and posterior event bounds

Partition the declared parameter domain into finitely many measurable cells,
each wholly inside or outside the event. The caller supplies nonnegative exact
prior masses summing to one and certified bounds for the conditional integral
of the likelihood on each cell. Multiplication by each mass and exact rational
addition provide outward bounds for event and complement evidence. The domain,
including any tail or singular boundary, must be completely covered by the
certified integrals; an unsupported part is refused. A boundary of zero prior
mass may be assigned to either adjacent cell without changing the result.

Writing event and complement evidence as `A` and `B`, the total is `A+B`,
not an independently chosen interval. For a positive certified lower bound on
`A+B`, monotonicity gives `A_low/(A_low+B_high)` and
`A_high/(A_high+B_low)` as outer bounds for the event probability. These
bounds remain valid under correlated integration errors, though dependencies
may make them conservative. The result is refused when positivity of the total
cannot be certified. A Bayes-factor enclosure divides the outer evidence bounds
only when the denominator's lower bound is strictly positive.

For the synthetic domain `[0,2]`, uniform prior density `1/2` and likelihood
`1/2` on `[0,1)` and `1` on `[1,2]`, direct integration gives evidence `3/4`
and posterior probability `1/3` for `[0,1)`. Changing the two prior masses to
`3/4` and `1/4` changes evidence to `5/8`. These results depend on the stated
prior and likelihood. The calculation does not validate either as a model for
pollen data. A real consumer requires a documented likelihood, normalized prior,
parameter domain, partition, certified cell integrals and any required tail or
boundary bounds.
