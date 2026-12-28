# Bökesjön and Krageholm: pilot source assessment

**Public source identity, counts and parameter coverage are now checked. A full
forest/open/cereal reconstruction and measured vegetation accuracy remain open.**
The pilot examines Bökesjön (BOKE) with Krageholm (KRAG) regional background in
**2700–3200 calibrated years BP**, roughly 1250–750 BCE. It uses already exposed
development sources; it is not an untouched confirmation experiment.

## What is established

| Requirement | Result | Remaining scientific dependency |
| --- | --- | --- |
| Complete taxon-panel assessment | All 120 BOKE and 108 KRAG source pollen taxa assessed on the selected samples; all 31 LandClim targets and 110 European reference rows inventoried | A declared, applicable taxon/denominator/parameter profile for forest, open vegetation and cereals |
| Physical source identity | Public pollen 54001 and dating 54000 identify BOKE core 39241, site 28872; 29 dating controls match the retained pollen source exactly | Core GPS/date/device/water depth are unreported; ancient geometry and KRAG regional applicability are unestablished; three static-basin profiles now have a checked sensitivity result |
| Public source use | Both pollen DOI records and Neotoma's public-data policy are retained, with CC BY 4.0 and all additional notices | Private workbook rights and qualified scientific decisions remain separate |
| Independent vegetation reference | Seven specific source families reviewed; no compatible ancient cover vector found in those routes | Matched non-pollen cover observations, or a separately justified benchmark at another period/site |

The [public source packet](../../../../data/neotoma/raw/bokesjon-core-sources/README.md),
[core/chronology evidence](core-metadata.json), [executed protocol](protocol.json)
and [independent verification](independent-check.json) retain the exact identities.
This assessment does not merge database membership with physical-field acceptance.

A separate [native cereal window witness](../native-cereal-window-witness/README.md)
checks two conditional point-age observations from Bökesjön. It is not a
full cereal parameter profile or a vegetation reconstruction.

For a local audit, `--workbook` uses the protocol-pinned private edition by
default. To inspect a separately supplied edition, also provide its independently
recorded lowercase SHA-256 with `--workbook-sha256`. The caller-declared hash
checks the supplied bytes; it does not establish their source identity, reuse
rights or scientific admission. Keep private workbook inputs and resulting
artifacts local. An alternate edition does not replace the pinned protocol.
If a source changes during serialization, the audit refuses the run but can
leave local output behind; inspect that output before using another destination.

## A conditional recent-window REVEALS calculation

The public Bökesjön pollen dataset 54001 provides a separate, recent-window
calculation under the named calibrated-BP chronology 38422. In the first
declared nonnegative window, `[0,100)` cal BP, native samples 552391 and 552390
have point ages 10 and 59 years BP (relative to 1950 CE); neither reports age
bounds. Their literal Betula, Fraxinus and Ulmus counts are respectively
`202/6/7` and `153/3/4`.
The pooled panel contains **375 grains**, with **695 outside the panel** of
1,070 total reported pollen grains. The native source contains 52 owners: 50
have nonnegative point ages and two fall outside the nonnegative window grid.

With a declared 160 m lake diameter, 100 km extent, neutral GPM and the public
LandClim parameter table, the [reader product](regional-point-reveals/manifest.json)
reports **78.475% Betula, 9.314% Fraxinus and 12.211% Ulmus** on this three-taxon
modeled panel. Its manifest SHA-256 is
`7955b4a0480a08cc59654f36c4081720a72a3be65e05fb007a112ee6241b81ae`;
the [request](regional-point-reveals/request.json) binds the native source,
chronology, sample IDs, literal counts and parameter evidence. A separate
decimal calculation from the emitted coefficients reproduces the displayed
values. A [rounding correspondence check](../../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/pollen_reconstruction/bokesjon_pilot/rounding_correspondence.py)
compares the retained CSV against exact nearest-even thousandths for both the
ideal ratio of represented count/PPE/deposition inputs and a fresh current-engine
pre-round binary64 result; each taxon agrees with both witnesses in this point
case. The saved
deposition decimals and inputs are treated as represented values, not exact
physical quantities. Elsewhere, source-compatible floating rounding can differ
from exact decimal rounding of its binary64 pre-round value: a synthetic
`[1, 199999]` two-taxon equal-factor case gives a pre-round value slightly above
0.0005%, but source rounding returns 0.000%. This observation does not change
source replay or certify a general floating-point error bound. The optional Lean
checker separately tests the exact parity-dependent rounding interval for these
two rational witnesses and the serialized thousandths; it does not certify the
Python conversion or the general floating-point computation. Two cold
executions agree on the scientific manifest and numerical
tables; changing the pooled count is refused by the source binding.

This is a point-membership scenario with unknown age bounds and a declared
static basin, not a reconstruction of historical basin shape or a measured
vegetation comparison. The deterministic repeated draws do not estimate
uncertainty. The panel omits most reported pollen mass and does not establish
whole-landscape cover; source-use terms, taxon applicability, basin support
and qualified scientific review retain their separate requirements. It does
not replace the 2700–3200 cal BP pilot: those three native samples contain
2,553 reported pollen grains, and a complete forest/open/cereal profile
remains unadmitted.

For an explicitly hypothetical completion, keep this selected panel's
represented counts, PPE and deposition factors fixed and add one disjoint
category with 100 hypothetical pollen counts and PPE 1. Giving that category
positive deposition factors 1 and 10 yields selected shares of approximately
75.05% and 96.78% of the respective four-category modeled totals. The relative
composition within the selected three-taxon panel remains the same. The
[source-bound consumer check](../../../../packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_partial_panel_completion.py)
uses exact represented-input fractions and runs the actual unrounded REVEALS
consumer for both cases. The [Lean theorem](../../../../formal/Pollenomics/Methods/REVEALS/PanelCompletion.lean)
checks the general cross-product ordering when a positive selected weight is
held fixed and positive omitted weight increases; it does not prove binary64
refinement or the source assumptions. The hypothetical omitted category,
count and responses are not identified with the 695 reported outside-panel
counts, a native disjoint class, or measured vegetation. They illustrate
nonidentifiability under a complete disjoint model, not a reconstructed
whole landscape. The existing Tibetanus sensitivity account separately states
that its denominator is the mapped panel rather than vegetation area.

The separate [Bussjösjön point-age case](../bussjosjon-point-reveals/README.md)
uses its own chronology, two-taxon panel and source denominators.

### Grouping and response correction

For a declared group with nonnegative counts `nᵢ` and positive response
denominators `dᵢ = PPEᵢ × Kᵢ`, correcting before grouping gives the unclosed
mass `Σ(nᵢ/dᵢ)`. Grouping first with a fixed positive denominator `D` instead
gives `Σnᵢ/D`. These are equal for **every** nonnegative count vector exactly
when each group member has `dᵢ = D`: sufficiency follows term by term, and
necessity follows by choosing a count vector with one positive member at a time.
Equality for one observed vector, including one with zero constituents, does
not establish this condition. For a particular group with positive total
count, `D_eff = Σnᵢ / Σ(nᵢ/dᵢ)` preserves its mass. This count-weighted harmonic
mean depends on the composition; when every group count is zero, this effective
denominator is undefined.

As a counterfactual arithmetic example only, group the retained recent BOKE
Betula and Fraxinus inputs while leaving Ulmus separate. Their represented
counts are 355 and 9 and their retained PPE and deposition factors differ. The
constituent-corrected group mass is approximately 264.08; using Betula's
response for both gives 242.05, while this composition's effective denominator
is approximately 1.37835. The actual unrounded REVEALS consumer gives a grouped
share of approximately 87.79% when corrected constituent shares are combined,
versus 86.82% with that fixed Betula response. The
[exact witness and source-bound consumer test](../../../../packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/bokesjon_pilot/test_grouped_response.py)
check the retained request and deposition bytes, zero and heterogeneous
responses, duplicate or unsupported membership and the effective correction.
This invented grouping is not an admitted taxonomic mapping; the comparison
does not establish ecological equivalence, physical accuracy or redistribution
rights. The effective denominator is not a reusable parameter for a different
composition.

## What the taxon check changes

The selected samples contain **2,553 reported pollen counts at BOKE** and
**3,973 at KRAG**. BOKE's omitted native cereal rows are distinct from the
private workbook's 12 explicit zero cells. The workbook's separate pollen total
is 2,556 and is not substituted for the public native denominator.

KRAG's two cereal labels and one sedge label, totaling **33 reported counts**,
lack an exact route in the retained author lookup. Its source dataset has no
separate rye label. These require explicit taxonomic and parameter decisions;
the audit applies no guessed mapping or zero imputation. A later metadata-only
follow-up identifies a Cyperaceae family-parent candidate for the three sedge
counts, with aquatic/terrestrial eligibility still unresolved. The 30 cereal
counts remain without a rye-compatible definition. [Taxon-definition evidence](taxon-definitions.md).

The source-bound sedge review retains the four KRAG owners individually:
family Cyperaceae counts are 31, 41, 39 and 29; the aquatic sedge leaf has
2, omitted, 1 and omitted. Co-occurrence does not determine whether the family
counts overlap the leaf. Run the separate review against the pinned public source:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions --repository . --sedge-review
```

The reported counts across the two cereal categories sum to 30; that sum
does not establish 30 distinct grains. The same reader now reports conditional
per-sample union bounds: if the two counts describe grains in a shared sample
universe, their union lies between the larger count and their sum. The samples
with both categories reported have bounds 6–7 and 6–8; the other two have known
lower bounds 4 and 11, with no finite upper bound inferred for their omitted
cells. If the four sample owners counted disjoint grains, the summed conditional
lower bound is 27 and the upper bound is unknown.
The eligible-PPE-excluded unique-grain mass remains unknown; the 27 lower
bound is conditional, not an established excluded mass. These bounds do not
identify rye, assign PPEs or establish a terrestrial pollen denominator. The source does not establish that the categories use the same
counting units or that they overlap.

The review retains omitted cells as omitted and supplies no terrestrial pollen
sum or sedge-to-family reassignment. All four selected point ages have reported
age bounds crossing the window; membership is conditional on the selected points.

[Detailed source evidence and reproduction](methods.md) explains all counts,
zeros, chronology controls, parameter coverage, basin evidence and exclusions.

## Per-sample contributions to the pooled window

The existing native-window audit can also report each selected sample's
contribution to the reported full-pollen total and to the separate literal
Betula–Ulmus panel. This is a retrospective check of the previously exposed
[2700, 3200) cal BP selection, not a recovered historical sample list.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions \
  --repository .
```

The reader verifies the existing pilot protocol and exact public Neotoma source
parts before reusing the native-window audit; it does not read the private
workbook. It prints sample IDs, selected point ages and any reported age bounds,
reported pollen and panel counts, and shares within each site. A missing panel
cell remains null and prevents a pooled panel share; it is not filled with zero.

The output flags a panel count at least twice the smallest positive panel count
in the same site. This is a descriptive prompt for review, not an established
scientific cutoff or an instruction to exclude a sample. In the retained inputs,
BOKE sample 552421 triggers that rule. BOKE sample-age bounds are unreported;
all four KRAG bounds cross the chosen window. Neither point-age membership nor
the native pollen total establishes a historical input vector, qualified
terrestrial denominator, shared uncertainty law or scientific acceptance. The
private workbook's separate 2,556 count remains distinct.

For the named KRAG chronology 13366, the source-contribution reader can also
separate point selection from overlap with reported marginal bounds. Four
owners have point ages in the half-open 2700–3200 cal BP window; twelve have
reported closed marginal bounds that overlap it. The other eight overlap
owners are not added to the REVEALS cohort. These bounds do not provide
membership probabilities or a joint age-depth law, and their overlap does not
establish that all twelve owners belong in the window simultaneously. Missing
or invalid marginal bounds remain unknown rather than outside.
If a selected chronology cannot be assigned for an owner, this opt-in view
still reports its unknown disposition but marks the contribution summary
unavailable; it does not publish a complete panel for that source.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions \
  --repository . --age-membership
```

The KRAG chronology account follows all 96 sample and analysis-unit owners
in the public Neotoma deposit [10.21233/d642-mk20](https://doi.org/10.21233/d642-mk20).
Chronology 13366 supplies calibrated years relative to 1950. Chronology
13365 remains a separate radiocarbon-age assertion. Each reported decimal
point is assigned to at most one of the 25 LandClim windows with a closed
lower and open upper endpoint. The retained rows give 95 assignments and
one value beyond the 11,700 BP upper limit.

The four point-selected owners contribute 3,973 literal pollen NISP. The
maintained conditional regional model uses 542 of these counts, 506 Betula
and 36 Ulmus. The account reconciles those four physical owners and 3,431
other literal pollen counts against the regional model's source projection.
It also retains non-pollen rows and the eight additional owners whose
marginal bounds overlap. The model panel establishes finite source support
for that declared comparison. Terrestrial admission and the count of unique
PPE-excluded grains remain unestablished.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions \
  --repository . --krageholm-chronology \
  --krageholm-point-checker "$FORMAL_BUILD/bin/age-window-checker" \
  --krageholm-marginal-checker "$FORMAL_BUILD/bin/marginal-window-checker"
```

Use the compiled binaries from a trusted Lean build. On macOS, set
`DYLD_LIBRARY_PATH` to the Lean toolchain's `lib/lean` directory. On Linux,
use `LD_LIBRARY_PATH` when the dynamic loader requires the toolchain directory.
The point checker verifies all 2,400 represented owner/window comparisons.
The marginal checker verifies all 96 decisions under the declared convention
that reported ordered marginal bounds are closed. No retained interval bound
equals a window edge, so open or closed treatment of the reported bounds gives
the same 12 overlaps here. Missing or invalid bounds remain unresolved.
Continuous monotonicity between sampled depths is unverified.

The retained BOKE owners can also be used as a conditional regional REVEALS
scenario for the literal Betula–Ulmus panel. The source-bound reader runs a
pooled request and one request per owner, reopens each host product, and checks
the results against an independent decimal calculation. With the retained
geometry and parameter settings, the pooled Betula estimate is 51.9471%; the
equal-sample mean is 53.0649%, a difference of 1.1179 percentage points. The
three BOKE owners are distinct from the four previously examined KRAG owners.
The reader also checks both unrounded REVEALS axes against exact rational
normalization of the supplied binary64 inputs, within 0.0000000001 percentage
points, and checks that both rounded host-product axes match those values.
This is a tested comparison for these inputs, not a proof of all floating-point
executions or of the scientific assumptions.
The [shared exact weighting witness](../../../../packages/bijux-pollenomics-dev/tests/essd_reproduction/test_weighted_pooling_identity.py)
also checks the three identified owners against their common represented
deposition and PPE factors: closing their pooled counts equals the
corrected-mass-weighted mean of their individually closed compositions.
Common positive taxon-specific factors make correcting each owner's counts
before pooling algebraically equivalent to correcting pooled raw counts.
Unequal sample masses generally make an equally weighted owner mean different;
sample-specific factors need not commute with raw-count pooling. The check
reuses the existing two-taxon normalization checkers when explicitly supplied.
It does not establish historical representativeness or independent sites.
This comparison uses the 2,553 reported pollen counts and 675 selected panel
counts from the pinned BOKE edition. Point-age selection and unreported age
bounds do not establish historical membership or a complete terrestrial
denominator, and the two-taxon result is not full vegetation cover. Source
attribution and terms are in the [public core source packet](../../../../data/neotoma/raw/bokesjon-core-sources/README.md).
Host receipts verify these runs; they are not scientific endorsements.
If a run is interrupted or refused, its output directory may contain partial
local products and must not be treated as a completed comparison.
The comparison requests only the BOKE source from the sample-contribution
reader, so an absent or invalid KRAG snapshot does not affect it. Other callers
of that reader continue to select both sites by default.

With `--normalization-checker`, each of the four products is reopened with a
source-bound witness and the comparison is calculated from their exact witness
ratios. The caller supplies and trusts the checker executable; the reader does
not authenticate it. When the intended Lean-built checker is supplied, its
theorem covers its stated natural-number properties. This does not prove the
floating-point calculations, the averaging operation, source authenticity, or
the ecological assumptions. Product and witness changes are checked again
before the comparison is returned.

With the additional intended weighted and decimal-residual checkers, each
reported CSV value is checked against its exact-input two-taxon ratio within
0.0005 percentage points, including boundary ties. The caller supplies and
trusts these executables. The bound concerns the reported decimal and the
specified ratio; it is not a proof of floating-point rounding, kernel accuracy,
source authenticity or vegetation accuracy.

With `--three-taxon-panel`, the same consumer also reopens a three-taxon
host product for the ancient `[2700,3200)` point-age window. The pinned public
BÖKE source reports Betula/Fraxinus/Ulmus counts of **570/94/105** across the
same three owners: **769** panel grains and **1,784** other reported grains
out of **2,553** total. Under the declared static basin and parameter profile,
REVEALS reports **37.077% / 28.626% / 34.297%** on that three-taxon panel.
The exact represented-input Betula share within Betula plus Ulmus remains
the two-taxon result; adding Fraxinus changes the composition denominator.
This is a conditional modeled panel, not full vegetation, a validated ancient
basin, an age-uncertainty distribution or empirical accuracy. The public
Neotoma/European Pollen Database source is attributed to Marie-José
Gaillard-Lemdahl and Anna-Kari Trondman under its retained CC BY 4.0 source
notice; no KRAG or private workbook rows are used. With the additional
`--three-taxon-checker` option, the consumer supplies its actual represented
counts, binary64 PPE and deposition factors, and emitted exact fractions to a
caller-supplied checker. The Lean-built checker establishes the specified
pairwise weight equations, common total and per-share cross-products when that
particular trusted executable is supplied. The consumer does not authenticate
the executable. Source parsing and identity, the numerical comparison against
rounded CSV output, floating-point rounding, physical deposition accuracy and
ecological interpretation are outside that theorem.

### Shared Bökesjön–Krageholm panel

The source audit can assess the common panel for the same half-open
`[2700,3200)` cal BP window. It keeps taxa with the same native ID and
literal LandClim parameter label and an observed count for every selected
sample. The seven candidates are Artemisia, Betula, Cyperaceae, Plantago
lanceolata, Tilia, Ulmus and Fraxinus. They account for 882 of 2,553
reported pollen NISP in Bökesjön and 935 of 3,973 in Krageholm. The
remaining 1,671 and 3,038 counts stay outside this panel. Every retained
count is linked to its sample, analysis unit and selected chronology.
Unreported cells remain unavailable in the native source audit.

```sh
PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot \
  --repository . --output artifacts/bokesjon-krageholm-common-panel --common-panel
```

The audit writes its decision to `common_panel_review` in `result.json`.
The existing Krageholm request uses two taxa, an exploratory static lake,
and explicit geometry and spatial-model omissions. A qualified decision
on Krageholm's regional donor role, basin and deposition support for the
selected chronologies is required before that background can inform a
wider Bökesjön LOVE result. The audit withholds that reconstruction and
preserves the Bökesjön-only three-taxon numerical baseline above. Literal
parameter matches and reported pollen counts do not establish a
terrestrial denominator, vegetation cover or empirical accuracy.

The audit uses the public Neotoma/European Pollen Database source editions.
The [Bökesjön source notice](../../../../data/neotoma/raw/bokesjon-core-sources/README.md)
and [Krageholm source account](../krageholm-regional-source-support/README.md)
record the applicable attribution and scope. No private workbook counts
enter the common panel.

### Review the three-taxon count after evidence withdrawal

The [claim review](claim-review.md) links the 769-grain total to the exact
public source, three selected sample IDs and reported age assignments. Replay the
review to see how a withdrawal affects the original result, the named two-sample
count of 478 and the independently supported per-sample birch-majority claim.

From the checkout root, use the maintained developer package to publish a fresh
review directory or verify the published pair. Use the same source checkout for
both actions.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.claim_review \
  verify --repository "$PWD" \
  --report-directory reports/science/pollen-reconstruction/bokesjon-pilot
```

For a new run with an already built and audited Lean workspace, use `publish`
with an absent artifact directory and supply `--formal-build PATH`. Pass the
same build when verifying that run. Set `DYLD_LIBRARY_PATH` on macOS or
`LD_LIBRARY_PATH` on Linux to `PATH/.lake/build/lib/lean`, with any other loader
overrides unset. For certification, load the developer
package from the source checkout so the receipt can identify its consumer
files. The maintained
`lean-prepare`, `lean-build` and `lean-audits` targets prepare a build under
the checkout's artifacts directory. The reading path consumes the actual
point-window checker and binds its receipt to the original 52-sample audit.
The checked-in review leaves runtime certification unrun. Its count and
withdrawal controls are reproducible from the public source without Lean.

### Three-taxon PPE corner sensitivity

With `--three-taxon-panel --ppe-box`, the source-bound consumer also runs and
reopens eight host products. For each of the three taxa it selects either the
reported PPE nominal minus its reported SD or the nominal plus that SD. The
nominal/SD pairs are Betula 5.106/0.303, Fraxinus 1.044/0.048 and Ulmus
1.27/0.05; endpoint arithmetic uses the represented binary64 inputs. The
actual source counts, point-age selection, deposition factors and declared
basin stay fixed, and the result retains every corner and product manifest.
Each exact represented-input composition is checked against the corresponding
reported host output; the existing numerical tolerance is not a proved error
bound.

The finite corner ranges are Betula **34.754–39.502%**, Fraxinus
**26.704–30.617%**, and Ulmus **32.219–36.406%**. The extrema for different
taxa need not occur at the same corner, so the three marginal endpoints do not
form a single composition. These are the extrema among the eight evaluated
corners. With an explicitly supplied `--ppe-box-checker`, the consumer also
checks the exact emitted endpoints against the source counts and represented
deposition and PPE endpoint fractions. The Lean theorem bounds the exact
inverse-weight share for every positive rational PPE point within that box;
each taxon is checked separately and marginal endpoints do not form one joint
composition. The caller supplies and trusts the checker. The theorem does not
authenticate source parsing, bound host floating-point error, or establish a
bound on independently computed floating-point interior outputs. The use of
reported SD as a box width is a declared sensitivity convention; it supplies
no joint distribution, probability, confidence interval or empirical accuracy
claim. Counts, chronology, geometry, dispersal model and source suitability
remain separately uncertain. The public BÖKE source attribution and terms
above apply; no KRAG or private workbook rows are used.

An optional sensitivity draws three owners with replacement from these same
three core samples, pooling each selected count panel before REVEALS. Under the
declared uniform working law, the 27 ordered selections form ten multisets
with multiplicities 1, 3 or 6. Exact arithmetic gives a mean Betula estimate
of **52.2485%**, versus **51.9471%** for the observed pooled panel. Each
multiset is checked against the unrounded REVEALS calculation; a separately
seeded 256-selection mean is reported as a finite sample, not the exact mean.
The samples are from one core. This scenario is not a multisite bootstrap,
pollen-grain multinomial resampling, an age probability, or an empirical
uncertainty estimate. The exact population variance of this 27-outcome working
law is **3.1362 percentage-points squared**. For seed 19 using NumPy 2.4.6 and PCG64, the 256 selections have a sample
variance of **3.7318 percentage-points squared**, using the 255-degree
denominator. That finite sample may depend on the NumPy version and is not
an empirical uncertainty estimate. Fixed geometry, PPE and point-age limitations still apply.

When the intended Lean-built executables are supplied, the optional resampling
checker verifies the ten emitted owner combinations, their multiplicities,
pooled counts, rational percentages and mean; the weighted checker separately
checks each row's count/PPE/deposition relationship. Both
executables are supplied and trusted by the caller, not authenticated by the
consumer. Their mathematical statements concern the supplied exact integers and
do not prove the numerical model, source conversion, or the assumed sampling law.
When the intended variance-capable Lean checker is supplied, it also checks
the emitted exact population variance against the checked 27-outcome weighted
law. The distinct checker response is required; an older mean-only checker
cannot certify the variance. The seeded sample variance remains a Python
calculation and is not checked by Lean.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_weighting \
  --repository . --output artifacts/bokesjon-weighting-result
```

Add `--owner-resampling` to include the optional sensitivity in the result.

## Sampled point-age ordering

The optional `--sampled-age-depth` account reads all **52** public BÖKE
owners under the selected LANDCLIM chronology 38422. Treating increasing
source-native depth as deeper, all 51 adjacent sampled point-age comparisons
are increasing: none are equal or inverted. Two selected ages are negative
and remain in the account. A duplicate depth or missing selected age leaves
ordering unknown; an observed decrease is reported rather than removed.
The depth unit and orientation are not independently qualified by this check.
These are comparisons of reported point ages, not an age-depth fit, age
uncertainty, historical input proof or scientific admission. The pinned public
Neotoma/European Pollen Database source carries the retained CC BY 4.0 notice
and additional source notices; no KRAG or private workbook is used. This
comparison is computed in Python and is not a Lean-certified chronology.

The Python `read_contributions` API can also take a caller-trusted compiled
`sampled-order-checker` with `include_sampled_age_depth=True`. It rechecks
all complete source owners and exact adjacent depth and point-age comparisons
against the Lean checker, and labels the check `verified` only when all pairs
pass. Missing or duplicate support remains `unresolved`. This establishes
relations for the supplied finite decimal values; source identity is checked
by the Python consumer, and the checker does not establish source truth,
depth orientation, interval closure, calibration or uncertainty.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions \
  --repository . --sampled-age-depth
```

## What the basin check shows

Three fresh reconstructions compare modern 1.5 ha, modern 1.6 ha and metadata
80 m radius profiles. Their outer-ring Betula–Ulmus fractions span **3.03
percentage points**. Inner-ring signed fractions span **8.47 points**, while
clipping makes all three Betula fractions zero. That zero is not evidence of
vegetation absence. This is conditional two-tree sensitivity, not forest/open
cover or measured accuracy. [Results, assumptions and independent proof](basin-sensitivity/README.md).

## What the nominal PPE comparison shows

The maintained two-case comparison changes shared Betula PPE from **5.106 to
4.94**, keeping Ulmus at 1.27 because the selected European reference has no
Ulmus RPP. Source SD metadata, fall speeds, pooled counts, chronology and physical
assumptions remain fixed; no source-SD law or weighted uncertainty is inferred.

Outer-ring adjusted Betula increases by **1.233837 percentage points**. Inner-ring
signed Betula increases by **1.587917 points**, while both adjusted Betula values
remain zero after per-case clipping. That masked change is not evidence of taxon
absence or parameter irrelevance. The selected two-tree panel is not full native
pollen NISP or forest/open/cereal cover. Full/excluded native denominators are not
bound to these saved pooled-bin requests; the separately audited 2,553 BOKE and
3,973 KRAG totals above remain distinct, without an inferred allocation or excluded
mass. The retained **100 km** regional extent differs from the 2025
paper's **1000 km** extent; this is not paper reproduction or measured accuracy.

The [conditional nominal comparison account](parameter-sensitivity/README.md) has
[separate output qualification](parameter-sensitivity/verification.json). Two model
cases and publication completed, but the original operator subsequently refused
during a late software-identity bootstrap check and has no successful terminal
receipt. Its failure remains immutable; read-only output and parameter-lineage
checks qualify the saved result separately, without rerunning models. Original
sources and full child bundles remain private.

The attributed [Wieczorek–Herzschuh European reference](../../../../data/validation/pollen-productivity/wieczorek-herzschuh-2020/README.md)
also supports a separate nominal comparison without borrowing an Ulmus value
from another profile. The three selected public BOKE owners explicitly report
570 Betula and 388 Quercus grains. Using those two taxa and the retained 160 m
lake, neutral GPM and 100 km cutoff as a conditional regional REVEALS scenario,
the v1 profile gives 47.9036% Betula and v2 gives 38.7291%. Each result uses
values and fall speeds from its own source version. The deposited compiled-mean
standard errors remain source metadata; they are not converted to a sampling
SD or an uncertainty law. The continental profiles are not established as
locally calibrated, the point-age membership and geometry remain conditional,
and this closed two-taxon comparison is not full vegetation cover.

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src:packages/bijux-pollenomics-lra/src \
  python -B -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.european_nominal_profiles \
  --repository .
```

## What closes the pilot

1. Select and justify a complete taxon/denominator/PPE profile and its uncertainty.
2. Obtain a scoped decision on the core, chronology, static-basin assumptions
   and KRAG's regional applicability, then execute the admitted reconstruction.
3. Admit a compatible independent vegetation reference and freeze its evaluation
   protocol before confirmation outcomes.

The user confirms a **10-percentage-point absolute cover-error tolerance**.
It cannot be evaluated as accuracy here because no measured pair is admitted.
The British White Horse Hill example and Danish/Estonian studies can inform
explicit development assumptions; their model outputs are not Swedish observations.
[Method-transfer assessment](transfer-methods.md) records what can be reused and tested.

**Verified:** 93 focused pilot tests (67 source and 26 basin); an independent check of all 792 native slots,
29 dating controls, both DOI records and 35 consumed pins; zero count discrepancy.
The source audit called no LRA engine; the separate basin comparison made three fresh host requests. [Result identity](result.json) ·
[Independent proof](independent-check.json) · [Taxon ledger](taxon-support.csv).


## Native algal observations

The optional public-source reader exposes literal Pediastrum and
Pseudopediastrum boryanum records for all 52 BOKE sample owners, alongside the
three owners selected by the existing point-age window. It reports nine owners
with the generic source record and five with the species record, including two
with both. Missing records mean **not reported**, not an observed zero. The
generic records use the native element `spore`, and the species records use
`cell`; both carry the source unit `NISP`. These records are not established
as additive or biologically equivalent and do not enter the pollen denominator.

```bash
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bokesjon_pilot.sample_contributions \
  --repository . --algal-review
```

The pinned public dataset is attributed to the Neotoma Paleoecology Database,
European Pollen Database, Marie-José Gaillard-Lemdahl (pollen) and Anna-Kari
Trondman (chronology). The retained source metadata identifies CC BY 4.0 and
also records a Local Contexts Open to Collaborate notice on the alternative
DOI. These public source terms do not grant rights to private workbooks or
establish a match to them. See the [retained source packet](../../../../data/neotoma/raw/bokesjon-core-sources/source.json)
for both DOI records and their notices.

The formal marginal-window shadow check compares the current reader's 96 KRAG
chronology 13366 owner dispositions with exact common-denominator interval
inequalities: 12 overlap and 84 fall outside the 2700–3200 BP window. Four
owners are point-selected by the separate point rule. The check concerns the
reported bounds and represented input values; it does not establish joint
membership, an age-depth model or biological interpretation.

A source-bound Python test supplies the four retained KRAG owner rows to a
conditional finite-union checker for their per-owner bounds and 27-grain
aggregate lower bound. The checker itself accepts any unique positive owner IDs;
the pinned source reader supplies their identity. Omitted
categories remain unknown, so there is no finite aggregate upper bound under
these assumptions. The arithmetic assumes a shared grain universe within an
owner and disjoint owner universes; neither assumption, rye identity nor a
terrestrial pollen denominator is established by the check.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The complete source-native BOKE/KRAG taxon window, public core/chronology/rights identities and literal parameter availability are independently checked; three declared static-basin profiles have a checked conditional two-tree sensitivity result. A separate recent BOKE window has a source-bound three-taxon point-age reader result.

**Unsupported claim.** A scientifically admitted full forest/open/cereal reconstruction, observed ancient basin, calibrated age/parameter uncertainty, untouched confirmation or measured vegetation accuracy.

**Actual verification performed.** 93 focused pilot tests; producer 13.37 s / 176 MB and independent observer 14.23 s / 107 MB; all 35 pins, 792 native slots, 29 controls, 2 DOIs, 31 LandClim targets, 110 European reference rows and private workbook cells checked; 20,646 scalar comparisons, maximum count error 0. The separate recent window was executed through the host reader, reconciled against its native source, and checked by independent Decimal arithmetic and refusal controls.

**Remaining input or review.** Qualified taxon/denominator/parameter and static-basin/regional applicability decisions remain absent; reviewed sources supply no matched ancient non-pollen cover vector. Resolver: BOKE/KRAG source custodians, qualified palynology/chronology/basin reviewers and an independent vegetation-reference owner. Reopen when: A scoped justified source/profile decision or compatible independent measured cover packet is supplied.

**Cause category.** assumption|comparability|data|qualified review

**Consequence.** Keep all omissions, source denominators, unresolved cereal/rye mapping and missing uncertainty/refusal states distinct; do not score vegetation accuracy.

**Precise next acceptance route.** Select and justify the complete taxon/parameter profile and physical assumptions, carry the admitted inputs through the maintained LRA workflow, then evaluate a separately frozen compatible independent reference.

**Negative or refused result.** No full 31-taxon or rye-split admission; KRAG 33 reported NISP lack exact author-lookup routes; no admitted measured vegetation pair; missing source counts are not zero-filled.

**Matched denominator.** 148 source samples: 52 BOKE + 96 KRAG; 7 selected samples: 3 + 4; 792 taxon/sample slots: 218 reported positive + 574 omitted candidates; reported NISP 2,553 + 3,973. Workbook 2,556 and 12 explicit crop-zero cells remain separate.

Retained evidence: [reports/science/pollen-reconstruction/bokesjon-pilot/result.json](result.json), [reports/science/pollen-reconstruction/bokesjon-pilot/native-count-slots.csv](native-count-slots.csv), [reports/science/pollen-reconstruction/bokesjon-pilot/parameter-coverage.json](parameter-coverage.json), [reports/science/pollen-reconstruction/bokesjon-pilot/independent-check.json](independent-check.json), [recent point-age reader product](regional-point-reveals/manifest.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
