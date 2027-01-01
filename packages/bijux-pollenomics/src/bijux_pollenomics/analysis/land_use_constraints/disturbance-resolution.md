# Disturbance histories at finite observation resolution

Compare two nonempty finite families of forcing histories over the same ordered
bins and with the same total nonnegative intensity. Each complete scenario
contains both its forcing and a separately declared ecological response; the
checker does not infer one from the other. A normalized finite sediment kernel
is applied by full zero-extended convolution. A fixed chronology maps the
chosen bin indices to observations, with an independent deterministic error
ball of radius ε in the maximum norm for each candidate. The minimum of the
exact distances over all scenario pairs is a global certificate for these
finite families. The two error balls overlap precisely when the distance is at
most 2ε; the midpoint is then a common observation witness.

For equal total intensity, compare short pulses `(1,0,1,0)` with sustained
forcing `(1/2,1/2,1/2,1/2)` and take ecological response equal to forcing.
The kernel `(1/2,1/2)` gives the same values at bins 1, 2 and 3, but the
bin-0 predictions differ by 1/4. Thus the named three-bin design overlaps at
zero error, whereas the bin-0 design separates at zero error and overlaps
again for ε≥1/8. The full response trajectories differ, so this is not an
assertion of equal complete operators. An alternative pair with the same
forcing integral but distinct instantaneous response shows that equal
intensity alone does not determine ecological effect.

If the same additive joint noise law is independently specified for each
scenario, identical sampled mean vectors induce identical observation laws;
overlapping bounded-error sets alone do not establish equal probability laws.
Allowing different kernels, response rules or chronology schedules requires
including each admissible joint alternative, not combining their marginal
extremes. A real inference needs independently qualified disturbance,
chronology, ecological response, pollen and sediment-mixing evidence. These
synthetic histories do not identify a historical disturbance pattern.
