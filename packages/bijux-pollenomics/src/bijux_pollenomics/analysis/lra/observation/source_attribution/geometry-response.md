# Geometry and vegetation at second order

On the compact synthetic domain `0≤g,v≤1/2`, let a dimensionless scalar
response be `F(g,v)=b+g+v+c g²`, with shared background `0≤b≤1/2` and
curvature `0≤c≤1`. Compare the geometry-only path `(g,v)=(t,0)` with the
vegetation-only path `(0,t)` for `0≤t≤1/4`. At the active boundary origin
both directions are feasible and have identical first derivative 1. Use the Euclidean
norm on (g,v) and absolute value on the scalar response; each perturbation
has norm t. Their
exact difference is `c t²`, so for fixed matched paths the second-order
separation and its absolute remainder are exactly `c t²`. The response values
stay in [0,1] on these paths. At c=1 and t=1/4 the separation is 1/16;
at c=0 the responses coincide to every order.

This is not separation of all nuisance states: the feasible adjusted
vegetation change `v=t+c t²` gives exactly the same response as geometry-only
change. It remains in [0,1/2] for the stated bounds. Thus second-order
curvature distinguishes the named fixed paths only when the nuisance response
is independently constrained to the compared v=t path; releasing the
second-order adjustment restores exact confounding. The common background is
not independently redrawn between alternatives. The Hessian of F is constant,
with sole nonzero entry 2c in the geometry direction, so the displayed
quadratic remainder is exact rather than an extrapolated numerical estimate.

These controls do not qualify a shoreline, lake transport operator, source
geometry or vegetation history. A source application needs a physically
validated observation map, derivative and domain enclosures, a justified
background and joint nuisance restrictions. Local separation is not global
uniqueness and a small residual does not establish relocation.

This distinction informs #2542 and #2589 without assigning a historical relocation.
