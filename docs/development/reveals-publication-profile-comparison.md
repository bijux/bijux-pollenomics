# Comparing publication REVEALS profiles

The publication-source profile corrects each site's counts for its own geometry
and PPE. With more than one available site, its regional point and uncertainty
come from 1,000 supplied site-bootstrap draws and accumulate unclosed adjusted
quantities before closure. Within a draw, each sampled site's closed vector is
weighted by its unclosed corrected total and its draw multiplicity; these weights
depend on the represented counts, geometry and PPE. Across draws, the reported
regional mean is the ratio of accumulated unclosed Qa, not the simple mean of
closed draw vectors. The source variance is calculated from the closed draw
vectors. The caller must supply the original site indices;
the indices alone do not prove independent or uniformly sampled sites. PPE is
fixed in this multisite bootstrap. With one available site it returns the individual source calculation without
site-bootstrap draws. The source profile preserves documented historical
single-site uncertainty and numerical limitations.

The single-site delta profile admits at most one site in a bin. Its point uses
that site's counts, PPE and geometry; uncertainty uses a first-order delta
approximation with fixed geometry, fixed-total multinomial count covariance and
full PPE covariance, assuming count and PPE uncertainty are independent. These
are assumptions, not evidence that a source followed those laws.

The comparison owner requires an explicit time-bin profile, one supported bin,
a declared physical group for each site and the source bootstrap law. It refuses
a duplicated declared physical group before calling the engine. The group
mapping is a caller premise; it does not authenticate physical identity or
independence. The equal-site mean of separately closed delta points is reported
only as a diagnostic, not as the source-profile estimator. Source and delta
input identity digests are retained. Supplied draws and source inputs are
captured sequentially, not as an atomic snapshot.

For one retained public author example, the optional grid-512 owner checks
16 source files against a manifest of exact upstream GitHub commits and hashes,
snapshots them into `artifacts/`, runs the pinned R formula with a declared seed,
and observes its actual 1,000 bootstrap draws. It compares all 31 regional
means and standard errors, all six supported sites' per-site means and standard
errors, and six-site support with the current Python consumer. It also runs
the delta profile separately for all six sites and records each site/taxon
source and delta mean and standard error in a local comparison table.
The source time lookup and bin edges bind the 100–350 BP window. It records input
hashes, watched engine and diagnostic source hashes, reference-output hashes
and runtime versions. The recorded Git revision is HEAD, not by itself proof
that every executed source byte matches that revision.
The R executable and runtime libraries remain caller-owned premises; the replay
is not an atomic filesystem snapshot. It does not establish physical-site
independence, historical full-study identity, source-use rights or independent
vegetation accuracy. No external archive is distributed by this code.

For an on-demand comparison from a checkout with the package sources available:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.reveals_profile_comparison \
  --repository "$PWD" --source "$GRID512_SOURCE" --output "$PWD/artifacts/grid512-profile-comparison"
```

The output must not exist already. Missing or changed source inputs and a failed
reference execution are reported as refusals; no comparison receipt is written.

The source test runs only when `BIJUX_REVEALS_GRID512_SOURCE` identifies the
pinned input directory and `Rscript` is available. Without the selected inputs
it reports an explicit skip. The hosted default runs the synthetic and refusal
controls; it does not claim that the external-source replay ran. Coordination
with supplied-draw semantics and crossed site/draw decomposition remains
separate from this conditional numerical comparison.
