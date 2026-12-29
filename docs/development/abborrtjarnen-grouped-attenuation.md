# Abborrtjärnen grouped contrast attenuation

The strict-native conditional result and grouped report describe the same
29,332 complete states out of 32,000 requested states. The source-bound reader
checks their exact file identities, grouped manifest and copied source result,
all 30 native and 18 grouped contrast keys, population labels, native taxon
IDs, and the grouping. The partition is exhaustive and disjoint: Betula with
Pinus sylvestris, Cyperaceae with Poaceae, and Juniperus communis alone.

For each of six older-minus-younger window pairs, let `N` be the sum of the
five absolute native changes and `G` the sum of the three absolute grouped
changes. When `N > 0`, attenuation is `(N - G)/N`. For a group with positive
magnitude `P` and negative magnitude `Q`, its absolute-sum loss is
`P + Q - |P - Q| = 2 min(P, Q)`. The compiled, governed directional
cancellation checker verifies the 18 represented group identities. The host
reader performs the source mapping, exact rational arithmetic and comparison of
all six ranges; it is not a verified Python-to-Lean refinement.

Allowing each displayed native contrast an independent absolute perturbation
of `1e-12`, the unique largest attenuation is window 5 minus 4, between
49.303429386% and 49.303429402%. This allowance is a declared sensitivity
premise, not a proven total numerical error bound. The published grouped and
native tables were rounded separately; two near-zero calculated losses can
therefore appear slightly negative if their displayed values are subtracted
directly. The check compares grouped source values to the native member sums
within the declared allowance and uses the exact partition identity for the
conditional bound. If the ungrouped change is exactly zero, attenuation is
undefined. If the allowed denominator includes zero or the maximum is not
uniquely separated, the retained-source check refuses a winner.

This is grouping after reconstruction on the literal five-taxon panel. It does
not measure whole vegetation, repair the 2,668 undefined states, establish the
input model or establish ecological accuracy. Source files, the checker and
Python executable are rechecked before and after execution, but those endpoint
checks are not an atomic snapshot and do not authenticate dynamic libraries.
The caller-supplied checker is identified, not authenticated as a governed
build. Source identities do not prove the underlying scientific inputs.

With a built `directional-cancellation-checker`, run the source check from an
environment with the developer package available:

```bash
python - "$PWD/formal/.lake/build/bin/directional-cancellation-checker" <<'PYCODE'
from pathlib import Path
import sys
from bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_age_ppe.grouped.attenuation import verify

receipt = verify(Path.cwd(), Path(sys.argv[1]))
maximum = receipt["maximum"]
print("contrasts", len(receipt["rows"]))
print("maximum window", maximum["window"])
print("exact lower", maximum["lower"])
print("exact upper", maximum["upper"])
print("checker SHA-256", receipt["checker_sha256"])
PYCODE
```

Source attribution and use conditions remain those of the
[retained strict-native account](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/pollen-reconstruction/abborrtjarnen-age-ppe/README.md).
This check does not use the separately restricted recorded-zero measurement
profile.
