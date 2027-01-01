# Lead-210 profile ambiguity under finite transport families

A declared unit-grid steady tracer model combines a fixed positive decay rate,
positive piecewise downward transport velocities, a surface tracer supply and
conservative nonnegative diffusive exchange over a finite set of upper
interfaces. The balance is an upwind finite discretization; its coefficients
are nondimensional unless a time and depth scale are supplied. The diffusion
operator's nonnegative intercell transfer and explicit absorbing boundaries
are physically admissible for this finite model. With radioactive loss and
boundary escape its Green response is subprobability, not a normalized
closed-system mixing kernel. It is not a validated approximation of every
sediment core.

Rate families hold all but the final cell velocity fixed. The admissible
mixing depth, nonnegative diffusivity and surface supply vary independently
between alternative models. A declared finite set of cell concentrations is
observed under an independent, bounded Euclidean error ball for each model.
Every nuisance pair is enumerated with exact rational arithmetic. For each
rate pair, the closest pair of predicted profiles gives its global finite-family
squared distance and a witness. Two error balls intersect exactly when their
centres are at distance no greater than twice their radius. The smallest rate
contrast among separated pairs is reported only within the enumerated family;
it is not a monotone detection threshold for other rates or models.

In a two-cell synthetic control, velocities `(1/2, 1/2)` with no mixing and
surface concentration `1` give `(1/3, 1/9)`. Velocities `(1/2, 1)` with
diffusivity `1/2`, three mixed interfaces and surface concentration `7/9` give
the same two observations. A third admitted rate of `2` is separated from
both by squared distance `1/324` in the zero-error model. This is an exact
witness and exhaustive comparison for those three admitted models, not a
claim that the full continuous transport family is identifiable. An absent
profile remains unknown; an incompatible observation returns no admissible
model. Noise enlarges the sets and can remove separation.

A real Swedish lead-210 analysis additionally requires qualified source
activity, supported decay and accumulation units, core geometry, mixing
constraints, observation uncertainties, and a justified transport and supply
history. The synthetic ambiguity does not establish a historical accumulation
change or the absence of one. Related source and model questions are tracked
in #2707, #2741 and #2742.
