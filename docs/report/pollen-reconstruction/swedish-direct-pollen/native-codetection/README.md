# Native sample co-detection

The source-bound co-detection reader retains native taxon IDs, literal names,
reported counts and sample identities before pooling. On the retained three
Swedish datasets it checks 228 samples in 54 point-age bins and 221 native
ID/name pairs. Of 42,370 pooled-positive pair/bin identities, 35,352 have a
reported same-sample positive witness and 7,018 do not. In Bökesjön bin 1,
884 pooled-positive pairs have no such reported witness among five samples.

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.swedish_codetection \
  . --checker /path/to/pollen-codetection-checker --dataset 54001 --bin 1
```

The top-level sample, bin and pair totals describe the selected bins; an
unmatched selection returns an empty population. Samples are counted by
unique dataset/sample identity, and pairs by dataset/bin/taxon-pair identity.
`source_totals` retains the full cohort totals, while `selection` records the
requested filters. The formal checker covers the full source roster before
filtering; selected totals are reconciled by the host.

The reader checks source hashes and sample/bin ownership before the Lean
checker verifies the pair roster and reported witness IDs. Recorded zero cells
remain distinct from unreported cells. A missing reported witness is not
biological absence or evidence of non-coexistence; native IDs and names are
source concepts, and the point-age bins are not a chronology posterior.
Source decoding, bin assignment and executable identity remain outside the
formal proof.

This finite native-ID relation does not apply a target-taxon mapping or resolve
unreported source coverage. Broader denominator and native-identity admission
remain tracked in [#1048](https://github.com/bijux/bijux-pollenomics/issues/1048)
and [#1369](https://github.com/bijux/bijux-pollenomics/issues/1369).
