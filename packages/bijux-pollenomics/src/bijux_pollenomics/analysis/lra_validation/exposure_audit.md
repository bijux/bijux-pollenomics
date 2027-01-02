# Held-out outcome exposure

This finite control uses the maintained physical-site grouping and fit-input
lineage checks. The synthetic crosswalk joins two declared records through one
core identity. The withheld group, its alias, and a regional background derived
from it are refused as fit inputs. A disjoint declared training record and a
source-independent external date are allowed conditionally. Missing lineage,
missing outcome-exposure history, or an incomplete identity authority remains
unresolved. Known use of a held-out outcome in tuning is development-only.
The declared crosswalk and dependency graph are assumptions; the code cannot
discover missing aliases, establish physical independence or establish that a
source was never inspected. Historical source exposure, support, permissions,
and independent holdout membership have not been established by this control.

For independent fair binary observations Y and Z, a constant fitted to Y by
least squares is Y: its nonnegative squared loss has the attainable minimum zero.
The training zero-one and squared errors are zero. Across the four equally likely
ordered pairs, two disagree, giving held-out expected error 1/2 for either loss.
The held-out control fixes the fitted Y before observing Z. These values are
properties of the finite model, not an estimate of historical validation bias.
`formal/Pollenomics/Methods/Validation/Reuse.lean` checks the finite error
enumeration and binary loss identity; it does not prove independence or source
lineage. The Python control independently enumerates the same sample space.

For a temporal counterexample, let a fair binary latent chronology T determine
the held-out outcome Y exactly, with no informative training evidence. Then
P(Y=1 | training) = Σ_t P(Y=1 | T=t)P(T=t | training) = 1/2. Conditioning the
chronology on the withheld Y=1 changes the prediction to 1. Holding out pollen
counts does not automatically hold out dating controls, and a date may be shared
legitimately only when its ancestry and admission for the declared assessment are
known. This example does not imply that every shared date causes leakage.

Run the reproducible synthetic lineage report with:

```sh
python -m bijux_pollenomics.analysis.lra_validation.exposure_audit
```

The report checks each expected disposition and identifies its synthetic source,
permission, assessment stage, support and chronology. It does not certify a
historical cohort or estimate a historical bias.
