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
