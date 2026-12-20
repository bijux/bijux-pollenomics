# Shared-productivity reconciliation

The retained Swedish common-panel and lake-panel reports each contain 45
complete grid/window comparisons and 30 explicitly refused windows. They use
Betula/Poaceae and Betula/Ulmus respectively; these are separate two-taxon
conditional panels. The analysis joins each saved Betula cover and named window
to the matching printed LandClim II taxon means on the same grid and TW index.
It does not replace missing members with zero, conflate the two cohorts, or
claim that LandClim is ecological ground truth. The source archive is Fyfe et
al. (2021), PANGAEA 937075, CC BY 4.0; the retained panel reports carry their
own source, citation and rights qualifications.

For a saved first-component share `q` and one positive multiplier `a` on its
PPE relative to the second taxon, the exact binary-panel model is
`f_a(q) = q / (q + a(1-q))`. The saved JSON binary64 `q` is interpreted as its
exact represented rational, and the printed archive values are interpreted as
exact decimal rationals before binary-panel reclosure. For each panel and grid,
the analysis constructs one tolerance below which two rows have conflicting
multiplier requirements, and one upper tolerance with a single explicit
positive multiplier fitting every selected row. The strict lower and feasible
upper bracket the infimum, including cases where an open-domain infimum is not
attained. The checker handles endpoint shares and open positive-multiplier
limits explicitly; zero-tolerance feasibility is reported as a refusal to
produce a strict lower certificate, not as an impossible fit.

Lean verifies the represented finite row roster, both comparison inequalities,
the selected lower obstruction, the positive multiplier and denominator, and
all upper-witness fits. Its lower theorem quantifies positive rational
multipliers. For the stated real model, every row inequality is linear in the
positive multiplier after multiplying its positive denominator; its finite
intersection has rational endpoints. A nonempty intersection either contains a
rational point or is a singleton rational endpoint. Thus the rational exclusion
also excludes a real point. This extension is mathematical reasoning, not a
Lean theorem over the reals or a verified Python-to-Lean refinement. The Python
host owns the source join and the rational encoding. The multiplier checker is
bounded to 128 rows and 512-bit fields; the transport checker admits up to
1,024-bit fields. Larger requests are refused.

With separately selected qualified source capsules, the maintained retained
account owner verifies native source and factor receipts and regenerates all
three pinned report objects for each panel. The analysis additionally rebuilds
each baseline from its named integer counts, deposition factors and PPE. To
match the maintained scalar owner, it first decodes each factor and PPE as
binary64 and then treats that float's shortest decimal rendering as an exact
rational. This is neither the original JSON decimal token nor the exact
binary64 rational. It checks the saved q
against that model within the existing account's `1e-12` baseline allowance and
runs a second set of compiled brackets on the weighted-source model itself.
This is not a new native producer execution. Let δ be the exact baseline
absolute difference and m the smaller distance of the two shares to either
endpoint. Since `f'_a(q) = a/[q+a(1-q)]² <= 1/[4q(1-q)]`, their transformed
shares differ by at most `δ/[4m(1-m)]` for every positive a. The host returns
this conservative uniform allowance per grid and full panel; the proof uses
real algebra and the finite source ratios, not a machine-checked real theorem.
Neither the baseline allowance nor this bound proves a binary64 execution error
at an altered PPE, authenticates the original field data, or establishes the
correct ecological response model.

The separate synthetic transport control uses two saved, named landscapes and
their same response vector. It replays the current reconstruction consumer and
compares its values to the retained synthetic cases at the stated `1e-12`
tolerance, and compares current transport factors at `1e-13`. The current
kernel source differs from the historical audit pin, so this is not presented
as a historical kernel replay. Each landscape can be calibrated separately,
but the checked strict cross-ratio inequality excludes a simultaneous fit
inside the declared positive lower error. Lean proves the finite natural-number
cross-ratio identity and obstruction; the host binds the saved factor and
case identities. The analogous real-arithmetic implication is not Lean-checked.
This synthetic counterexample does not decide which transport model is correct.

Source, selected loaded owners and checker bytes are compared at endpoints;
these checks are not an atomic snapshot and do not authenticate dynamic
libraries or source truth. The optional external capsule is kept separate from
the repository and is not included in this change. A successful report-only
run does not establish the stronger qualified-account status.

Run the report and synthetic controls with built checkers:

```bash
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.shared_productivity \
  --multiplier-checker "$PWD/formal/.lake/build/bin/shared-productivity-checker" \
  --transport-checker "$PWD/formal/.lake/build/bin/shared-transport-checker"
```

Supply `--qualified-source-root` for the stronger retained-account replay; it
must name a separately qualified source store. The command writes no source or
report files and returns represented bounds and source/checker receipts as JSON.
