# Forest fraction under a finite disturbance budget

Let forest fraction `x∈[0,1]` start at `x₀` and evolve for `T` time units.
Undisturbed dynamics are `x'=ln(2)(1-x)` and disturbed dynamics are
`x'=-ln(2)x`. Both preserve `[0,1]`. Admit any finite sequence of
instantaneous switches between these regimes, with total disturbed duration
exactly `B∈[0,T]`. The undisturbed and disturbed flows of durations `t,s≥0`
are respectively `Uₜ(x)=1-(1-x)2^(-t)` and `Dₛ(x)=x2^(-s)`.

For any state and adjacent durations,
`Uₜ(Dₛ(x))-Dₛ(Uₜ(x))=(1-2^(-t))(1-2^(-s))≥0`. All later flows preserve
order. Repeated adjacent swaps and each flow's semigroup law therefore show
that every finite schedule lies between late disturbance `D_B(U_(T-B)(x₀))`
and early disturbance `U_(T-B)(D_B(x₀))`. Both extrema are attained by
admitted schedules. The result is sharp for this autonomous model; it does not
assume a distribution over schedules. The executable exact rational calculation
uses integer `T,B` in half-life units, but the ordering proof holds for all
real nonnegative durations. For `x₀=1/2,T=2,B=1`, the exact interval is
`[3/8,5/8]`. Zero budget gives a singleton; `B>T` is infeasible.

Endpoint ordering does not transfer automatically to a time-dependent flow.
On `[0,1]`, suppose undisturbed `x'=h(t)` with `h=-1/10` on `[0,1/4)`,
`h=4/10` on `[1/4,3/4)`, and `h=-1/10` on `[3/4,1]`, while disturbance
sets `x'=0`. With `x₀=1/2` and budget `1/2`, early and late disturbance each
end at `23/40`, but disturbing the middle ends at `9/20`. The trajectory is
not monotone in time, all these states remain in `[0,1]`, and a shortcut that
considers only early and late schedules misses an admissible lower outcome.
Climate, chronology, disturbance causation and Swedish forest parameters are
not qualified by these synthetic calculations; real application requires a
jointly supported model and observation history.
