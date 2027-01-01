# Posterior symmetry in a finite observation model

Let a compact group act measurably on a parameter space with proper invariant
prior μ. Suppose the nonnegative likelihood L is invariant under the action
and its evidence Z=∫L dμ is finite and positive. For any measurable set B,
change of variables gives ∫₍gB₎L dμ=∫_B L dμ, so the posterior is invariant.
A target is constant on each orbit exactly when its value is unchanged by every
group element. Invariance alone neither proves concentration on the orbit
space nor rules out posterior concentration for other experiments or priors;
those require identifiability and appropriate asymptotic assumptions.

The executable example uses three parameter states and the order-two group
that swaps states 0 and 1. The prior `(1/4,1/4,1/2)` and likelihood
`(1/2,1/2,1/4)` yield posterior `(1/3,1/3,1/3)`. The orbit target
`(3,3,4)` is invariant while `(0,1,0)` is not. Replacing the prior by
`(1/2,0,1/2)` yields `(2/3,0,1/3)` without adding an observation: an
asymmetric prior, rather than data, breaks the represented symmetry.
`posterior` and `group_invariant` use exact rational arithmetic and reject zero
evidence or an invalid finite group. Finite groups are compact, so this is a
checked control within the general statement, not a fitted productivity model.

A qualified joint productivity–vegetation likelihood, source population and
prior are absent. This synthetic calculation neither establishes a Swedish
posterior nor resolves model discrepancy (#2617) or source-mixture ambiguity
(#2586).
