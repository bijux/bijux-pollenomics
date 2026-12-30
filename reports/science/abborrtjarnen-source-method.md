# Our Abborrtjärnen source-method decision

We compared the published core method with the later Neotoma, PANGAEA and
LandClim records to decide which inputs we can actually use. We retain their
matching evidence and their unresolved differences separately. We have not
admitted this core to a Swedish LRA reconstruction.

In the original study, [Giesecke (2005)](https://doi.org/10.1007/s00334-005-0070-2)
reports the Abborrtjärnen pollen percentages on a terrestrial-pollen-and-spore
sum excluding aquatic taxa and *Sphagnum* spores. Radiocarbon results were
calibrated with IntCal98 and BCal; the paper used PSIMPOLL 4.10 to fit a
four-term polynomial through the calibrated dates. The paper warns that
alternative interpolation choices materially affect sample ages between dates.
The publisher identifies the article as volume 14, pages 133–147. An
[author-uploaded full text](https://www.researchgate.net/publication/226533995_Holocene_forest_development_in_the_central_Scandes_Mountains_Sweden)
provides the methodological details.

We assign these choices to the **2005 publication**. The later Neotoma/EPD record
selects chronology `EPD 1`, a linear interpolation through six calibrated
controls and a core top; its 107 sample ages have no retained uncertainty
bounds. The [control comparison](../../docs/report/source-relations/neotoma/abbo-age-controls/README.md) matches the
six radiocarbon lab/depth/age/error controls to PANGAEA. The Rootsi `ABB.xls`
age labels differ from Neotoma's across the sequence and do not declare their
unit or model. No source establishes that either later export selected the
published polynomial.

The qualified control producer now reproduces the complete retained report from
the October 2026 provider capture. The [tested reproduction route](../../docs/report/source-relations/neotoma/abbo-age-controls/README.md#reproduce-the-control-comparison)
is an attributed local noncommercial source check. Original acquisition history,
sample uncertainty and broader input/use decisions remain unresolved.

We also joined the [LegacyAge 1.0 depth estimates](../../docs/report/source-relations/neotoma/legacyage-chronology/README.md)
to all 107 ABBO Neotoma sample depths. Its AWI Bacon chronology is a separate
published age model. The LegacyAge mean differs from the Neotoma point age by
−362 to +25 years (median −16); every point age lies within its matched S5
95% range. These comparisons support a new age-aware sensitivity study, not
the age vector used in the 2005 paper, the Rootsi workbook or LandClim.

We ran that separate [interval-contained observed-pollen sensitivity](../../docs/report/pollen-reconstruction/age-interval-sensitivity/README.md)
on the previously exposed three-site Swedish development cohort. Eight ABBO
samples have their entire reported LegacyAge 95% range within one of four
shared 500-year bins. Four fixed methods scored the same 12 site-bin targets
per method; the site-macro inverse-distance-squared MAE on matched support
changed from 0.060058 to 0.059762. The other two sites retained Neotoma point
ages. This sparse 16-label direct-pollen comparison does not supply an LRA
input, a joint chronology posterior or an independent accuracy estimate.

## One chronology across the four frozen prediction bins

We next asked whether **one supported age allocation for all 107 samples**
could change the ranking of the four frozen predictors across bins 3, 4, 5
and 9 (1500–2000, 2000–2500, 2500–3000 and 4500–5000 native BP).
The score is the equal-bin mean of each bin's mean absolute fraction error
over the same 16 pollen taxa. Counts, predictions and training identities
are fixed; only target ages vary within the retained LegacyAge marginal
intervals, subject to nondecreasing ages with depth and equal ages at tied
depths. Samples in the gaps and outside the four bins remain constrained.

The [joint sensitivity result](chronology/abborrtjarne-joint-prediction-age-sensitivity.json)
contains **123,480 compatible nonempty membership configurations**, rather
than the 6,050,520 combinations obtained by freely combining the single-bin
blocks. Every compatible configuration has positive closed-16 counts in all
four bins. Nearest-site has the lowest equal-bin MAE throughout; the strict
order is nearest-site, CLR RBF ridge, inverse-distance-squared, training mean.
None of the six paired differences reaches zero or reverses sign.

| Frozen predictor | Lowest equal-bin MAE | Highest equal-bin MAE |
| --- | ---: | ---: |
| Nearest-site | 0.0650948552 | 0.0690389706 |
| CLR RBF ridge | 0.0725214918 | 0.0765587676 |
| Inverse-distance-squared | 0.0745906520 | 0.0789822603 |
| Training mean | 0.0747267503 | 0.0791202892 |

These displayed endpoints are rounded; the result retains exact rational
scores, all six paired ranges and 13 complete attaining age vectors. For
example, nearest-site minus CLR ridge ranges from −0.0078126593 to
−0.0072267899 on shared age allocations. Separate marginal method ranges
alone do not establish this paired result. Each retained vector preserves
five negative young ages; none is clipped to zero. The earlier
[single-bin analysis](chronology/abborrtjarne-frozen-prediction-age-sensitivity.json)
answers a different question: CLR ridge wins bin 4 separately, while
nearest-site wins the other three bins. This four-bin equal-weight score
also differs from the three-site, 12-target site-macro comparison above.

The maintained [joint consumer](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_age_support/depth_order/abborrtjarne_joint_prediction_sensitivity.py)
ran at Git revision `3344c0d78fdfd7aca5d4f3cf171ffd50be1e0282`, using the
four input identities recorded in the result, in 1.859 seconds. From the
repository root, its command is:

```sh
python -B -m bijux_pollenomics_dev.source_completion.pollen_age_support.depth_order.abborrtjarne_joint_prediction_sensitivity \
  --repository "$PWD" \
  --output "$PWD/artifacts/science/abbo-joint-prediction-sensitivity/report.json"
```

The algorithm's exact membership and scoring contracts passed the complete
998-case depth-order test scope, including independent exhaustive rational
toy cases. A separate standard-library calculation rejoined all 107 samples
and 2,121 literal pollen measurements, checked every retained age vector and
its half-open bin memberships, and reproduced all 52 pooled vectors and
scores plus the 20 endpoint claims without calling the new algorithm.
That check confirms the saved witnesses; global sharpness depends on the
qualified exhaustive algorithm, rather than a second full study run.

This is exploratory sensitivity on a previously exposed development target.
Membership configurations are not independent observations or probability
draws, and marginal 95% supports plus monotonicity do not supply a calibrated
joint 95% chronology. The result establishes neither a new reference epoch,
historical age model, field accuracy, analytical-use permission nor ABB LRA
admission. No model was refitted or selected from these outcomes.

We did **not** treat the paper's percentage definition as a measured denominator
for Neotoma sample `173174` or a LandClim REVEALS taxon subtotal. Its 23 pollen
NISP observations total 1,206, including four `Indeterminable` grains; six
nonpollen observations total 57. The source does not supply a reviewed
per-sample denominator or a LandClim-eligible taxon mask. `E(T500)` in a
different palynological richness analysis is a rarefaction target, not this
sample's raw count. No fixed count of 500 or Bacon chronology is admitted as
the historical LandClim input.

We checked the 2005 paper's statement that at least **1,000 pollen grains and
spores** were counted in nearly all samples. This is a counting target, not an exact count
for sample `173174`. A bounded calculation from the retained Neotoma raw
dataset `19913` (sample depth `650` in the source's unstated unit, matching
PANGAEA `6.50 m`) applies the paper's stated exclusions:

| Source count group | NISP | Treatment in calculated candidate |
| --- | ---: | --- |
| All pollen observations | 1,206 | Start |
| Aquatic pollen: *Nuphar* 1, *Nymphaea alba* 4 | 5 | Exclude |
| Nonsphagnum spores: *Equisetum* 1, *Lycopodium annotinum* 1, monolete Polypodiophyta 16 | 18 | Add |
| *Sphagnum* spores 20, *Pediastrum* colonies 13, *Pinus* stomata 6 | 39 | Outside this pollen-and-spore sum |

We calculated a **candidate of 1,219** (`1,206 − 5 + 18`) if four
`Indeterminable` pollen grains were included, or **1,215** if they were
excluded. The paper does not resolve that four-grain treatment for this
export. These are source-label calculations, not an author-confirmed
percentage denominator, a fixed 500-grain count, or a REVEALS taxon subtotal.
The input is `data/neotoma/raw/neotoma_pollen_dataset_downloads/part-004.json`,
SHA-256 `d96046c88b497ba07082120e446fecacad0d9b5533d8960bdbc03811976ea435`;
the [core comparison manifest](../../docs/report/source-relations/neotoma/abbo-core-identity/manifest.json) pins
the same bytes.

Separately, we checked the retained [author taxonomy lookup](../../docs/report/source-relations/neotoma/author-taxonomy-mass/README.md)
(SHA-256 `3a745f9b7606e5d0b59feaba2683b930c8d3990e4810f8217b69160a29a1b507`).
It assigns **1,190 of 1,206 pollen NISP** in this Neotoma sample to **13**
LandClim author targets. It labels the remaining **16** grains excluded and
leaves none unmapped. This is a sample-level source-lookup partition of pollen
only. It neither includes the nonsphagnum spores in the 2005 percentage
candidate nor establishes the time-window pooling, historical input revision,
or reviewed REVEALS denominator for the LandClim ABB sequence.

Our [core identity lead](../../docs/report/source-relations/neotoma/abbo-core-identity/README.md) supplies Neotoma
dataset `19913`, site `13338`, collection unit `ABBO`, sample `173174`, and
LandClim II site metadata row 968 for sequence `ABB`. The [native count
comparison](../../docs/report/source-relations/neotoma/abbo-native-correspondence/README.md) matches 107 depths and
2,183 explicit same-label count pairs across the two exports. These are
strong series correspondence, while physical-core identity, historical basin
geometry, selected LandClim chronology, complete taxon/PPE mapping, and
analytical-use rights remain unresolved. The LandClim row's 98 m **site**
radius and the PANGAEA 3 ha area do not establish an age-specific basin
radius. No ABBO LRA reconstruction is admitted.

We checked the [LandClimII method](https://essd.copernicus.org/articles/14/1581/2022/):
it uses a source-reported lake radius where possible and otherwise derives a
radius from measured area under a circular-shape approximation. For **3 ha**,
`sqrt(30,000 m² / pi) = 97.7205 m`; a circle of radius **98 m** has area
`3.0172 ha`. Thus the PANGAEA event area and LandClim site-radius values are
numerically compatible at their reported precision. This does not establish
that the LandClim `ABB` radius was derived from that event, that either value
describes the basin at every sample age, or that a circular ABB source profile
has been approved. The paper's 3 m/s wind, 100 km regional extent and neutral
atmosphere are named LandClimII REVEALS settings, not missing ABB core evidence
or automatically transferable LOVE parameters.

## Original recorded zeros and the current sparse five-taxon panels

We compared the retained [Giesecke (2010) ABBO count table](https://doi.org/10.1594/PANGAEA.738429),
archived from EPD on 11 May 2010, with the current Neotoma/EPD
[dataset 19913](https://doi.org/10.21233/2vzb-bg61). This is a separate source
comparison from the Rootsi workbook check above. The
[declared protocol](abborrtjarnen-source-counts/protocol.json) was committed
before numeric table reading. It uses five original count columns, not the
whole 94-taxon matrix, and makes no chronology or vegetation calculation.

All **107 original rows** bind uniquely to the **107 native samples** after
exact decimal multiplication of original metre depths by **100**. There are
no duplicate or unmatched depths. Across **535 five-taxon slots**, all **527
explicitly reported native counts agree exactly** with the original table.
Only after that complete shared-count check did we examine the eight absent
native cells: each has an **explicit numeric zero** in the original source,
comprising **five Juniperus-type, two Cyperaceae and one Poaceae** cells.
There are no blank, invalid or conflicting original tokens in this five-axis
comparison. These are recorded count zeros; neither missing native records
nor blank cells were converted to zero, and a zero grain count is not proof
of biological absence.

The original columns retain their full names and EPD comments: in particular,
`Juniperus communis` has comment `Juniperus-type`, `Pinus sylvestris` has
`Pinus diploxylon-type`, and `Poaceae` has `Gramineae`. Numeric correspondence
does not establish new species-level equivalence or a reviewed PPE transfer.
The table declares depth in metres and counts as `#`; current observations
declare `NISP`, while the native depth unit remains unstated. The exact depth
relationship is evidence of export-series correspondence, not independent
measurement or physical-core identity. PANGAEA's elevation start **387 m**
and end **6.5 m**, and Neotoma's altitude **374 m**, remain separate metadata.

The calculation and independent check both exited zero at Git source
`efcae7412f3ef345fd2c16472f8803ac1b0c8589`. The calculation took **0.182657 s**
with peak RSS **28,704,768 bytes**; the independent Fraction-based source
checker took **0.241958 s** with peak RSS **38,764,544 bytes**. It reconstructed
all 107 depth owners, 535 slots, 527 reported comparisons, eight absence
counterparts, five morphological comments and three input identities. Both
were within their **60 s / 512 MiB / 16 KiB** limits. The source/comparison
controls passed 32 cases, six additional mutable-input/HEAD/protocol guards
passed, and the independent checker passed 33 controlled cases. No model was
fitted, saved-age row consumed, source measurement changed or value imputed.

The original table is **43,894 bytes**, SHA-256
`ee4671277fc4120c65f6fe4fa19fb1d302167e419d5419a55287d09c226ab154`.
The local compact result is **8,507 bytes**, SHA-256
`426ee3cc7844a1c2a5c0564ca59a64b37d29b46755d649fe04f769a1367886d2`.
It remains under `artifacts/method-certification/abborrtjarnen-source-counts/native-run/`,
with exact execution facts in the adjacent `native-execution/` directory;
the independent receipt is under
`artifacts/raa-reconciliation/abborrtjarnen-source-counts/`. Native original
tables and individual candidate-cell exports are not reproduced here.

To repeat only the source comparison, using the unchanged external inputs
and an absent artifact destination:

```sh
PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 \
  PYTHONPATH=packages/bijux-pollenomics-dev/src \
  .venv/bin/python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.abborrtjarnen_source_counts \
  --repository . --source-root /path/to/external/source-store \
  --output artifacts/abborrtjarnen-source-counts/reproduction/result.json
```

The original source declares **CC BY-NC 3.0**. This comparison is local
noncommercial scientific source work, with attribution to Giesecke, EPD and
PANGAEA; current Neotoma terms do not relicense that archive. Its numerical
correspondence is not independent vegetation evidence or authority for a raw
table release. The existing strict native-only profiles remain unchanged:
they still report 99 complete five-taxon panels out of 107 and
[2,668 undefined joint-age rows out of 32,000](pollen-reconstruction/abborrtjarnen-age-ppe/README.md).
The eight original recorded zeros can support a **separately declared source
profile**, with their provenance and terms retained. They do not retrospectively
change those refusals, supply historical LandClim inputs, or admit the core
to a historical LRA reconstruction.

## Counting sensitivity for the recent two-taxon window

The named native ABB dataset 19913 has two source samples in `[0,100)` cal BP
under chronology 11516. Their Betula/Pinus sylvestris panel has **578/1,131**
grains: **1,709 selected grains** out of **2,421 reported pollen grains**,
with **712 outside the panel**. The calibrated point ages are 19 and 90 years
BP relative to 1950 CE; their source bounds are unreported. The retained
[host product](pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/manifest.json)
uses a declared 196 m lake diameter and a 100 km neutral-GPM extent. This is a
conditional basin scenario, not an admitted regional vegetation estimate.

A [frozen counting protocol](pollen-reconstruction/abborrtjarnen-counting-sensitivity/protocol.json)
uses the observed panel fractions as a plug-in multinomial law with fixed
effort 1,709, seed 7 and 10,000 draws. All **10,000 draws were valid**; the
retained [draws](pollen-reconstruction/abborrtjarnen-counting-sensitivity/draws.json)
carry their identities and fixed totals. The fixed-site first-order counting
covariance has diagonal **0.0001287744** and off-diagonal **−0.0001287744**
in fraction-squared units. Its eigenvalues are 0 and approximately
0.0002575489, and both rows sum to zero. PPE covariance was set to zero for
this counting-only calculation; it is not evidence that PPE is certain.

An independent exact binomial enumeration at the effective binary64
probability gives Betula mean **0.3324973431** and nonlinear variance
**0.0001287757606**. The sampled mean **0.3322665546** and variance
**0.0001318382579** are within the protocol's three Monte Carlo standard-error
criteria. The first-order delta variance differs from the nonlinear variance
by approximately **−1.33 × 10⁻⁹**. A small exact two-grain control has mean
`7/12`, while substituting a one-grain effort gives `1/2`.

The four counting, panel, kernel and physical replays require the same
conditional membership receipt. It is a generated artifact, not a bundled
source file. With a separately retained copy whose use is permitted, restore
it into a complete checkout before running the replays:

```sh
python -B reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/recover_membership.py \
  --input-root . --receipt /path/to/retained-membership.json
```

The command checks the copy against the retained membership digest and requires
both request entries to name that same identity. It refuses a different
existing destination. The receipt identifies Neotoma dataset 19913,
chronology 11516, samples 173174 and 173175, and the half-open 0–100 BP
conditional point-age window. A matching digest establishes byte identity, not
source truth, permission to redistribute, uncertainty bounds or historical
production membership. If the retained copy or permission is unavailable, the
replays remain unavailable; a digest cannot recover its bytes. The other
request evidence must also be present with its recorded identity. Counting
requires the recorded SciPy version (1.18.1 for the retained observations).

The counting replay also checks the historical dependency lock. If the
checkout lock has changed, stage the paths listed in the
[counting request](pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/request.json)
under a separate input root. Use `git show 8f941dcae03f48b8dd6feff5fb57905d2c1b7660:uv.lock`
for that root's `uv.lock`, and pass the root to `replay.py --input-root`.
The request validator checks every staged digest. Run the byte-exact replay
with the build declared in the [source product](pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/manifest.json).
A newer build can reproduce the count matrix while producing different draw
identities because the declaration includes the engine version.

The [replay](pollen-reconstruction/abborrtjarnen-counting-sensitivity/replay.py)
checks the source-bound product, observation-draw reader, fixed-total law,
seeded replay and exact enumeration against the retained
[summary](pollen-reconstruction/abborrtjarnen-counting-sensitivity/summary.json).
From a complete checkout with the LRA and host packages installed, run:

```sh
python -B reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/replay.py --input-root .
```

This is a fixed-total plug-in sensitivity, not a held-out prediction,
posterior predictive analysis, empirical interval coverage, total uncertainty
or validation against vegetation. It does not propagate chronology, PPE,
geometry, source selection or physical-model uncertainty. Missing age bounds,
parameter applicability, basin support, source-use conditions and qualified
scientific acceptance remain separate.

## Literal-panel support and sample sensitivity

The same `[0,100)` cal BP window admits the two native owners under both a
Betula/Pinus panel and a strict five-taxon panel. The five-panel counts are
**578 Betula, 31 Cyperaceae, 65 Juniperus communis, 1,131 Pinus sylvestris and
76 Poaceae**: **1,881 selected grains** of 2,421 reported pollen grains. The
[five-panel host product](pollen-reconstruction/abborrtjarnen-panel-support/five-panel-product/manifest.json)
reports 21.848%, 8.627%, 5.317%, 43.862% and 20.346% respectively on that
modeled closure. Its manifest SHA-256 is
`bc512d66f5b28897d7b81ec0c92026722de464dc2e6e06241d07cf58169dc478`.
Using the retained unrounded coefficients, re-closing Betula and Pinus from
the five-panel calculation agrees with the direct two-panel calculation to
within **1.12 × 10⁻¹⁶** in fraction units on the common owners. This is a
closure check, not an independent vegetation comparison.

The [source census](pollen-reconstruction/abborrtjarnen-panel-support/summary.json)
accounts for all 107 native owners under chronology 11516. One negative point
age falls outside the declared nonnegative grid. Of 25 windows, 22 are occupied
and three empty; **16 occupied windows** have a complete five-taxon panel for
every owner, while **six entire windows** are refused for eight absent native
measurements. The missing entries remain absent, not zero. The two-panel
support includes all 22 occupied windows; the
[window ledger](pollen-reconstruction/abborrtjarnen-panel-support/windows.json)
keeps each population and denominator separate.

The [leave-one-out ledger](pollen-reconstruction/abborrtjarnen-panel-support/leave-one-out.json)
contains 105 labeled two-panel subset calculations across the multi-owner
windows and one singleton refusal. In `[0,100)`, omitting sample 173174 changes
the Betula fraction by **−1.534595 percentage points**; omitting 173175 changes
it by **+1.630332 points**. These are sensitivity calculations on deliberately
reduced sets, not full-window host products. The host reader refuses a request
that presents such a subset as the complete native cohort. The sole owner of
`[9700,10200)`, sample 173279, cannot be left out while retaining a positive
denominator.

### A pollen prediction tie on the same support

For those same folds, the separate [protocol](pollen-reconstruction/abborrtjarnen-panel-support/heldout-protocol.json)
fixes the two-taxon source, coefficients and scoring rules. The retained
[predictions](pollen-reconstruction/abborrtjarnen-panel-support/heldout-predictions.json)
were written before the separate [scoring pass](pollen-reconstruction/abborrtjarnen-panel-support/heldout-scores.json).
The source observations and fold identities had already been exposed by the
panel analysis; this is not an untouched confirmation cohort.

In each fold, an unrounded REVEALS inverse followed by the checked one-ring
forward calculation uses the same PPE and deposition factors. It reproduces
the direct training pollen proportions to within **1.12 × 10⁻¹⁶** in fraction
units across **105 scored folds**. The resulting Hellinger and count-conditioned
multinomial log-likelihood scores tie within numerical precision; the log score
omits the common combinatorial term and uses no pseudocounts. All 105 target
panels and predictions have positive counts/probabilities. The singleton remains
one explicit refusal, with no score. This algebraic tie supplies no evidence of
improved prediction, measured vegetation accuracy or a qualified basin.

The [replay](pollen-reconstruction/abborrtjarnen-panel-support/replay.py)
re-reads the native source, both host products and the retained ledgers; it
checks the current fixed-site consumer against independent Decimal closure,
the native missingness, the host's subset and zero-fill refusals, and the
prediction and score calculations above. From a
complete checkout with the host and LRA packages installed, run:

```sh
python -B reports/science/pollen-reconstruction/abborrtjarnen-panel-support/replay.py --input-root .
```

To witness the current replay's predictor boundary on these exposed cases,
pass an absent directory under `artifacts/` with `--ordered-output`. The
replay supplies each predictor only its training counts and fixed parameters,
closes 105 prediction records and a digest manifest, then opens the retained
score packet and checks each matching record before resolving that fold's
target. For example:

```sh
python -B reports/science/pollen-reconstruction/abborrtjarnen-panel-support/replay.py \
  --input-root . --ordered-output artifacts/abb-pollen-order-check
```

The trusted extractor has already read the previously exposed native source,
and the same process retains ordinary filesystem access. This witnesses the
current predictor interface and execution order; it does not establish that
the historical run or all participants lacked access to target observations,
nor does it provide tamper-proof storage. The records contain training counts
and remain subject to the source-use conditions.

These are conditional panel and selection comparisons, not source age
intervals, calibrated chronology uncertainty, complete vegetation cover or
measured accuracy. Basin, parameter and source-use qualification remain
separate; the public native source is not replaced with the separately scoped
original recorded-zero dataset.

## Comparing two conditional regional kernels

The same retained ABB point-age product also permits a numerical kernel
comparison for the 578 Betula and 1,131 Pinus sylvestris panel grains. The
other 712 grains remain outside that panel. Both calculations use the declared
98 m basin radius, 100 km cutoff, wind and public parameter values in the
[comparison protocol](pollen-reconstruction/abborrtjarnen-kernel-comparison/protocol.json),
but their geometric support is not identical.

| Conditional calculation | Betula cover on the two-taxon panel |
| --- | ---: |
| Source-compatible lake annuli and LOESS curve | 33.249403% |
| Same lake annuli with the direct GPM curve | 33.252412% |
| Circular receiving disk and centered land annulus | 33.291651% |

We separately ran the original DISQOVER 0.9.14 R `DispersalFactorK` and
`REVEALSinR` source functions on the same point-age request, lake diameter,
panel counts and neutral-GPM profile. Their Betula and Pinus factors were
`0.28559521866165871` and `0.23462048692637136`; the retained Python factors
were `0.28559521866165877` and `0.23462048692637136`, a maximum absolute
difference of about `5.6e-17`. R returned **33.249% / 66.751%** after its
three-decimal rounding, matching the retained Python product. The table above
instead shows the separately calculated unrounded composition.

This check sources two unmodified R files from the pinned archive and replaces
the random pollen and PPE samplers with fixed-input callbacks. It used R
4.6.2, not the earlier retained 4.6.0 package execution; it did not load an
installed DISQOVER namespace, recreate the 2007 simulation, or estimate
uncertainty. The two identical iterations are not independent samples. Wrong
fall-speed units and an unmatched taxon label both refused in the source
wrapper. To repeat the bounded check with R, `jsonlite`, `tar` and `shasum`
available, use a new absent destination:

```sh
mkdir -p artifacts/jobs
Rscript --vanilla \
  reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/source_reveals.R \
  . artifacts/jobs/abb-source-reveals
```

The [source comparison](pollen-reconstruction/abborrtjarnen-kernel-comparison/source_reveals.R)
checks the exact archive, source members, retained point-age request and two
numeric product hashes before and after the calculation. It writes the two
source files and a small result receipt to that destination. These checks are
not an atomic read or authentication of all R runtime dependencies.

Replacing the interpolated curve within the same source-style annuli changes
Betula by **+0.003009 percentage points**. The remaining **+0.039239 points**
combine differences in receiver geometry, discretization and cutoff
conventions; they are not a single geometry effect. In particular, the
source-style receiver annuli stop and normalize at 96 m, while the other
calculation averages the full 98 m disk. The source-style cutoff is evaluated
at each receiver annulus; the disk calculation uses a centered land annulus.

For the source-style calculation alone, a separate
[frozen interval experiment](pollen-reconstruction/abborrtjarnen-kernel-comparison/annulus-enclosure-result.json)
bounds the ideal direct-GPM integral at each of the same receiving points.
It retains the 2 m receiver weights, 96 m normalization and receiver-centered
100 km cutoff. At 0.125 m distance subdivision, the factor lies within
**0.28586694399182666–0.28603573960277105** for Betula and
**0.23490708133932531–0.23507689930903925** for Pinus sylvestris. The
corresponding ideal 2 m midpoint factors are approximately 0.2857239114 and
0.2347580377, below those bounds. The endpoint numbers are rounded outward.

The reader propagates these factor bounds through the two-taxon B1 equation
using exact rational arithmetic, with the retained counts and exact binary64
PPE values held fixed. Conditional on the saved factor enclosures, Betula lies
within **33.2422898400–33.2714329432%** and Pinus within
**66.7285670568–66.7577101600%**; these displayed endpoints are rounded
outward. The calculation encloses all pairs in the factor bounds without an
independence assumption. It describes the ideal integral, not a bound on the
source midpoint or LOESS output, historical basin geometry, or observed cover.

The [protocol](pollen-reconstruction/abborrtjarnen-kernel-comparison/annulus-enclosure-protocol.json)
fixes the exact binary64 input rationals, outward ball arithmetic and finite
work limits. Its [optional producer](pollen-reconstruction/abborrtjarnen-kernel-comparison/annulus_enclosure.py)
uses python-flint 0.9.0 with a pinned macOS arm64 wheel; it requires an
explicit local wheel, extracted package root and new artifact output, and a
120-second external supervisor. The wheel and its build flags have not been
independently audited. The usual reader checks the saved witness without
installing FLINT; those checks authenticate and check consistency, not the
interval arithmetic implementation. The experiment uses the attributed
public LandClim parameter source PANGAEA.937075 (CC BY 4.0), and no private
workbook. It bounds an ideal-real formula for the recorded binary inputs,
not production NumPy rounding or the separate centered-disk integral. The
remaining geometry and cutoff differences are not thereby decomposed.

To reproduce the interval on macOS arm64 with Python 3.12, place the pinned
`python_flint-0.9.0-cp310-abi3-macosx_11_0_arm64.whl` and its extracted
contents in `artifacts/a08-source-annulus-enclosure/`. The wheel must match
SHA-256 `025fd4e77f2cbbf40f63b9cd7571aad3803deb57aecd72e7c397480fe84921a0`;
the producer verifies the package files before import. With an external
120-second supervisor, run from a complete checkout:

```sh
python3.12 -I -S -B \
  reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/annulus_enclosure.py \
  --input-root . \
  --wheel artifacts/a08-source-annulus-enclosure/python_flint-0.9.0-cp310-abi3-macosx_11_0_arm64.whl \
  --flint-root artifacts/a08-source-annulus-enclosure/wheel-content \
  --output artifacts/abb-annulus-reproduced.json
```

The producer checks known package files but does not attest dynamically linked
libraries, wheel build flags or resistance to concurrent filesystem changes.
The wheel is available from the [python-flint release on PyPI](https://pypi.org/project/python-flint/0.9.0/);
it is not included in this repository.

A separate [centered-disk interval witness](pollen-reconstruction/abborrtjarnen-kernel-comparison/disk-enclosure-result.json)
uses the full 98 m receiver and the centered 98–100000 m land annulus. Its
0.125 m transition subdivision bounds the ideal direct-GPM factor within
**0.28746370685471653–0.28801085449875537** for Betula and
**0.23657090546367946–0.23719174982449990** for Pinus sylvestris. The
endpoints are rounded outward. The acceptance function increases, stays at
one, then decreases; the bound treats these regions separately and does not
apply a global monotonicity assumption. Its outer transition ends at
100098 m displacement, unlike the source-style receiver-centered cutoff.

With the same fixed counts and binary64 PPE, exact rational propagation gives
an ideal centered-disk Betula interval of **33.2462075902–33.3466510334%**.
The saved disk and source-style factor enclosures give a conservative interval
of **−0.0252253529 to +0.1043611933 percentage points** for disk minus
source-style Betula. Both displays round outward. This interval includes zero,
so these bounds do not establish the direction of the ideal contrast. It
covers all factor pairs without assuming independence, and compares different
normalization and cutoff conventions as well as receiver geometry. It does not
bound production floating-point outputs or establish historical basin shape.

The [separate protocol](pollen-reconstruction/abborrtjarnen-kernel-comparison/disk-enclosure-protocol.json)
and [optional producer](pollen-reconstruction/abborrtjarnen-kernel-comparison/disk_enclosure.py)
use the same attributed public LandClim parameters and pinned python-flint
wheel described above. The usual reader authenticates the saved result and
checks its exact expanded bounds, nesting and observed retained-factor
correspondence without importing FLINT. This is a consistency check, not an
independent proof of the Arb implementation or the production float result.
To repeat the bounded calculation, use the same verified wheel and 120-second
external supervisor with:

```sh
python3.12 -I -S -B \
  reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/disk_enclosure.py \
  --input-root . \
  --wheel artifacts/a08-source-annulus-enclosure/python_flint-0.9.0-cp310-abi3-macosx_11_0_arm64.whl \
  --flint-root artifacts/a08-source-annulus-enclosure/wheel-content \
  --output artifacts/abb-disk-annulus-reproduced.json
```

The two interval witnesses use different receiver weighting and cutoff
conventions. Their difference is not a geometry-only attribution, a complete
error decomposition, a historical replay or field validation.

An independent circle-overlap discretization places the disk's Betula value
between approximately **33.291281% and 33.292069%** when its factor bounds are
propagated in opposite directions. This bounds that geometric discretization,
not binary64 roundoff. The disk consumer's adaptive quadrature error is an
estimate, not a certified total error bound. The remaining difference is not
fully attributed, so this is a partial comparison rather than a completed
kernel-error decomposition. The [replay](pollen-reconstruction/abborrtjarnen-kernel-comparison/replay.py)
re-reads the source-bound host product and checks the existing lake, disk and
fixed-site cover consumers against the retained
[results](pollen-reconstruction/abborrtjarnen-kernel-comparison/result.json)
and [support limits](pollen-reconstruction/abborrtjarnen-kernel-comparison/support-limits.json).
From a complete checkout with the host and LRA packages installed, first
restore the exact tracked source files into a new directory under `artifacts/`.
The receipt and other request evidence above must already be present. This
Bash recipe requires the named Git commits and refuses an existing destination:

```bash
(
set -eu
set -o pipefail
mkdir artifacts/abb-kernel-frozen
git archive 597f844e4850d36cc95a1fd2e8ac8613120cea61 \
  packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/kernels.py \
  | tar -x -C artifacts/abb-kernel-frozen
git archive 4e8bcc7d2ecd3e9f15fcb1305bd0d2499993295b \
  packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional.py \
  packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/regional_inputs.py \
  | tar -x -C artifacts/abb-kernel-frozen
git archive HEAD \
  packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/loess.py \
  packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/rounding.py \
  reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/numerical/reconstruction.csv \
  reports/science/pollen-reconstruction/abborrtjarnen-counting-sensitivity/source-product/request.json \
  reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/protocol.json \
  reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/result.json \
  | tar -x -C artifacts/abb-kernel-frozen
python -B reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/replay.py \
  --input-root . --historical-source-root artifacts/abb-kernel-frozen
)
```

The reader checks every restored file against its pinned digest in the
[protocol](pollen-reconstruction/abborrtjarnen-kernel-comparison/loess-b1-protocol.json)
and refuses missing or changed bytes. It does not execute the historical files
or authenticate their historical runtime. If the checkout's current versions
already match every pin, the replay can instead run without
`--historical-source-root`. An incomplete Git history requires an independently
retained copy of the same pinned files; it does not justify changing the pins.

This comparison does not authenticate the basin, equate either geometry with
historical production inputs, or validate modeled cover against vegetation.
Source use, parameter applicability and qualified scientific acceptance remain
separate.


## Receiver radius and wind together

For the same conditional ABB point-age window, Betula and *Pinus sylvestris*
contribute 1,709 grains of the reported 2,421 pollen NISP. Crossing receiver
radii of 49, 98 and 196 m with wind speeds of 2, 3 and 4 m/s gives nine
finite fixed-site scenarios. Betula ranges from 28.72% to 35.86% of this
**two-taxon panel**, with 33.29% at 98 m and 3 m/s. These are prescribed
scenarios, not probabilities or estimates of total vegetation.

Five one-factor cases agree with the retained static-basin report: cover
differences are at most 8.6 × 10⁻¹³ and counting covariance differences at
most 3.9 × 10⁻¹⁶. The four combined cases add interaction contrasts relative
to the two one-factor effects: +0.219, −0.112, −0.227 and +0.118 percentage
points for (49 m, 2 m/s), (49 m, 4 m/s), (196 m, 2 m/s) and (196 m, 4 m/s),
respectively. This compares retained outputs; it does not replay the historic
execution. Neither these contrasts nor the adaptive quadrature error estimates
are uncertainty bounds.

The counting covariance holds the panel count fixed. A zero PPE covariance is
only a counting-only control; source SD versus SEM and cross-taxon dependence
remain unresolved, so this is not full uncertainty. Basin geometry, point-age
support, parameter applicability, source-use rights and qualified scientific
acceptance remain conditional. The frozen [protocol](pollen-reconstruction/abborrtjarnen-physical-sensitivity/protocol.json),
[results](pollen-reconstruction/abborrtjarnen-physical-sensitivity/result.json)
and [comparison](pollen-reconstruction/abborrtjarnen-physical-sensitivity/historical-comparison.json)
are checked through the host reader and physical consumers by:

```sh
python -B reports/science/pollen-reconstruction/abborrtjarnen-physical-sensitivity/replay.py --input-root .
```

The [curve-substitution control](pollen-reconstruction/abborrtjarnen-kernel-comparison/loess-b1-result.json) compares the fitted LOESS and direct neutral-GPM curves at the same calls in the existing source annulus routine. For this exposed ABB panel, all 144 calls per taxon have the same distance trace. The source-style 96 m normalization and 100 km fixed-receiver cutoff are retained. The source curve gives rounded Betula/Pinus cover of 33.249%/66.751%; substituting direct GPM gives 33.252%/66.748%. Independent rational arithmetic checks the binary64 factors and PPE values against the unrounded scalar diagnostic and verifies that these particular values are away from rounding ties. The direct unrounded result is a diagnostic, not a stored production output.

The [protocol](pollen-reconstruction/abborrtjarnen-kernel-comparison/loess-b1-protocol.json) and [control](pollen-reconstruction/abborrtjarnen-kernel-comparison/loess_b1_control.py) pin selected source files and record the runtime; transitive Python, NumPy and native dependencies are not fully authenticated. Imports are checked for their checkout location after loading. Run the control with the specified CPython and NumPy versions and an absent destination under `artifacts/`:

```sh
python -B reports/science/pollen-reconstruction/abborrtjarnen-kernel-comparison/loess_b1_control.py --input-root . --output artifacts/abb-loess-b1-result.json
```

This comparison uses the same source helper for both curves. It is not a global interpolation error bound, a disk-geometry equivalence, a new unexposed case, or independent vegetation validation. The retained LandClim parameter attribution and the distinct source-use limits above still apply.

<!-- scientific-verification-and-limits:begin -->
## Synthetic multi-taxon shared-PPE direction

For a focal taxon on one common ordered axis, write `a` and `b` for the two
windows' nonnegative counts divided by the same positive deposition factors.
With one strictly positive PPE vector shared by both windows, the sign of the
focal share change follows the sum over taxa of
`(b_focal * a_j - a_focal * b_j) / PPE_j`; the focal term is zero. Both
windows must have positive totals. If all nonzero cross-products have one
sign, every positive shared PPE vector has that direction; if all are zero,
the focal shares tie. When positive and negative terms coexist, positive PPE
vectors can be constructed for either sign if their domain is unrestricted.
For a selected nonzero term `c_j`, set its reciprocal-PPE weight to
`1 + sum_i(abs(c_i)) / abs(c_j)` and every other weight to one. The selected
contribution then exceeds the absolute sum of all other contributions, so
choosing a positive or negative term gives the corresponding strict sign.

The [exact rational witness](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/shared_ppe_direction.py)
classifies this sign pattern and constructs parameter choices for the mixed
case. Count, deposition and returned PPE arrays use the caller-declared
positional taxon order; the witness checks the two declared window axes, not
the provenance of the supplied identities. Synthetic three-taxon tests run
those choices through the actual
unrounded REVEALS consumer, including zero components and nonuniform fixed
deposition. The Lean finite-axis checker establishes the stated one-sided
cross-product implications and equality under its exact integer premises; it
does not prove the mixed-sign characterization or the Python conversion. The
numerical tests do not prove binary64 refinement. The two-taxon ABB
source witness described in the formal account is separate; no retained
multi-taxon chronology/parameter comparison is qualified here. Unrestricted
positive PPE is a mathematical domain, not a claim that the constructed
values are ecologically plausible. A bounded source-justified PPE set may
admit only one direction even when the unrestricted signs are mixed.

## Scientific verification and limits

**Supported claim.** Published 2005 percentage method is distinguished from later ABBO/ABB exports; 107 depths and six radiocarbon controls correspond. Across 123,480 compatible joint age memberships for four frozen ABBO pollen-prediction bins, nearest-site retains the lowest equal-bin MAE. A separate original PANGAEA/current Neotoma five-taxon comparison establishes 107 unique exact depth pairs, agreement of all 527 reported counts and eight explicit original zero counterparts. A recent ABB panel supports separately declared fixed-total counting, literal-panel support and partial kernel comparisons.

**Unsupported claim.** Historical ABB LRA input or a fixed 500-grain denominator. General missing-to-zero rules, species-level equivalence, biological absence, independent measurements and automatic historical core admission are not established.

**Actual verification performed.** Retained source checks cover 107 depths, 2,183 same-label counts and six controls. Joint sensitivity at 3344c0d78 scores 123,480 memberships; 998 depth-order tests and independent checks verify 13 age witnesses, 52 pooled vectors/scores and 20 endpoints. The original-count producer and independent Fraction observer at efcae7412 verify all 535 slots: 527 reported matches and eight original zeros, five morphological comments and three input identities; 32 source/comparison controls, six mutable-source guards and 33 independent controls pass. The unchanged qualified age-control wrapper at b522783bc35aa5238b607f4d89143bfef6b42bcc reproduces the complete retained report. Independent Decimal readback verifies six lab joins and all 30 depth/thickness/radiocarbon-age/error comparisons, seven native controls and 107 missing sample-age bounds. This attributed local noncommercial source comparison does not establish historical acquisition or broader use/admission authority; no calibration or model was rerun.

**Remaining input or review.** 107-depth ABBO correspondence and six dated controls do not identify LandClim-selected ages, time-specific basin, eligible pollen/spore denominator, reviewed taxon/PPE profile or Rootsi workbook use rights. The eight original recorded zeros resolve only those count states under exact source/depth/field correspondence; original CC BY-NC 3.0 terms and morphological comments remain distinct from current native metadata and do not establish historical inputs. Resolver: ABB core/author custodian and qualified chronology, basin and palynology reviewer Reopen when: One source-bound ABB sample/window packet supplies selected age, dated geometry, denominator, parameters and permitted use.

**Cause category.** data|assumption|access/rights|qualified review

**Consequence.** Do not import a modern 98 m radius, published polynomial or alternative LegacyAge into historical LRA. Original zeros are source-owned measurements, not imputation or a blanket absent-equals-zero rule; preserve native-only refusals and the original noncommercial source terms.

**Precise next acceptance route.** For historical ABB/LandClim reproduction, authenticate the same-core/window age, basin, denominator, PPE and rights packet using the existing LRA prerequisite consumer. A separately declared local noncommercial conditional profile may use the qualified original zero counterparts with exact provenance while preserving the strict native-only results; this does not grant historical admission.

**Negative or refused result.** The historical-input prerequisite admits zero ABB LRA samples; candidate sample 173174 denominator remains 1,219 or 1,215 under alternate indeterminable treatment. The separate conditional point-age calculation does not establish historical admission. The strict native-only five-taxon profile retains 99/107 complete source panels and 2668/32000 undefined joint-age rows; original recorded zeros do not retrospectively change those results.

**Matched denominator.** 107 source depths; 1,206 pollen NISP for sample 173174; 1,190 mapped to 13 author targets, 16 excluded. Joint sensitivity: 107 samples, 16 taxa, four fixed bins and four frozen predictors; 123,480 finite configurations are not independent observations. Separate original-source comparison: 107 rows by five axes = 535 slots, partitioned into 527 matching reported counts and eight explicit original zeros (five Juniperus-type, two Cyperaceae and one Poaceae); these are linked exports, not additional independent measurements. The separate counting sensitivity uses two source samples, 1,709 panel grains and 2,421 total pollen NISP.

Retained evidence: [docs/report/source-relations/neotoma/abbo-native-correspondence/README.md](../../docs/report/source-relations/neotoma/abbo-native-correspondence/README.md), [docs/report/source-relations/neotoma/abbo-age-controls/README.md](../../docs/report/source-relations/neotoma/abbo-age-controls/README.md), [reports/science/chronology/abborrtjarne-joint-prediction-age-sensitivity.json](chronology/abborrtjarne-joint-prediction-age-sensitivity.json), [reports/science/abborrtjarnen-source-counts/protocol.json](abborrtjarnen-source-counts/protocol.json), [packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_source_counts/comparison.py](../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/abborrtjarnen_source_counts/comparison.py), [packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_abborrtjarnen_source_counts_result.py](../../packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_abborrtjarnen_source_counts_result.py), [counting sensitivity](pollen-reconstruction/abborrtjarnen-counting-sensitivity/summary.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
