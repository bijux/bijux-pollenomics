# Swedish repeat-dataset source review

This private source review compares every Swedish-assigned site represented by more than one dataset in the pinned source register. It retains dataset, collection-unit, sample, depth, chronology, variable and source-method identities before making a conservative pooling decision. A shared locality or matching count vector does not prove a shared physical core, a replicated observation or an independent environmental event.

The retained register contains five such sites, ten datasets and 469 source samples. For Storasjö, datasets 54004 and 54005 retain all 154 sample IDs at 77 equal reported depth labels, with matching literal pollen vectors. Under source chronology 38424 each dataset has four literal source points in the 0–350 BP audit window. This is a source-label comparison, not a chronology selection or independent-core finding. One representation per pool prevents the parallel source records from doubling their contribution until physical independence is established. The two source collection units at Krageholmssjön remain separately inspectable.

The maintained Neotoma source profile documents centimetres for the relevant depth fields; any contradictory explicit source unit is refused. Equal source labels do not establish an offset or align physical horizons. Matching whole pollen vectors within or across profiles are review leads, not proof of duplication, independent counting or transcription error. Source method metadata are compared only when their source-specific private permissions and correspondence are established. Unavailable chronology or counts remain blocked rather than becoming zeroes.

## Private evidence and reproduction

With the registered source snapshot and independently retained source authority available, a complete checkout with its locked developer environment can run:

```sh
python -m bijux_pollenomics_dev.source_completion.repeat_datasets.delivery \
  --repository . --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --authority "$SOURCE_AUTHORITY" --capture-sha256 "$CAPTURE_SHA256" \
  --output artifacts/swedish-repeat-dataset-review
```

The output must be a new directory below `artifacts`. `repeat-dataset-decisions.csv` and `depth-overlap.svg` preserve all source pairs, labelled depth axes and matching or unresolved observations. `source-comparison.json` retains the complete registered sample roster, source-use decisions, literal endpoint checks and source input identities; `manifest.json` records the command, revision and output hashes. These are private products. Source attribution and licence conditions remain in the source authority records; no public release is conferred.

A synthetic core-splice control preserves both raw sample identities while contributing one explicitly mapped physical horizon. Conflicting units or unknown offsets refuse the splice. For the real sources, physical-core correspondence, offsets, splice boundaries and hiatus evidence remain unresolved; no combined physical sequence is published. Within-basin comparisons of local open land and cereal cover require separately qualified local results and physical independence. That post-fit follow-up consumes the local reconstruction work and is not inferred from matching source records here.

The literal point audit uses a half-open 0–350 BP window and does not combine alternative chronologies. It is not a full chronology uncertainty calculation, a fitted vegetation model or a source-pooling authorization. All reported totals are specific to the identified register and source edition; a changed source requires a new reconciliation.
