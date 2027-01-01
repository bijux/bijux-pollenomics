# Concentration peaks and paired dry-mass influx

For the same taxon, area and period, let C be grains per gram dry sediment,
r be grams dry sediment per square centimetre per year, and J=Cr be grains per
square centimetre per year. Rates must be strictly positive; a missing or
zero rate cannot support this ratio model. These units do not by themselves
establish preparation recovery, chronology, focusing or source qualification.

Consider three consecutive synthetic periods with C=(1,2,1) and r=(2,1,2).
Their influx is J=(2,2,2), so the concentration peak is entirely explained by
a reduced dry-mass accumulation rate, without an influx increase. The same
concentrations with r=(2,2,2) instead imply J=(2,4,2). An independently measured
and temporally matched rate distinguishes these two declared explanations; a
concentration series alone does not. This is not a conclusion about vegetation.

Joint uncertainty matters. For two periods, suppose the only feasible joint
scenarios are (C₁,r₁,C₂,r₂)=(1,2,2,1) and (2,1,1,2). In both, the influx
change J₂−J₁ is exactly zero. Independent selection of marginal endpoints would
incorrectly admit changes from −3 to +3 by combining incompatible factors.
`change_bounds` evaluates complete paired scenarios and returns attained minima
and maxima; it does not infer their probabilities or confidence coverage.

This synthetic control addresses the concentration-peak and shared-calibration
questions in #2179. Source-qualified sample-specific dry mass, marker recovery,
rate and chronology remain needed before a Swedish accumulation result can be
reported. The calculation does not reproduce a retained Swedish measurement.
