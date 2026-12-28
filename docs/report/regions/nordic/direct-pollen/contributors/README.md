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

The ridge scale is the median of strictly positive WGS84 distances from the
held-out target to the eligible donor sites in its age bin. Distinct physical
sites at the same declared WGS84 point retain separate donor records. Exact
coordinate coincidence contributes zero distance, including equivalent
antimeridian and polar coordinates. Nearest-site and inverse-distance-squared
average all coincident donors when present. Training mean still uses every
eligible donor. With no positive distance, the common fold cannot supply all
four methods and the writer records a support refusal. A small positive
distance between distinct points remains positive without a rounding threshold.

The pinned Denmark, Finland and Norway preparation has 44,994 strictly
positive target-to-donor distances across 1,543 computed folds. Including or
excluding coincident distances therefore gives the same scale in each of those
folds. The 94 existing insufficient-donor refusals are separate from the
coincidence control.

To reproduce the complete account, select a trusted compiled
`represented-mixture-checker` and a new output path under `artifacts/`:

```sh
python -m bijux_pollenomics_dev.source_completion.nordic.captured_contributor_replay \
  --repository "$PWD" \
  --output "$PWD/artifacts/nordic-contributor-replay" \
  --checker "$REPRESENTED_MIXTURE_CHECKER" \
  --tolerance 1/1000000000000 > artifacts/nordic-contributor-replay.log
```

The command runs preparation, country-held-out prediction and scoring before
checking the output against the independently prepared country, physical site,
age bin and method roster. The reader matches the selected donor's source
record, group and site to the prepared training counts. Eligible unselected
groups, selected groups with represented positive weights and selected weights
that underflow to zero have separate identities. Each input and output vector
must close on the declared pollen axis before the scalar mixture certificates
are interpreted. Ridge retains a prediction and no mixture witness. Every
required target has a result for all four methods or a named support refusal.
Running the scoring command directly without the staged identity records yields
a validated supplied prediction account with no claim about capture order.

The last line of the log records the completed replay. An earlier replay
produced manifest SHA-256
`5e248f67325faf979da4a0ffe09d79c5dd40f135cce310bac49350f5c1e8c8f4`;
that digest identifies this run and is not a promise of cross-platform bitwise
reproducibility. The supplied checker and source acquisition are not
independently authenticated by this account, and the tolerance does not prove
a general floating-point error bound. Predictions remain descriptive for the
retained EPD subset. Dataset attribution and reuse conditions are described in
the [original study account](../RESULTS.md).

## Inspect a donor-removal scenario

For the captured Danish example, removing the selected nearest group
`neotoma:site:26220` changes the reconstructed nearest-site composition; the
largest absolute taxon-fraction change is exactly
`2631046331137217/18014398509481984` for the represented binary64 results.
Removing an unselected group, `neotoma-site:13338`, leaves that nearest-site
result unchanged. This is a counterfactual reconstruction from captured inputs,
not another native producer run or a causal effect.

The existing account can inspect this target and the registered population
using the manifest from the completed replay:

```sh
MANIFEST_SHA=$(shasum -a 256 "$PWD/artifacts/nordic-contributor-replay/manifest.json" | cut -d ' ' -f 1)
PREPARED_ROOT="$(tail -n 1 artifacts/nordic-contributor-replay.log | jq -r '.replay.complete_stage_path')/workdir"
python -m bijux_pollenomics_dev.source_completion.nordic.represented_mixture_account \
  --source "$PWD/artifacts/nordic-contributor-replay" \
  --prepared-root "$PREPARED_ROOT" \
  --manifest-sha256 "$MANIFEST_SHA" --country DK --country FI --country NO \
  --checker "$REPRESENTED_MIXTURE_CHECKER" --tolerance 1/1000000000000 \
  --include-removal --target-country DK --target-site neotoma:site:3432 --target-bin 0
```

A removal is refused where fewer than two training groups would remain or no
strictly positive target-to-donor distance would remain. The account recomputes
the three baselines only when the remaining groups support the common fold. In
the replay above, 52 Norwegian removal scenarios have the first refusal for
each baseline method. These are separate from the 94 source-writer target/bin
refusals.

## Observed floating-point roundoff

The optional `--roundoff-checker "$OBSERVED_ROUNDOFF_CHECKER"` argument checks
the exact decomposition of the replayed host operation errors in addition to
the represented mixtures. On the same retained replay, the checker accepted
1,152 Danish, 20,880 Finnish and 52,032 Norwegian taxon error decompositions.
The largest operation-wise absolute bounds were approximately `1.34e-15`,
`1.88e-15` and `9.47e-16`, respectively, all below `1e-12`.

These are observed bounds for the captured binary64 operations and values. They
are not an a priori IEEE error theorem, a source-authenticity check, or an
uncertainty bound for pollen or vegetation estimates. Checker custody remains
with the caller.
