# Synthetic lead-210 and radiocarbon chronology controls

The finite example compares two derived calendar-age estimates, both in years
BP relative to 1950 CE, at measured core depths in centimetres. It does not turn
unsupported lead-210 activity into an age or calibrate a raw radiocarbon determination. A
lead-210 derived-age control has the conditional observation model
`observed = true_age(depth) + lead_error`; a calibrated radiocarbon age has
`observed = true_age(depth) + reservoir_offset + radiocarbon_error`. The
additive offset is an explicitly supplied possible calibration/reservoir
residual, not an estimate of a real reservoir effect.

A shared history is `top_age + years_per_cm * depth`, with positive age per
centimetre. A declared hiatus at a positive depth adds its nonnegative duration
at and below the hiatus depth; the point at the hiatus uses the older-side convention. This
finite family is a synthetic representation, not a claim that real cores have
piecewise-constant accumulation or one hiatus. Candidate offsets, slopes,
hiatuses and top ages are supplied jointly as complete histories rather than
combined from independent marginal bounds.

Uncertainty is an explicit finite roster of joint additive-error vectors, one
entry for every control. Each vector is used as a whole for both sources. This
can represent correlated alternatives, but it is neither a probability
measure nor an assertion about a measured covariance. Every declared history
and error-vector pair is examined. The result retains the full design as an
assumption ledger, the number of evaluated pairs, source-specific feasibility,
and either a common history/error witness or a finite no-common-scenario
result. The latter excludes only the supplied finite family: it does not
exclude continuous intermediate histories, decide which measurement is wrong,
or establish a cause. Missing either source, the history family, or the joint
uncertainty roster returns unavailable rather than a disjointness claim.

The repository investigation did not identify a qualified Swedish core with
both accessible unsupported lead-210 activity and radiocarbon observations,
source-specific background and calibration decisions, common depth identity,
correlated error assumptions and reuse permission. These synthetic controls do
not fill that evidence gap. A real comparison needs those source and model
reviews, as well as explicit reservoir, calibration and hiatus assumptions.
