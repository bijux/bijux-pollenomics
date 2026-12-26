# Nordic development-fold spatial separation

The retained Nordic development account compares candidate models under
country-stratified inner folds. This diagnostic asks a narrower retrospective
question: with the same represented sites, country/fold quotas, eligible
site-bins and candidates, what happens to the source selection when the folds
are changed to the supplied spatially separated assignment? It does not
change the maintained selection, certify an independent field evaluation, or
supply an extrapolation-error bound or post-selection interval.

Run the source-bound account with the repository's development environment,
the compiled `spatial-separation-checker`, and the Lean runtime available to
the executable:

```sh
python -m bijux_pollenomics_dev.source_completion.nordic.spatial_selection_account \
  --repository . --checker "$BIJUX_LRA_SPATIAL_SEPARATION_CHECKER" \
  > artifacts/nordic-spatial-separation-receipt.json
```

The account pins the retained report, ledger, prepared country inputs and
selected current producer files. Its receipt records the fold vector aligned to
lexicographically sorted site IDs and a SHA-256 digest of that sorted
site/record/group/country roster encoded as compact JSON. This positional vector
has meaning only against that pinned, unique roster. It refuses inconsistent site, record or
physical-group identities, changed country quotas, missing or duplicate trial
keys, and a winner tied within the declared numerical tolerance. For each
country it uses the maintained training and row-scoring **code objects** with
isolated globals for the selected fold assignment and score observer. The
observer checks the emitted trial against every actual scored prediction; its
receipt binds the trial key, fold, prediction fingerprint and score, and independently
recomputes each represented MAE from the actual prediction and counts. A second
receipt binds the actual per-bin training and test group rosters. Both designs
must reproduce the same 40,932 represented trial identities; the baseline
reproduces the retained scores within `1e-11` and its retained winner. Scores
are means of per-site mean MAE fractions, not an unweighted mean over all
trials. The represented Norway-held-out winner differs under the supplied
spatial design.

The experiment uses the maintained WGS84 centre-distance function and the
represented point coordinates. Each returned binary64 distance is converted
to its exact integer ratio with a shared denominator. For each outer country,
the host constructs the complete unordered graph of its represented training
sites and submits all candidate-fold edge distances to the actual Lean
checker. Lean checks that every cross-fold edge meets the supplied threshold
and that an edge at that threshold joins two sites in different folds. The
host checks the identities and unique group mapping, the source graph and the
threshold pair. The host supports at most 128 sites; the checker admits at most
8,192 edges and bounds represented integer distances. The represented source quotas place each of the three Swedish
sites in a different fold. Thus any competing assignment preserving those
quotas separates the chosen Swedish pair, so its minimum cross-fold distance
cannot exceed that pair's distance; the checked assignment attains it. The
Lean `checked_optimal` theorem states this upper argument conditional on that
quota premise and the host's graph/pair correspondence. Lean does not prove
source parsing, physical-site identity, WGS84 implementation accuracy or
completeness of a host-generated graph.

The baseline and alternative use the same keyed trial support. The changed
predictions and their loss differences are retrospective refits, not new
observations. A site identity is the represented source group, not independent
verification of physical field sampling. The original audit pinned earlier
versions of two producer files; this account runs and pins their current bytes
and does not requalify the historical runtime. Pinned bytes and the executable
are checked before and after the run; those endpoint reads are not an atomic
snapshot or a proof of all transitive runtime dependencies. The source's
Neotoma attribution and unresolved source-specific rights and scientific
admission remain as stated in the existing source account; this diagnostic
admits no source as an independently validated LRA input.

The current producer pin includes chronology default-assertion checks. The fold
account consumes only its baseline-method and taxon constants, country roster,
and digest helper; those definitions are unchanged from the preceding pinned
producer. A current replay records the current producer digest and does not
replace or authenticate a receipt from the historical producer.
