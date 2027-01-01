---
title: Residual rankings under a shared covariance family
audience: reader
type: guide
status: canonical
owner: bijux-pollenomics-docs
last_reviewed: 2027-01-01
---

# Residual rankings under a shared covariance family

A residual comparison is conditional on the observation axis and the error
model. `residual_covariance_order` checks a finite family of positive diagonal
covariances on an exact, common two-axis identity. It evaluates the generalized
squared residual `rᵀΣ⁻¹r` for each candidate using the **same** covariance
state. The routine returns every state and attaining extrema of the paired loss
difference; singular covariance and mismatched axes are refused.

This is a squared-residual comparison, not a full Gaussian likelihood. A
log-determinant term would cancel when comparing the two residual vectors under
the same covariance state, but it matters for other questions such as comparing
likelihoods across different covariance states.

For synthetic residuals `a=(1,0)` and `b=(0,1)` on the same axes:

| Diagonal covariance | Loss of `a` | Loss of `b` | `a - b` |
| --- | ---: | ---: | ---: |
| `(1,4)` | 1 | 1/4 | 3/4 |
| `(4,1)` | 1/4 | 1 | -3/4 |
| `(1,1)` | 1 | 1 | 0 |

The order reverses and ties within this declared family. Taking each model's
minimum separately yields `1/4` for both and loses the paired-state result.
For residuals `(1,0)` and `(2,0)`, the first has strictly lower loss for every
positive diagonal state in this example. Exact rational controls verify the
stated finite family; they are not a certificate for all covariance matrices.

No source-qualified pollen observations, GPM or LSM predictions, or empirical
covariance family are asserted here. A lower residual does not establish
correct transport physics, and source axes, units and covariance assumptions
must be qualified before application.
