# Finite sedimentation-regime likelihood

The finite model assigns each depth interval a positive age-per-depth rate.
Its state follows a specified initial law and transition matrix. At a control,
the age is the sum of the state-dependent interval increments along that one
path. The control likelihood is conditional on this age; missing controls
contribute one. Transitions occur at interval boundaries. Conditional
independence of control measurements given the path is an explicit assumption,
not a claim about shared calibration errors.

The recursion accumulates exact rational mass for each pair of current state
and accumulated age, rather than independently resampling age at each date.
The tests compare it with an independent enumeration of every state path. They
also check one regime, a deterministic boundary switch, missing observations,
and two distinct transition matrices producing the same full observation law
when both rates coincide. In that latter model the matrices are not identifiable
from any dates that depend only on accumulated age. State relabeling can also
produce the same law, and equivalence for one observed date likelihood alone
would not establish equality of full observation distributions.

These are synthetic controls. Applying a regime interpretation to a Swedish
core requires documented positive rates, dated controls and their joint
calibration and measurement law. The modeled states are not direct evidence
of observed switches or hiatuses.
