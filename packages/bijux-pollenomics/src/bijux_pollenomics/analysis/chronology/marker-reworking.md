# Marker-age mixtures and sediment reworking

For one explicitly declared nonempty depth interval, partition marker ages
into two labelled classes. Let the probability of the older class be `a` for
in-situ markers and `b` for redeposited markers. A separately specified mixing
fraction `r` gives observed older-class probability `(1-r)a + rb`. In the
finite control, each of `n` markers is independently sampled conditional on the
single common model and its depth support. The full binomial count law is
retained; two similar observed ages or equal expected counts alone do not prove
that complete laws are equal.

If `a=b=1/2`, the two alternatives `r=0` and `r=1` have the same complete
sample law. With two markers that law is `(1/4, 1/2, 1/4)`, so this experiment
cannot identify the mixing fraction. For an independently anchored synthetic
contrast `a=0`, `b=1`, the no-reworking model `r=0` gives `(1,0,0)` and
`r=1/2` gives `(1/4,1/2,1/4)`. Their exact total-variation distance is 3/4;
under equal priors any test has mean error at least `(1-TV)/2 = 1/8`. This
separation is conditional on those fixed component distributions and marker
independence, not a statement about a natural sediment core.

Both models must use the same source record and core identity, physical depth
interval and unit, ordered age-class labels, sampling unit and age definition
before their laws can be compared. The code requires these nonblank support
fields; equal numerical depths expressed in different units are not equal axes.
Here the classes are synthetic and no calendar-age calibration is asserted.
Shared chronology uncertainty, dependence between markers, and comparisons
across depths require a joint sampling/chronology law; they cannot be replaced
by independent marginal binomial laws without justification. The checker
rejects mismatched axes rather than inventing their relationship.

The maintained chronology registry does not by itself qualify an independent
marker-age series, in-situ/redeposited component law, site permissions or
sampling design for this synthetic example. Those source and laboratory
records are needed before applying the calculation to a core. A nonzero mixture
in a counterfactual model does not establish historical reworking.
