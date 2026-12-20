# Swedish count-transfer sensitivity

The represented three-site, 13-bin development input supports an exact
conditional MAE calculation. Each bin allows at most one transfer of a
nonnegative integer number of grains from one taxon to another at one site.
Every site/bin total, bin assignment, fixed geometry and nearest-donor choice
is preserved. Each changed site is recomputed in both its target and donor
roles. Each method's score is the mean absolute error across the same three
sites, 13 bins and 16 named taxa. Equal computed binary64 donor distances
are refused. Near ties and uncertainty in coordinates or geodesic calculations
remain unresolved.

The finite dynamic program maximizes the change to nearest-minus-training-mean
MAE at each cost and bin. The first strict reversal in the retained represented
inputs requires 189 transferred grains under this action model; all costs
through 188 are examined. A strict reversal is required: an exact tie is not
a reversal. Equal-gain witnesses use the first encountered action in the fixed roster
traversal; this does not claim that other optimal witnesses
are absent. The returned witness reports each affected bin,
dataset, taxon pair, count, row total and fraction. One reported row changes
119 of 307 grains. This is a stress scenario, not a plausible error rate or
an observation that any transfer occurred. A broader edit model, changed
roster, chronology, geometry, fitted method or support may change the result.

The same account reports stable binary64 Hellinger means over the same sites,
bins and full taxon support for the baseline and the MAE witness. Those scores
are not optimized or bounded by the MAE calculation. Pinned bytes identify
represented input snapshots; they do not authenticate physical specimens,
taxonomy, chronology, ecological truth or independent prediction accuracy.

Run a fresh on-demand account from the repository root, with the developer
package and scientific dependencies installed:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.count_transfer_account \
  --source docs/report/pollen-reconstruction/swedish-direct-pollen --budget 189
```

The solver is intended for trusted local inputs; runtime and memory grow with
the chosen bin, taxon and budget dimensions. It admits at most 13 bins, 16
taxa, 500 transferred grains, and nonnegative input counts and positive row
totals below 2^63. If no reversal appears within that
budget, the result reports an empty witness and the examined limit, rather
than asserting that no reversal is possible. This is a fresh computation and
does not replace any governed historical report.
