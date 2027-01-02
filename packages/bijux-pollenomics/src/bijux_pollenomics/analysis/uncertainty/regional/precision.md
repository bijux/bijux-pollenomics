# Conditional calibration and observation precision

This synthetic national target is the difference of two cover fractions on a
fixed one-unit land domain: old cover is 1/2 and new cover is `1−(t²+e²)/2`,
so the target is `q(t,e)=(1−t²−e²)/2`. The local model is declared only on
`t,e∈[−1,1]`, where both covers remain in `[0,1]`. The shared positive PPE
parameter is `ρ=2+t` on `[1,3]`, in relative productivity units; e is a
unitless normalized observation perturbation and the toy observation
`(1+e)/2` lies in `[0,1]`. The modeled response is specified here and is not
claimed to be a supported physical pollen inverse. Chronology and geometry
are fixed at zero perturbation, rather than being assumed negligible in an
actual study. The toy domain, joint physical constraints and target scale define
the estimand; no empirical Swedish national cover or PPE is qualified.

Use the four-axis normalized sup metric
`max(|δρ|/(1 PPE unit), |δe|/(1 observation fraction), |δage|/(100 years),
|δgeometry|/(1 km))` from the declared nominal state. The toy feasible family
imposes δage=0 years and δgeometry=0 km exactly; states violating those two
constraints are refused. The scales define a model-specific distance and are
not estimates of the actual precision of any source. On this feasible family
the metric reduces to `max(|δρ|,|δe|)`. On the entire supported square q is twice
continuously differentiable, has nominal gradient `(0,0)`, and Hessian `−I`.
Taylor's quadratic term is exact, with zero higher-order remainder. Over the
closed ball of radius `r∈[0,1]`, the sharp lower and upper bounds are
`(1−2r²)/2` and `1/2`, attained at `(t,e)=(r,r)` and `(0,0)` respectively.
The nested feasible families retain both perturbations together. Positivity
holds for `r<1/√2`, while equality is feasible at the boundary. Exact rational
controls bracket this transition: at r=7/10 the lower margin is 1/100; at
r=71/100 it is −41/10000, witnessed by both perturbations equal to 71/100.
A strict-positive largest *attained* radius does not exist because the boundary
is equality; its supremum is 1/√2. If the support or evidence constraints
change with the radius, nesting can fail: a radius-1/2 roster with `(0,0)` and
`(1/2,1/2)` has lower margin 1/4, whereas a radius-3/4 roster containing only
`(0,0)` has lower margin 1/2. The second roster has discarded a feasible
smaller-radius state, so it cannot be used to infer nested-family monotonicity. This is a sufficient model-defined
precision target, not evidence that such precision can be achieved.

For paired local and regional cover, let `R=1/2` and `L=1/2+q(t,0)` under
one shared ρ. The signed enrichment margin is `(1−t²)/2`; the global minimum
sup-metric distance to a nonpositive margin is exactly one PPE-unit, attained
at t=1. An already nonpositive nominal t=1 has distance zero. If the admissible
PPE family is restricted to `|t|≤1/2`, reversal is unreachable. These paired
values are cover fractions on the same support; a local-to-regional ratio would
be a different estimand.

For a separate physical-departure control, take a source interval x∈[0,1] km,
a constant unit dimensionless source field and the unnormalized deposition
operator `T_d f = ∫₀¹ (1+d x/(1 km)) f(x) dx/(1 km)`, for `0≤d≤5/4`.
Its nonnegative dimensionless kernel is `K_d(x)=1+d x/(1 km)`, and the
explicit relative kernel discrepancy is `d=||K_d−K_0||∞ / 1` on this same
one-kilometre support. In the stated uniform input, `T_d 1=1+d/2`; the
coupled synthetic reconstruction sets new cover to `1−[2(T_d1−T_01)]²/2`
and old cover to 1/2. Both covers are feasible on this domain. Thus the
modeled new-minus-old contrast is exactly `(1−d²)/2`. This operator is an
explicit toy transport law, not a claim of a qualified atmospheric pollen
kernel or a probability-conserving transfer. The nearest nonpositive contrast occurs at
d=1 with an attaining witness. At zero departure it is 1/2, and a domain
`[0,1/2]` contains no reversal. If instead the admitted set is the open family
`1<d≤5/4`, the infimum of its distance to a negative contrast is 1 but is not
attained. These are exact consequences of the stated family and relative
scale, not a qualified physical transport-error bound. The table and figure
show selected nested-family lower margins; straight segments interpolate those
controls and are not the exact quadratic curve.
Scientific calibration, chronology, geometry, observation errors and actual
joint support require independent evidence; see #2607, #2613 and #2646.
