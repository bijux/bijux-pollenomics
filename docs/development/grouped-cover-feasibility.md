# Joint feasibility of grouped cover

Let a finite component axis have nonnegative real intervals, each with
independently declared open or closed endpoints, and let its total be a positive
real number. The argument in this account applies to real values; the host
implementation and checked theorem below use exact rational representations. Groups are an exhaustive, disjoint partition of this axis;
an empty group has mass zero. For group `g`, write `L_g` and `U_g` for the sums
of its lower and upper component bounds. A target `t_g` is attainable exactly
when it is between those sums and, when it equals either sum, every component
attains that endpoint. All group targets are jointly attainable exactly when
each is attainable and their sum is the declared total.

For an interior target the same interpolation fraction
`(t_g - L_g) / (U_g - L_g)` applied to every component constructs a witness.
It lies strictly inside every non-singleton interval. At an endpoint, the
corresponding endpoint must be closed for every component; singleton intervals
must be closed at both ends. These conditions include empty groups and rule out,
for example, the two vertices of `x, y ∈ [0, 1)` under `x + y = 1`, although
interior points remain attainable.

Apply the joint equivalence to the group and its complement, whose targets
are `t` and `T - t`. Their simultaneous inequalities are
`L_g ≤ t ≤ U_g` and `L_complement ≤ T - t ≤ U_complement`. Rearranging
the latter and intersecting gives the projected numerical bounds
`max(L_g, T - U_complement)` and `min(U_g, T - L_complement)`. For each active group bound, attainment requires all corresponding group
endpoints to be closed; for each active complement bound it requires all
corresponding complement endpoints to be closed. If the two bounds coincide,
both requirements hold simultaneously. The Lean theorem states the
per-group equivalence; this rearrangement of its two-group case is a prose
corollary rather than a separate Lean statement of the `max`/`min` formula. The maintained
`simplex_intervals.project_group` implements these endpoint rules; the grouped
constructor uses that projection and constructs a single allocation across all
groups, rather than combining independently chosen marginal witnesses.

`Pollenomics.GroupedSimplex` proves the group feasibility equivalence and the
joint partition equivalence for nonnegative integer-scaled bounds and targets,
with rational component witnesses. Each group has its own positive denominator;
the aggregate identity combines these denominators algebraically. The theorem
does not produce an explicit flattened list rescaled to the common denominator.
The compiled checker receives the actual host-provided rational cells and
checks their group identities, interval endpoints, targets, partition and total.
It trusts the supplied checker executable and represented inputs; it does not
prove Python decoding or source authenticity.

The `construct_grouped_cover_witness` entry point takes the maintained
classifier’s `GROUPS` directly as its partition. The classifier itself does not
invoke this conditional allocator. It additionally requires a 100-percent
total and separately supplied `OL` and `AL` values consistent with the
allocated components; group feasibility alone does not establish these checks. The synthetic grouped-cover control feeds
one exact joint allocation through
`classification.classify_means` using exactly representable binary64 values.
This illustrates the consumer boundary, not a general proof that converting
arbitrary rationals to binary64 preserves openness, sums or classification.
Declared source precision, taxonomy, physical cover and ecological validity
remain separate assumptions.
