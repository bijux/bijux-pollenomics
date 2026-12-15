# Nordic baseline contributor replay

A fresh run of the retained Nordic observed-pollen study captures the actual
selected baseline contributors, their represented weights and input
compositions. The contributor checker compares the complete replayed roster
with its manifest and prediction table, checks method selection, and sends the
represented mixture calculations to the compiled checker. The retained
historical predictions predate contributor capture; the replay is a new run,
not evidence that those earlier predictions recorded these weights.

A replay on the retained Neotoma inputs produced the following account with an
exact represented-value tolerance of `1/1000000000000`:

| Country | Computed target/bin pairs | Refused pairs | Baseline predictions checked | Rational checks |
| --- | ---: | ---: | ---: | ---: |
| Denmark | 24 | 0 | 72 | 1,224 |
| Finland | 435 | 0 | 1,305 | 22,185 |
| Norway | 1,084 | 94 | 3,252 | 55,284 |

For example, at `neotoma:site:3432`, bin 0, the training mean used all 63
eligible groups, while the nearest-site baseline selected one group, associated
with `neotoma:site:26220`. The inverse-distance-squared baseline used all 63.
These are computational contributors, not ecological influence or an effective
sample size. The ridge model is not a weighted-mixture claim.

To reproduce the complete account, select a trusted compiled
`represented-mixture-checker` and a new output path under `artifacts/`:

```sh
python -m bijux_pollenomics_dev.source_completion.nordic.captured_contributor_replay \
  --repository "$PWD" \
  --output "$PWD/artifacts/nordic-contributor-replay" \
  --checker "$REPRESENTED_MIXTURE_CHECKER" \
  --tolerance 1/1000000000000
```

The command runs preparation, country-held-out prediction and scoring before
checking the output manifest, roster, recorded method selections and mixture
certificates. It prints an account only after the checks succeed. The replay
above produced manifest SHA-256
`5e248f67325faf979da4a0ffe09d79c5dd40f135cce310bac49350f5c1e8c8f4`;
that digest identifies this run and is not a promise of cross-platform bitwise
reproducibility. The supplied checker and source acquisition are not
independently authenticated by this account, and the tolerance does not prove
a general floating-point error bound. Predictions remain descriptive for the
retained EPD subset. Dataset attribution and reuse conditions are described in
the [original study account](../RESULTS.md).
