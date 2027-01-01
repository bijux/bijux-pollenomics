# Finite dating-control design

Candidate controls have explicit physical depths, identities, costs and
material availability. Each competing chronology or event-order hypothesis is
represented by one or more complete joint probability laws over binary
observations at every candidate. Laws with the same nuisance label share a
calibration alternative; all pairings within that label are retained. The
model does not multiply independent marginal dates or infer a calibration
relationship from a common label. Each hypothesis must represent the same
stated nuisance alternatives.

For each subset of available controls the consumer marginalizes the complete
joint law and calculates total variation exactly. It exhaustively maximizes the
worst pairwise separation among shared-nuisance alternatives under a cost
budget; a separate optimization finds the least cost achieving a declared
separation. Finite enumeration supplies a global certificate within the stated
candidate family and reports all ties. More than 16 candidates is refused to
avoid mistaking an interrupted search for an optimum. Empty separating output
is an infeasible design threshold, not proof that the histories are identical
outside this modeled observation experiment.

In the synthetic controls, one candidate separates the two hypotheses with
total variation one and costs two; a cheaper control has identical laws and
cannot separate them. An unavailable zero-cost depth is not selected. With a
budget of one, taking the cheaper control and taking no control tie at zero.
If the hypothesis laws overlap exactly, no candidate reaches a positive
separation. A shared calibration alternative is included in both hypotheses,
not independently resampled for each date. The same finite comparison applies
to explicitly declared competing event-order hypotheses and returns the
minimum qualifying cost. A statistical test or realized future result needs
its own sampling and decision analysis.

The controls do not establish an actual hiatus, a valid radiometric material,
fieldwork permission or the existence of an independent calibration. A source
application requires qualified core depth and chronology, material access,
measurement/error laws, shared calibration and a stated cost model.

A concrete synthetic chronology comparison uses candidate depths 1 and 2 in a
common depth unit. The hiatus family is `age(d)=d+1` below a discontinuity at
`d=1/2`; the continuous slowdown family is `age(d)=3d/2`. At the candidates
these yield `(2,3)` and `(3/2,3)` in a common increasing-age unit. Thus the
first candidate, unlike the second, can separate the modeled histories. A
hypothetical event at depth 1 has opposite age ordering relative to reference
age `7/4` in the two families. The executable example applies one shared
calibration offset, `±1/8` with equal probability, to every date, then records
whether each offset age reaches its stated threshold. For these assumed laws,
the depth-1 control alone has total-variation separation one and is the unique
minimum-cost separating design. This thresholded readout is synthetic; neither
the comparison nor the ordering establishes an observed hiatus, and an actual
radiometric likelihood and available material require independent evidence.
