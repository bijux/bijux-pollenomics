# Occupation duration and archaeological detection

A recorded archaeological site is not by itself evidence of permanent
occupation. In this synthetic finite model each physical site and occupation
phase has a distinct identity. An unqualified phase remains ambiguous. Site
identity, phase identification, duration and survey detection are separate
claims; the example does not merge phases or infer duration from a record.
A complete synthetic frame can be bound to a candidate by matching each
site/phase exactly once, checking its assigned modeled duration and verifying
that the candidate permanent fraction equals the fraction of those assignments
at or above the threshold. Duplicate or unknown phases and inconsistent
assignments are refused. This roster is a declared complete survey frame, not
a source-authenticated archaeological inventory. Its detection flags do not
turn an observed sample frequency into a known population probability.
For this finite roster calculation only, conditional detection events are
assumed independent Bernoulli draws at their assigned phase durations. A
candidate whose observed flags have zero joint probability is excluded, and
the endpoint result retains the full attaining phase assignments. This
independence is a modeling assumption, not evidence about an actual survey.

Let seasonal duration be 3 months, permanent duration 12 months, and the
permanent threshold 12 months. Let `p` be the population fraction of
permanent phases and let `d_s <= d_p` be the respective probabilities of
recording a seasonal or permanent phase under a declared, intensity-dependent
survey process. The complete binary observation law is Bernoulli with
probability `r = (1-p)d_s + p d_p`. Exact equality of `r` gives equality of
the complete one-record observation distributions; a single observed site
or equal finite sample proportions would not by itself establish that law.

With `d_s = d_p = 1/2`, a wholly seasonal population (`p=0`) and a wholly
permanent population (`p=1`) have the same observation law. If independent
calibration instead fixes `d_s = 1/4` and `d_p = 3/4`, `r = 1/2` implies
`p = 1/2`. When both detection probabilities are zero and `r=0`, every
candidate fraction remains compatible. An impossible `r` is refused. The
checker enumerates the *declared finite family* and returns actual attaining
witnesses, so its extrema are sharp over that family only; it does not replace
a sample detection frequency with a known population probability.

The maintained archaeological and fieldwork data identify sites and source
records, but this synthetic study does not qualify a Swedish phase-level
occupation duration, survey detection probability or complete sampling frame.
Independently sourced excavation methods, phase boundaries, activity evidence,
survey selection and permissions would be needed to support empirical bounds.
The two hypothetical seasonal and permanent states do not establish historical
settlement behavior or visibility.
