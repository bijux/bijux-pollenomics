---
title: Ordering dates under a joint Gaussian model
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Ordering dates under a joint Gaussian model

For a declared joint Gaussian pair `(T1,T2)` with means `mu1,mu2`, variances
`v1,v2` and covariance `c`, the difference is Gaussian with mean `mu1-mu2`
and variance `v1+v2-2c`. When that variance is positive,

```text
P(T1 > T2) = Phi((mu1 - mu2) / sqrt(v1 + v2 - 2c)).
```

The covariance matrix must be positive semidefinite. At zero difference
variance the difference is deterministic: strict greater-than is true only
when `mu1 > mu2`, and equality has probability zero. The routine reports
numeric greater-than on the supplied common time axis. Before interpreting it
as earlier or later, declare whether that axis increases toward the past or
the future and use consistent units.

`gaussian_order.greater_date_probability` checks the covariance with exact
rational arithmetic. For positive difference variance, it evaluates the normal
CDF using platform floating point; it refuses underflow or saturated tail
results rather than representing a nondegenerate Gaussian event as certain. It
also refuses a nonzero difference that rounds to exactly one half. This is an
approximation, not an outward probability enclosure.

Synthetic controls with mean difference one give difference variances 2 for
independent unit-variance dates, 1 for variances `(2,1)` with covariance `1`,
and 4 for unit variances with covariance `-1`. The shared component cancels
in the second case. A separate normal-CDF implementation checks the reported
probabilities. Invalid covariance and deterministic equality are refused or
reported as specified.

Equal first and second moments do not establish a Gaussian law. A joint
mixture placing probability `3/4` at `(-1,0)` and `1/4` at `(3,0)` has mean
`(0,0)` and covariance `diag(3,0)`, but `P(T1>T2)=1/4`. A Gaussian with the
same moments gives `1/2`. No qualified joint chronology is asserted here; a
posterior ordering probability is not a causal claim or a universal
frequentist guarantee.
