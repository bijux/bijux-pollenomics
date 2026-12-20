# Grouped response under unknown composition

The on-demand `group_bounds` account treats a declared group of named taxa as a
hypothetical mathematical group. Inputs are exact `Fraction` values: nonnegative
total group count `N`, nonnegative fixed outside corrected mass `B`, and one
strictly positive response denominator `d_i = PPE_i * K_i` per named member.
The unknown constituent fractions `f_i` range over the full simplex: `f_i >= 0`
and `sum(f_i) = 1`. The account does not infer biological grouping, source
precision, actual unknown fractions or an empirical response distribution.

For `N > 0`, put `a = 1/max(d_i)` and `b = 1/min(d_i)`. The corrected unclosed
group mass is `M = N sum(f_i/d_i)`. A convex combination of numbers in `[a,b]`
lies in that interval, and allocating all count to an extreme-response member
attains each endpoint. Thus the exact mass range is `[Na,Nb]`. The group share
is `M/(B+M)`, an increasing function of `M` when `B > 0` and the constant one
when `B = 0`. Applying it to both mass endpoints gives attaining share bounds;
there is no inferred continuity or landscape estimate beyond the declared
composition model. When `N = 0` and `B > 0`, the share is zero and no effective
response or relative loss is identified. When both are zero, closure is
undefined and the account refuses it.

## Two explicit fixed-response losses

For a fixed positive grouped response `D`, put `x=1/D`; its corrected mass is
`Nx`. The following choices are different decision rules, not estimates of a
true response.

- **Worst absolute unclosed-mass error:** the maximum over the simplex is
  `N max(|x-a|, |x-b|)`. Balancing the two endpoint errors gives the unique
  minimizer `x=(a+b)/2`, or `D=2 min(d) max(d)/(min(d)+max(d))`; its worst
  error is `N(b-a)/2`.
- **Worst relative unclosed-mass error:** the loss is `|Nx-M|/M`, with the
  true unclosed mass `M > 0` in the denominator. Its maximum is
  `max(|x-a|/a, |x-b|/b)`. Balancing its endpoint errors gives
  `x=2ab/(a+b)`, or `D=(min(d)+max(d))/2`; its worst error is `(b-a)/(a+b)`.

These endpoint maxima hold because absolute error is convex in the reciprocal
mass over `[a,b]`, while relative error decreases to zero and then increases
as its positive true mass crosses `x`. Values of `x` outside `[a,b]` cannot
improve either minimax criterion. The one-hot endpoint compositions attain the
stated worst cases. Equal member responses make both choices coincide and both
errors zero. These are losses on *unclosed group mass*, not on closed share or
a taxonomic decision; other objectives can select another response.

`retained_bokesjon_bounds(repository, members)` checks the existing BÖKE
source-account owner and hash-pinned request, deposition and reconstruction
bytes, then uses the declared source taxon names, represented counts and
binary64 PPE and deposition factors. It returns exact rational bounds for that
caller-selected hypothetical group, alongside the retained site, sample, bin,
raw-evidence identity and source-byte hashes. It does not authenticate historical
biology, taxon equivalence, an external source's rights or a universal
floating-point error bound; the existing source-use restrictions remain in
force. No new source-derived numerical result is published here. The source
consumer test checks the retained represented group against the existing
`grouped_correction` and actual REVEALS closure without treating the
hypothetical group as an admitted mapping.
