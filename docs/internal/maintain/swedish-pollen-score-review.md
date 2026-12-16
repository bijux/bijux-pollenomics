# Swedish direct-pollen score review

The Swedish direct-pollen comparison groups scored bins by their admitted
Neotoma site ID. Display labels remain metadata and do not determine the
weight of a group. New summaries identify this layout with
`site_grouping_schema: neotoma-site-id.v1`; retained historical summaries
continue to use their original label-keyed layout and are not rewritten.
Different datasets assigned to one site ID are refused by the current fixed
roster rather than silently combined.

The report reviewer joins the represented prepared counts, frozen predictions,
scored taxon rows, per-bin losses and site summaries by their declared dataset,
site, bin, taxon and method. It recomputes MAE and Hellinger distance and checks
the reported ordering. Current v2 outputs must agree with the represented
calculation; the historical v1 route uses its documented narrow relative
comparison and refuses rankings too close to distinguish at that precision.
The review checks the bytes it is given and their internal relationships. It
does not independently reconstruct the prepared counts from raw Neotoma data,
authenticate source custody, establish physical-core identity, or turn this
prior-exposed direct-pollen comparison into independent vegetation validation.

The retained report and its historical products remain at
`docs/report/pollen-reconstruction/swedish-direct-pollen/`. A fresh run writes
to a separate `artifacts/` location as described in that report; its results
must not replace the retained evidence without the repository's publication
and source qualification process.
