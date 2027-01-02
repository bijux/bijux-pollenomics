# Chronology mixtures and observation intensity

The following are synthetic controls, not a fitted Swedish chronology. Ages
use an arbitrary common unit and samples are ordered from younger to older.
Let two posterior regimes, each of weight `1/2`, assign ages `(0,4,10)` and
`(0,6,10)` to the same three ordered samples. Their pointwise mean is the
physically admissible strictly ordered chronology `(0,5,10)`, which has posterior
mass zero under this two-point posterior. For the nonlinear
summary counting samples in `[9/2,11/2]`, each actual regime gives zero but
the mean chronology gives one. The posterior expectation of the summary is
zero. Averaging dates first therefore need not agree with averaging the actual
regime-specific summaries; this does not imply either chronology is observed.

For a finite marked point process, consider two disjoint time atoms with
independent Bernoulli inclusion indicators `N_i`, inclusion probabilities
`λ_i=(1/4,3/4)`, and binary marks conditionally independent of inclusion with
`P(M_i=1)=p_i=1/2`. The marginal expected time-frequency shares are `1/4`
and `3/4`, but the mark probability at either observed time is still `1/2`.
These are different estimands. For known positive `λ_i`,
`E[(1/2) Σ N_i M_i/λ_i]=(1/2) Σ p_i=1/2`; this is an expected
inverse-intensity estimator for a predeclared two-atom target, not generally
the unbiasedness of a random ratio normalized by observed weight. No
independence between time atoms is needed for this expectation, though the
stated Bernoulli example assumes it. The inclusion process, positivity and
conditional mark independence require evidence in any application.

If an atom has zero inclusion probability, its mark probability can change
without changing the observed law, so its target contribution is not
identified and the weighting routine refuses it. For mark-dependent selection,
let `p=1/2`, `P(N=1|M=1)=1` and `P(N=1|M=0)=1/2`; the observed conditional
mark probability is `2/3`, despite true prevalence `1/2`. Weighting by a
single marginal time intensity does not repair this selection. Separate
mark-specific inclusion probabilities or a justified selection model would be
needed. The exact rational tests independently enumerate these controls.

Applying these calculations to a historical series requires source-owned joint
chronology draws, sample counts, a declared sampling frame and time units, and
an independently justified observation law. These are not supplied here.
Coordinate chronology and observation-support questions with #2116, #2605 and
#2127. A finite synthetic process does not validate a historical sampling design.
