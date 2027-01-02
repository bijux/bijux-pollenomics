# Finite rotation and observation controls

These synthetic controls ask what a specified finite observation can distinguish.
They are not a reconstruction of annual Swedish cultivation. Annual cereal
emissions, chronology, physical land ownership and soil and climate dynamics
are not supplied by this example. No source permissions are inferred.

`HiddenModel` represents a finite labelled Markov chain, an initial distribution,
and conditionally independent annual Bernoulli emissions. The observed variable
is the sum of annual detections over the declared finite horizon. Exact rational
enumeration produces its entire probability mass function and the expected
occupancy and directed transition counts. `identify` groups a declared finite
family by equality of the full observed law and checks whether those expected
targets and labelled transition matrices are constant within each group. The
result is restricted to the given family and labels; another admissible model
may change it. A simultaneous
permutation of state names and parameters leaves the observations unchanged,
so labelled ecological interpretation requires independently qualified labels.

In the two-year control, a permanent cultivated state and a cultivated/fallow
alternation have identical fair detection emissions. Both produce the complete
law `(1/4, 1/2, 1/4)`, but have expected cultivated occupancy two and one,
respectively, and distinct transition counts. Assigning emission probabilities
one and zero to the two states distinguishes this two-model family. This is a
conditional measurement-design control, not evidence for those emissions.

The hybrid control has one equal-area unit over four sequential synthetic years.
Each year's climate state can be either zero or one; each is an admitted
nondeterministic successor of the preceding climate state. Soil starts at two
and remains in `{0,1,2}`. Cultivation requires positive soil and consumes one;
fallow adds the current climate amount, capped at two; abandonment is absorbing.
The observed integrated cultivated area is the number of cultivated years, with
declared integer lower and upper observation bounds. This observation is
equivalent to a deterministic unit response in cultivation and no response in
other modes; a pollen-to-land response is not claimed. Annual mode constraints
and the chronology remain part of the frame. The producer enumerates all
admissible mode and climate paths, while the separate checker independently
enumerates the complete Cartesian input space and refuses missing, invented or
duplicate histories. The six-year cap prevents incomplete results from being
represented as exhaustive. An empty accepted set excludes only this finite
joint model and its observation assumptions.

For two cultivated units in four years, `C,C,A,A` and `C,F,C,F` are both
feasible and have the same integrated observation. The first is permanently
abandoned after cultivation; the second has recurring fallow. Within precisely
this two-history candidate set, an additional synthetic channel that reports
the cultivation indicator exactly in either the second or third year identifies
the history, so the minimum is one additional annual observation. The channel is
specified separately from the aggregate; its error-free independent acquisition
is a model assumption, not a qualified historical source. That minimum is not
established for all plausible histories or measurements. Four consecutive cultivation years are infeasible with initial
soil two, but the coarse count-only outer interval is `[4,4]` and remains
unresolved because it ignores soil. The exact exclusion therefore does not
follow from the outer interval alone. A constrained example is also checked
against the maintained `soil_rotation.feasible_plans` schedule consumer.

Reproduce the checked controls with:

```sh
python -m bijux_pollenomics.analysis.land_use_constraints.rotation.control
```

The `hybrid.infeasibility_certificate` field contains the complete frame and
empty claimed history list. Save that field as JSON and independently check it
with `python -m bijux_pollenomics.analysis.land_use_constraints.rotation.certificate
CERTIFICATE.json`. The verifier enumerates the complete bounded input space; a
successful check is conditional on the encoded model, not historical evidence.

Neither complete search in this finite model nor a matched synthetic pollen
aggregate establishes a historical annual land-use history. Conflicts can arise
from the specified soil, climate, observation or transition assumptions.
