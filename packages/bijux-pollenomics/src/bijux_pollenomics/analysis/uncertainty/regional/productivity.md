# Correlated productivity and regional cereal cover

This synthetic regional example has two exhaustive pollen categories: cereal
and other. Let cereal cover c lie in `[0,1]`, and let cereal and other
productivities u and v be strictly positive and dimensionless on a common
reference scale. The normalized pollen response is

`p = u c / (u c + v (1−c))`.

The denominator is strictly positive on this domain. For exact observed
pollen p∈[0,1], rearrangement uses no sign reversal and yields
`c = pv / (u(1−p)+pv)`. Out-of-range observations, nonpositive productivities
and therefore invalid/zero normalizers are refused. The observed error region
in this example is the exact point `{1/2}`; no claim is made about a real
measurement's precision.

Take the compact semialgebraic joint calibration family
`1≤u≤2, 1≤v≤2, u=v`. All states have c=1/2, attained for example at
(u,v)=(1,1) and (2,2). Replacing that diagonal by the independent box `[1,2]²`
is a safe but wider relaxation, not a set of independently qualified
calibrations: monotonicity of `pv/(u(1−p)+pv)` in v and u gives exact cover
range `[1/3,2/3]`, attained at (2,1) and (1,2), respectively. The retained
per-site table names each endpoint. The correlation is a synthetic exact
constraint, not an empirical covariance region or a confidence set. These
bounds are global and attained within their stated domains, rather than solver
tolerances.

For temporal sensitivity use a synthetic national domain comprising one
represented site and weight one, with old p=1/2 and new p=2/3. The old PPE
ratio u/v is fixed at 1. In a joint trajectory family, the new ratio lies in
`[1,1+d]`, with `0≤d≤1`, while v=1; other source and time assumptions stay
fixed. Old cover is 1/2 and new cover is `2/(2+u/v)`, so the exact national
new-minus-old bounds are `[2/(3+d)−1/2, 1/6]`. The families are nested as d
increases. At d=0 the change is 1/6; at d=1/2 its lower bound is 1/14; at
d=1 the lower bound first reaches zero, attained by (u,v)=(2,1). Thus strict
positivity is not certified at that boundary. The shared ratio is part of
each complete history; independently chosen old and new marginal endpoints
would describe a different family.

The model, site, weights, observations, PPE constraints and temporal drift are
synthetic. No Swedish source, taxon semantics, physical productivity transfer,
PPE correlation, historical drift or uncertainty coverage is qualified here.
An actual application requires those inputs and a compatible maintained pollen
forward law; this simplified model is not asserted to represent every LRA
consumer. Source-qualified per-site and national outputs remain unavailable.
See #2174, #2582 and #2617.
