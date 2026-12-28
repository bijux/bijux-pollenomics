# Conditional uncertainty on author example sites

The [source-bound result](report.json) uses the released LandClim II author
example's grid 512, 225 BP midpoint window. The six sites with source pollen
in that window are BROADOWN, HANGINGS, HARESDOWN, LOBBSBOG, WINDMILL and
WINNEYS. Their source radius values span 10–200; the calculation passes those
static values as metres to the source-compatible lake deposition function.
The [raw-to-prepared replay](../../source-relations/landclim/author-example-taxon-support/README.md)
has already reproduced all six selected prepared files byte-for-byte from
source raw rows. The report hashes the selected author files, 31-target PPE
and covariance tables, crosswalk, site list, lineage receipt and calculation
code. Its SHA-256 is
`7da46aa0ca1c17b6915f6ee99e51c4911632472a244aefdc1a62828f1d4c41d4`.

The **ten taxa with positive prepared counts at every selected site** form an
exploratory closed subcomposition. Their site totals are 289, 293, 2,223,
2,786, 4,251 and 562 counts, respectively: 10,404 selected counts out of
10,747 on the author's full 31-target axis. Every selected site/taxon cell
is positive; no formatter-inserted zero is represented as an observed absence.
This selection was made after reading the example counts. Its denominator is
the sum of these ten taxa within each site/window, not the source's complete
pollen-counting denominator or total vegetation cover.

The reviewed fixed-site profile treats each site's selected count total as a
conditional multinomial draw and propagates the source PPE covariance. The
[joint draw identities](draws.json) retain 1,024 paired site bootstrap rows,
one multinomial count draw per original site and one shared positive PPE vector
per replicate. The PPE vectors use a lognormal distribution moment-matched to
the source mean/covariance; the selected source covariance has zero off-diagonal
entries. The [closed cover draws](cover-draws.csv) and both reported means and
standard errors are fractions on the ten-taxon axis. For example, Cyperaceae
has fixed-site SE 0.014250 and joint SE 0.121566; Poaceae has 0.011599 and
0.101076. The difference reflects site selection under this declared
bootstrap, not an estimate of vegetation accuracy. Six source sites are too
few for a broad population interval.

The source site's historical basin outline, radius changes, independent
vegetation truth and chronology uncertainty remain unverified. The author
example's numeric radius is a fixed method input, not an admitted
age-specific Nordic lake geometry. This result certifies a conditional
calculation on a deliberately restricted source example. It does not replace
the original 31-taxon author result, claim corrected parity with historical R
standard errors, or admit Swedish or four-country LRA predictions.

Replay into `artifacts/` and compare all governed outputs byte-for-byte:

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  MKL_NUM_THREADS=1 .venv/bin/python \
  docs/report/method-certification/author-site-uncertainty/replay.py \
  --source-root /path/to/landclim/author-reference --repository . \
  --output artifacts/jobs/author-site-uncertainty/replay
for name in report.json draws.json cover-draws.csv; do
  cmp "docs/report/method-certification/author-site-uncertainty/$name" \
    "artifacts/jobs/author-site-uncertainty/replay/$name"
done
```

### PPE moment qualification

Run the current qualification against the same author release. It checks all
13 source members and the ten labelled PPE moments before the maintained
replay runs. The resulting 1,024 draw rows and cover rows must match the
retained files byte for byte. The command writes a separate qualification
under `artifacts/`.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  MKL_NUM_THREADS=1 .venv/bin/python -m \
  bijux_pollenomics_dev.source_completion.method_certification.author_site_ppe_qualification \
  --source-root "$AUTHOR_REFERENCE" --repository . \
  --output artifacts/author-site-ppe-qualification
```

For a Gaussian vector $Z$ with mean $m$ and positive semidefinite covariance
$G$, write $Z=m+LU$ with $LL^\mathsf{T}=G$ and independent standard normal
coordinates in $U$. Completing the square in each normal integral gives
$\mathbb E[e^{t^\mathsf{T}Z}]=e^{t^\mathsf{T}m+t^\mathsf{T}Gt/2}$. Taking
$t=e_i$ and $t=e_i+e_j$ derives the candidate transform from PPE means
$\mu_i$ and covariance $C_{ij}$,
$G_{ij}=\log(1+C_{ij}/(\mu_i\mu_j))$ and
$m_i=\log\mu_i-G_{ii}/2$. Each logarithm needs a positive argument and the
transformed Gaussian covariance must itself be positive semidefinite.
For example, unit means and unit variances with covariance $-3/4$ give a valid
PPE covariance matrix and positive log arguments. The Gaussian matrix has
diagonal $\log 2$ and off-diagonal $-\log 4$, so one eigenvalue is $-\log 2$.

The retained author covariance is diagonal on this panel. Every transform
argument is at least one. Poaceae is the unit reference in this table and
remains exactly one in every replayed draw. Each replicate uses one PPE vector
across all selected sites, including repeated site selections. A common positive
scale cancels in normalized cover when it multiplies every PPE on the same axis.
That identity leaves relative PPE covariance and the shared-vector draw rule
intact. For coupled inputs the qualifier encloses each exact log
and verifies the active covariance block using rational pivots after allowing
for the maximum row error. Equal Gaussian factors retain their shared null
directions. Unresolved covariance boundaries are refused.

For the first retained BROADOWN draw, hold the count draw, deposition and
the other nine PPE means fixed. Betula cover has the form $a/(a+bX)$ for
positive $a$ and $b$. With Betula mean $\mu$, variance $v>0$ and
$d=\mu/2$, the two-atom law puts mass at $\mu-d$ and $\mu+v/d$ with
weights $v/(v+d^2)$ and $d^2/(v+d^2)$. These weights give mean $\mu$
and variance $v$. A second law assigns half its mass to $\mu$ and half to
the same construction with variance $2v$. Its mean and variance are also
$\mu$ and $v$. The qualification evaluates both expectations by rational
arithmetic from the represented source numbers. They are approximately
0.0030686423 and 0.0030684954. The range describes these two declared laws on
one fixed author draw. Empirical law selection and Swedish parameter
qualification remain separate.

For the positive-normal rejection model, a nondegenerate normal coordinate
conditioned to exceed zero has a continuous density with a positive limit
at zero. Its density is bounded below by some $c>0$ on $(0,\epsilon)$,
so its reciprocal expectation is at least
$c\int_0^\epsilon x^{-1}\,dx=\infty$. This also holds under whole-vector
positive rejection for a full-rank Gaussian. On a compact box with all
other coordinates strictly positive, the joint density stays bounded
below as the focal coordinate approaches zero. A deterministic positive
coordinate instead has a finite reciprocal. With finite positive PPE and
nonnegative corrected count terms, at least one of them positive, each
normalized cover fraction lies in $[0,1]$ and is integrable. The author
replay above uses the explicitly qualified lognormal law.

### Crossed site-roster and paired-draw variance

The crossed account uses every six-slot bootstrap roster from the same
six author sites. Its 462 multisets carry their exact ordered-slot
multiplicities, which sum to $6^6$. Each roster is paired with all 1,024
saved count/PPE events at equal empirical weight. The shared PPE vector
and all native site count draws stay together within an event. Repeated
roster slots reuse their original site's geometry and count draw. The
maintained calculation sums deposition-corrected counts before applying
the shared PPE and closing the ten-taxon vector.

The exact finite-product decomposition accounts for the variation due
to the roster, the paired draw and their interaction. The roster
component is **98.56%** for Cyperaceae and **26.12%** for Cerealia.t.
The archived 1,024-row paired replay is preserved separately. If its
observed roster frequencies are used as the site marginal of a second
cross, the roster shares are **98.59%** and **27.07%**. That is a
sensitivity to changing the roster law for this author example. Both
accounts remain conditional on grid 512, the 225 BP window, the retained
site IDs and static geometry. The count/PPE coupling within each saved
event, regional contributor independence and the applicability to other
sites have separate scientific requirements.

Build the governed `crossed-variance-checker` in the formal workspace.
Then run the source qualification and crossed account with the
authorized author-reference input. The output under `artifacts/` retains
the pair identities, roster weights, exact represented variance
components and checker identity.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  MKL_NUM_THREADS=1 .venv/bin/python -m \
  bijux_pollenomics_dev.source_completion.method_certification.author_site_crossed_variance \
  --source-root "$AUTHOR_REFERENCE" --repository . \
  --checker "$CROSSED_VARIANCE_CHECKER" --output artifacts/author-site-crossed-variance
```

<!-- scientific-account-route:begin -->
## Scientific verification and limits

Numerical/method correspondence reader: source assumptions and historical/independent accuracy acceptance remain separate.

**Supported claim.** The retained grid 512 example at 225 BP propagates selected-count, site-resampling and shared positive PPE draws for six sites and ten prepared taxa, conditional on fixed chronology, geometry and transport.

**Unsupported claim.** It supplies no historical source-R parity, calibrated field coverage, scientific admission of all 31 author targets or independent vegetation accuracy; shared author lineage is not independent evidence.

**Actual verification performed.** Executed the maintained author-site uncertainty replay on local main 1180a97d7d7356d0f7a6b05d116f342587861997 and an independent complete three-product observer; both native stages exited zero. All 13 original private input identities, six sites, ten taxa, selected counts and 1,024 joint draw rows were authenticated. Every typed scientific value matched the retained result, and draws.json plus cover-draws.csv were byte-identical. Only replay-code byte/hash metadata and the moved joint-draw module path changed.

**Remaining input or review.** Current-source replay and the stale report reference are reconciled. Scientific use still needs source parameter, age-specific geometry and chronology justification, rights and independent scientific review; this replay supplies no historical source-R parity or ecological accuracy.

**Cause category.** Current-source conditional uncertainty replay with exact retained scientific values and shared-draw identities; scientific applicability remains separately qualified.

**Consequence.** The 1,024-draw calculation now binds its actual current code provenance and reader reference. It remains conditional on the selected ten-taxon denominator and fixed chronology, geometry and transport, without a new field-accuracy or scientific-release claim.

**Precise next acceptance route.** Use the adopted source-bound report and unchanged stored draw products for the maintained paired author-site profile comparison; qualify any scientific application against its original source, chronology, geometry, rights and independent review requirements.

**Negative or refused result.** Targets without selected positive prepared support are not silently treated as measured absences. Missing historical R parity and ecological accuracy remain explicit false claims.

**Matched denominator.** One grid/window, six sites, ten selected taxa from 31 prepared targets; selected site counts 289,293,2223,2786,4251,562 sum 10,404 against full 10,747; 1,024 explicit paired replicates.

- [Retained qualification evidence: docs/report/method-certification/author-site-uncertainty/report.json](report.json) (SHA-256 `7da46aa0ca1c17b6915f6ee99e51c4911632472a244aefdc1a62828f1d4c41d4`).

- [Retained qualification evidence: docs/report/method-certification/author-site-uncertainty/draws.json](draws.json) (SHA-256 `84da401dc862452bc329d11df074d2c6d7353b3e34b223892b5fd6702fae4390`).

- [Canonical scientific account: reports/science/method-correspondence.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/method-correspondence.md).

- [Canonical scientific account: reports/science/publication-correspondence.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/publication-correspondence.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
