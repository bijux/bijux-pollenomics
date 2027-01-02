# Conditional continuous-trajectory exclusion

The model is synthetic. Let time be in years, and let x be a nonnegative
state in a declared common concentration unit. For initial value x₀ in the
closed interval I and nonnegative constant source a in the closed interval A,
consider x′=a on [0,T]. The right-hand side is globally Lipschitz in x, so
there is a unique solution x(t)=x₀+at for every admitted pair. I, A and each
uncertain observation-time interval are compact and nonempty. Observation
intervals use the same units; the calendar convention and temporal alignment
must be declared before any physical application.

For a time piece [s,t], nonnegative a and time imply the exact interval
[I.low+A.low*s, I.high+A.high*t]. Its endpoints are attained by admitted
constant histories. The checker may enlarge it by a nonnegative rational
padding; enlargement cannot create an unsound exclusion. It requires a finite,
ordered collection of closed time pieces covering the entire declared support,
with adjacent endpoints equal. This is a verified partition, not an adaptive
algorithm or an assumption that omitted times contain no trajectories. Exact
fractions introduce no floating-point rounding; conversion from external data
would require separately verified outward rounding. For several observations,
any one observation whose interval is strictly disjoint from every part
excludes the common family. Overlap is unresolved, since different time pieces
or observations need not have one jointly attainable parameter. A boundary
touch is therefore not exclusion. An independently checked trajectory witness
is required for a positive conclusion.

The control I=[0,1], A=[1,2], t∈[1,2] has parts [1,3/2] and [3/2,2] with
outer ranges [1,4] and [3/2,5]. Observation [6,7] excludes this family;
[5,6] touches and is unresolved. The trajectory x₀=0,a=1,t=1 witnesses the
observation {1}. Padding of 2 turns the first exclusion into an unresolved
outer overlap, without asserting a solution exists. Reversed, missing, gapped,
non-finite or non-exact support is refused; time uncertainty is retained.

For a separate parabolic control, take uₜ=D uₓₓ+a on [0,1], D>0, with
homogeneous Neumann boundary conditions, constant a∈A and continuous compatible
initial field I.low≤u₀(x)≤I.high. Constant functions I.low+A.low*t and
I.high+A.high*t are sub- and supersolutions: their time-minus-diffusion
residuals are respectively A.low≤a and A.high≥a; their boundary derivatives
are zero and they bound the initial field. The weak parabolic comparison
principle bounds every classical solution between them at every position.
Thus strict disjointness also excludes that stated PDE family for a point or
normalized spatial-average observation. Equality at the boundary is unresolved.
Nonconstant sources, different boundary data, unbounded coefficients and
incomplete enclosures need separate comparison arguments; failure of this model
may reflect parameters, dates, observations or model structure.

No Swedish site, ecological process, chronology, observation-error law or
physical parameter has been qualified here. A real consumer needs those
identities, units and independently justified source bounds. See #2600 and
#2581; exclusion of this family does not rule out every historical explanation.

The independent exact verifier checks the submitted partition, observation,
and each outer interval without calling the enclosure producer. It evaluates
all eight corners of the initial-value, source and time box, which contain the
extrema for this multilinear solution on the stated nonnegative domain. An
exclusion is accepted only if every verified enclosure is strictly disjoint
from the observation. An overwide enclosure is allowed but cannot establish
exclusion when it intersects; truncated or gapped coverage, underestimated
bounds and altered observations are rejected. This verifies the stated ODE
certificate, not an external ecological model or floating-point inputs.
