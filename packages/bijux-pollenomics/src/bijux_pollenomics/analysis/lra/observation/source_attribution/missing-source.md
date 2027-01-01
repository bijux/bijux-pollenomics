# Conditional missing-source bounds

For declared nonnegative finite responses, consider `y = A v + B u + e`.
Here `v` is a nonnegative vegetation vector summing to one, `u >= 0` is the
single omitted-source amplitude, `A` and `B` are represented response
columns, and `|e_i| <= epsilon_i` is a stated componentwise absolute error box.
All axes and values must be explicit exact fractions; an unknown or negative
error budget is refused. The amplitude norm is `|u| = u`.

The checker exhaustively evaluates a **declared finite candidate family** of
joint `(v,u)` states. If any are feasible, it returns the smallest `u`, an
attaining state and the complete feasible subset. This is a sound global
minimum and an infeasibility result for that finite family; it is not a proof
for an unenumerated continuous simplex, a different error budget, or a
nonlinear physical response. Retaining joint candidates avoids freely mixing
marginal bounds or producing a witness that violates the stated assumptions.

For a synthetic two-axis control, let `A v = (1,0)`, `B=(0,1)`, `y=(1,1)`
and zero error. On the explicitly enumerated amplitudes `{0,1,2}`, `u=1` is
the unique feasible minimum. If the second-axis error bound is one, `u=0`
is feasible. A separate overlapping-column control has the same prediction
for a state with no omitted source and another with positive omitted source;
the minimum is zero and the two causes are not distinguishable. An empty
feasible subset reports a model conflict, not a proof of one physical cause.

This synthetic experiment does not claim a source-qualified pollen response,
uncertainty budget, actual missing taxon, vegetation history or external
transport measurement. Application to a real comparison requires qualified
ordered taxon/receiver axes, response units and source identity, a supported
joint vegetation/source domain, and independently justified observation
errors. Model-required residual contribution does not uniquely identify an
unobserved biological or transport process.
