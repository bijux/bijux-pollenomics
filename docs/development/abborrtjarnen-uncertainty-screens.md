# Abborrtjärnen conditional uncertainty screens

The strict native result contains 30 contrasts on one explicitly declared
complete-event population of 29,332 of 32,000 saved age states. Its mean and
covariance are the output of the same first-order age, conditional-count and
shared-PPE mixture. The source-bound check reads the pinned result, contrast
table and protocol; it reconciles the 20-component axis, all 30 contrast keys,
means and covariance differences, and the population labels. It uses a
`1e-12` absolute sensitivity envelope around the reported decimal moment
values. The existing independent observer used that tolerance; it is not a
proof that all underlying modeling and floating-point errors are below it.

Under the declared envelope, 22 of 30 contrasts have a fixed age-plus-PPE
variance floor strictly above one quarter of the baseline variance. For those
contrasts, removing nonnegative count variance alone cannot halve the standard
deviation while the other terms remain fixed. The other eight do not pass this
necessary screen; their feasibility is not established. Equality at one
quarter does not satisfy the strict impossibility condition.

Assume the reported mean and variance bound the moments of the *same*
conditional contrast law. Orient its mean as `mu > 0`, reversing the contrast
when necessary, and write `Y = mu - X`. Then `E[Y] = 0` and `E[Y²] = v`.
For `t = v/mu`, the event `X <= 0` implies
`(Y + t)² >= (mu + t)²`. Taking expectations, including arbitrary probability
weights, gives the adverse-side bound `v/(v + mu²)`. The zero-mean case cannot
certify a direction. The integer certificate uses the lower mean magnitude
and upper variance from the declared envelope; `19 v <= mu²` implies a bound
of at most 5%. Only Betula window 4 minus 3 passes, with a conservative bound
approximately 3.53391%. This is a one-sided moment statement, not a
simultaneous confidence interval or an empirical validation.

The governed Lean theorem checks centering and adverse-event membership for
finite repeated integer atoms, permits a positive scale refinement, proves the
inclusive 5% threshold, and checks the fixed-floor inequality. Repetition
represents finite rational weights; the general real-law argument above is
mathematical prose, not a machine-checked measure-theoretic theorem. The host
reconciles source values and sends integer decisions to the compiled checker;
this is not a verified Python-to-Lean refinement. Source files, checker and Python executable are checked before and after the
checker call; these endpoints do not constitute an atomic snapshot or
authenticate loaded dynamic libraries. The original individual states were
not reopened by this check. It cannot authenticate the source,
establish that the stated mixture is the real ecological law, or recover the
2,668 undefined states. The covariance inputs remain first-order model
estimates, not independent field replications or calibrated uncertainty.

With a built `conditional-moment-checker`, the source-bound check is:

```bash
python - "$PWD/formal/.lake/build/bin/conditional-moment-checker" <<'PYCODE'
from pathlib import Path
import sys
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.uncertainty_screens import verify

receipt = verify(Path.cwd(), Path(sys.argv[1]))
rows = receipt["rows"]
print("checker SHA-256", receipt["checker_sha256"])
print("contrasts", len(rows))
print("fixed-floor screens", sum(row["certificate"]["floorFlag"] for row in rows))
print("adverse-side screens", sum(row["certificate"]["tailFlag"] for row in rows))
PYCODE
```

Source attribution and scientific-use conditions remain those of the
[retained strict-native account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/README.md).
This check does not use the separately restricted recorded-zero measurement
profile.
