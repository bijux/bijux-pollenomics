# Finite composition moment support

For a closed nonnegative composition `X`, `1ᵀX=1`. Thus its mean `μ` and
second raw moment matrix `M=E[XXᵀ]` satisfy `1ᵀμ=1`, `M1=μ`, symmetry and
entrywise nonnegativity. For every vector `u`,
`uᵀ(M−μμᵀ)u=E[(uᵀX−E[uᵀX])²]≥0`. These are necessary conditions; they do
not by themselves guarantee realization on a specified finite support.

For each admitted support point `xⱼ`, let column `Aⱼ` contain 1, the
components of `xⱼ`, and all ordered products `xⱼᵢxⱼₖ`. The target `b`
contains 1, all components of `μ`, and the matching ordered entries of `M`.
A finite-support distribution is exactly a vector `w≥0` satisfying `Aw=b`.
A proposed nonnegative `w` is checked against all equations with exact
fractions. A dual vector `y` is a certificate of infeasibility if every
component of `yᵀA` is nonnegative while `yᵀb<0`: multiplying `Aw=b` by `yᵀ`
would contradict nonnegative `w`. An unverified or absent certificate is
not an infeasibility conclusion. The checker separately tests all principal
minors of the centered covariance, bounded to at most six axes.

For `μ=(1/2,1/2)` and every entry of `M` equal to `1/4`, all necessary
conditions pass. On support `(1,0),(0,1)`, each cross product is zero;
the exact dual selecting `−M₀₁` has zero value on both columns and value
`−1/4` on the target. The midpoint `(1/2,1/2)` with unit mass realizes the
same target on the enlarged grid. A separate equally weighted vertex draw
population realizes `M=diag(1/2,1/2)`. The tests check asymmetric input,
negative centered variance, failed closure, missing support and bad masses.

This is the synthetic `two-category-rational-support` edition: its ordered
axes are cereal and remaining cover, units are dimensionless fractions, and
`M` is the raw second moment, not covariance. The exact Python consumer checks
the rational certificate. The Lean contract in
`Pollenomics.Statistics.FiniteMomentSeparation` proves that nonnegative masses
and support scores cannot equal a negative target score, and checks the
two-vertex positive-cross-moment exclusion. Rational coefficients and masses
can be represented by a common positive integer scale; the Lean result is a
finite integer contract, not a claim about real-valued approximation.
LandClim source edition, spatial support, draw semantics and cross moments
are not established. A source supplying only means or marginal errors does
not determine the joint matrix and is refused as incomplete. See #1052 and
#2134.

The bound certificate consumer requires a declared source edition, ordered
unique taxon labels, dimensionless fractional units and the population raw
second-moment definition. It refuses a different expected edition or axis
order. These checks preserve declared identity; they do not authenticate a
source or supply missing LandClim cross moments.
