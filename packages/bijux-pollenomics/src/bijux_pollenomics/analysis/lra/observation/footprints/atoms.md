# Geographic and response overlap on finite atoms

Partition a declared finite union into disjoint geographic atoms j with
positive area aⱼ, in square kilometres, and incidence Bᵢⱼ for each receiver
i. The geographic union is Σ aⱼ 1{ΣᵢBᵢⱼ>0}; the naive sum of footprint
areas is Σ aⱼΣᵢBᵢⱼ. Their difference is exactly Σ aⱼ(max(ΣᵢBᵢⱼ−1,0)).
Shared boundaries have zero area under this convention. A repeated footprint
changes the summed area, not the union; it does not create an independent
physical observation. Triple overlap has multiplicity three and contributes
two atom areas to the difference.

The geometry does not determine shared pollen response. On three unit-area
atoms, take supports {left, middle} and {middle, right}; their union area is
3 km², each has area 2 km², and their shared area is 1 km². With normalized
piecewise-constant kernel densities `(1/2,1/2,0)` and `(0,1/2,1/2)` per km²,
the integral of the pointwise minimum is 1/2. With densities `(3/4,1/4,0)`
and `(0,1/4,3/4)` the same geometry gives 1/4. This bounded dimensionless
kernel-overlap coefficient is a chosen mathematical comparison, not a measured
common pollen fraction, a covariance or an allocation of source land.

`coverage` and `kernel_overlap` calculate these quantities exactly for the
supplied atoms and densities; a missing kernel cannot be inferred from polygon
geometry. The lower-level kernel comparison does not receive a support mask.
The support-bound consumer requires matching declared receiver, geometry
revision and time support; a common ordered atom-identity axis; a kernel
version and density in km⁻²; unit mass; and zero density outside its declared
support. Areas are supplied in the same declared atom order. The in-memory
result retains the axis, receiver and geometry identities, period, kernel
versions and density unit; unit normalization is checked before it is returned. If either kernel is missing,
the response overlap is unresolved. These checks bind declarations and do not
authenticate source geometry or make a hard cutoff valid for an actual
continuous kernel. Synthetic disjoint, duplicate, partial and triple-overlap
controls
are included. Actual continuous kernels, geometry versions, support, units,
qualified coordinates and time-specific Swedish receivers remain required for
#2178; this fixture does not establish independence or national coverage.
