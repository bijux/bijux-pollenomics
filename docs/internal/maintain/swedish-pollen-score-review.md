# Swedish direct-pollen score review

The Swedish direct-pollen comparison groups scored bins by their admitted
Neotoma site ID. Display labels remain metadata and do not determine the
weight of a group. New summaries identify this layout with
`site_grouping_schema: neotoma-site-id.v1`; retained historical summaries
continue to use their original label-keyed layout and are not rewritten.
The owner-aware layout uses `neotoma-site-id.v2` and withholds every dataset
belonging to the target physical site. It admits multiple datasets from one
owner only after reconciling disjoint native sample and analysis-unit rosters.

The report reviewer joins the represented prepared counts, frozen predictions,
scored taxon rows, per-bin losses and site summaries by their declared dataset,
site, bin, taxon and method. It recomputes MAE and Hellinger distance and checks
the reported ordering. Current v2 outputs must agree with the represented
calculation; the historical v1 route uses its documented narrow relative
comparison and refuses rankings too close to distinguish at that precision.
The scorer either reopens the declared native preparation or consumes an
explicit preparation and prediction snapshot issued by a qualified stage. It
checks dataset, sample and time support and hashes the same frozen prediction
bytes it scores. The four-site [source-bound comparison](../../../reports/science/pollen-reconstruction/swedish-frozen-prediction-scores/README.md)
retains separate archive and expanded rankings. The result remains a
prior-exposed observed-pollen comparison.

The retained report and its historical products remain at
`docs/report/pollen-reconstruction/swedish-direct-pollen/`. A fresh run writes
to a separate `artifacts/` location as described in that report; its results
must not replace the retained evidence without the repository's publication
and source qualification process.
