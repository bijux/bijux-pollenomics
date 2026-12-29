# Swedish common-panel sensitivity

This conditional comparison re-closes the same selected taxon panel separately
for each retained site and age bin, then uses the two other sites as donors.
The nearest donor is selected using the current unrounded WGS84 distance owner;
the source test requires a unique nearest donor. For every nonempty panel with
positive denominators, exact rational counts determine within-panel MAE.
The search visits panels by increasing removed grain count and checks every
panel up to and including the first strict reversal. This establishes the
maximum retention among the represented 16-taxon panels, including ties in
retained total. The score reports exact retained-to-full fractions for every
site and bin. It does not evaluate panel frequencies as probabilities.

The generic scorer accepts caller-supplied counts and donor indices; its
return value alone is not source authenticated. `assess_retained` reads and
hash-checks each design/profile file once, and returns named panels with exact
per-site/bin retained fractions and donor identities. Its return is an on-demand
account, not a governed published report. The source test binds one snapshot each of the retained design, three prepared
profiles and saved scores by SHA-256. It checks roster, axis, coordinates and
all full-panel target/bin MAE and Hellinger results. The retained prepared
counts and their zero-fill convention remain premises; hashes are content
identities, not source authentication or independent observations. The
nearest-site and training-mean results are conditional on the admitted sites,
age bins and chosen panel. Removing a taxon changes the estimand. Exact
rational MAE is not a proof of binary64 or Hellinger arithmetic, chronology,
taxonomic equivalence or ecological accuracy. This work does not refit or
compare other prediction methods. Historical report outputs are unchanged.

## Source-qualified private replay

The private replay uses the published-license authority for frozen direct
pollen evaluation and requests only the original three dataset owners. It
reopens the approved observations, dates and source points, rebuilds the
prepared profiles and matches them to the frozen profiles in full. The 228
source samples supply the profiles for 39 scored site-bin combinations on 13
common 500-year calibrated BP bins. Both baseline methods withhold the entire
target physical site. The replay checks all 78 retained baseline score rows,
including their donor identities, sample effort and count denominators.

The full panel, Quercus deletion and Betula deletion each report parallel MAE
and Hellinger comparisons. The Quercus deletion reverses the strict MAE
ordering and leaves the Hellinger ordering unchanged. Applying a Quercus
mask to the full-panel losses with their original denominators retains the
original MAE ordering. Each target and donor must be reclosed before
evaluating a changed panel.

The certificate enumerates all 65,535 nonempty masks for denominator support
and records 1,351 undefined masks. At the Quercus witness retention threshold,
it checks all 8,130 masks, including equal-retention candidates. Exactly one
strictly favors the training mean. Each panel comparison uses exact rational
MAE and each named panel reports 39 retained-to-full count fractions. The
Hellinger summary uses binary64 arithmetic. The results describe a finite
sensitivity calculation on the prior-exposed cohort. The frozen zero-fill
convention applies to the represented matrix. Original terrestrial effort,
ecological absence and independent vegetation accuracy remain unverified.

Use the independently recorded Neotoma policy, public-response capture,
response directory and DOI metadata. Keep the two generated members private.
Record the manifest SHA-256 outside the generated tree for later verification.

```sh
uv run --frozen --package bijux-pollenomics-dev python -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_panel.delivery \
  --policy "$POLICY" --capture "$CAPTURE" --responses "$RESPONSES" \
  --doi-records "$DOI_RECORDS" --output artifacts/swedish-common-panel
```

For readback, use `--verify artifacts/swedish-common-panel` in place of
`--output`, together with `--manifest-sha256 "$ISSUED_SHA256"`. The reader
reacquires the source authority and rebuilds the complete evidence, including
the denominator census and frontier verdicts.
