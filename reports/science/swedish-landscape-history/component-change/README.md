# Recent modeled open-land components

[Component table](component-change.csv) · [Figure](diverging-bars.svg) · [Source and calculation receipt](receipt.json) · [Precision and limitations](precision.json)

The [precision inventory](precision-inventory.json) accounts for every row of
the component table. It checks a proposed six-decimal rendering; it does not
assert that every figure uses that rendering. Of 44 rows, all 41 available
rows admit a common physical rounding witness, and three lack source support.
Ten witnesses use exact rational vertex enumeration over the physical subset
because their display intervals cross a boundary. The upstream
numerical error and scientific uncertainty remain unquantified. These records
cover this component table only, not every Swedish published result.

These calculations compare published LandClim II REVEALS estimates for
0–100 BP with 100–350 BP. They use the same matched Swedish-centred cells and
full spherical cell-area weights as the [represented-cell comparison](../represented-cells/README.md).
They are conditional on that model, the published source windows and whole-cell
weights; they are not Swedish land-intersection estimates, observations of
local forest, or estimates of land conversion or its cause.

On the eight fixed-recent southern cells, open land decreases by **11.315657**
percentage points: cereal cover decreases by **3.117853** points and the
non-cereal remainder by **8.197804**. The cereal decrease comprises **3.020270**
points of rye and **0.097583** of the other cereal type. Removing cell 779 or
878 separately reverses the sign of the smaller other-cereal change. This is a
leave-one-cell sensitivity, not a recommendation to discard either cell.

The [precision record](precision.json) covers this eight-cell summary only.
It records the older and younger open-land and cereal endpoint displays and the
three displayed changes to six decimal places. Exact rational intervals use
round-to-nearest with ties toward positive infinity. The reported residual range
is jointly feasible with both endpoints and both changes, and an exact common
witness is included. The checker admits only endpoint rounding intervals wholly
within 0 ≤ cereal ≤ open land ≤ 100%; it refuses ambiguous boundary-crossing
intervals, even when a narrower feasible subset may exist. This is a constraint
on the displays, not a scientific
confidence interval. The source precision, upstream binary64 numerical error,
sampling uncertainty and model uncertainty are not established by this record.
In particular, the six decimal places are not evidence for six-decimal ecological
accuracy. This record does not certify the other table rows or the underlying
physical model.

Reproduce the precision record from the locked component table and receipt:

```sh
uv run python -m bijux_pollenomics_dev.landscape_history.landclim.component_precision \
  --repository . --output artifacts/component-precision.json
```

The output path must not exist. A comparison against the retained record checks
this finite display calculation; it does not independently validate the source.

The retained cell-level rows include grid 829, where cereal cover decreases by
about 16.19 points while open land decreases by about 15.08 points, leaving a
roughly 1.11-point increase in the remainder. The source-defined Calluna group
and the remaining represented open component partition the non-cereal change
on the same support. The table separately reports the source non-cereal-herb
sum and the older, younger and change residuals for both cereal closure
(`AL − Secale − Cerealia.t`) and open-land closure (`OL − AL − Calluna − herbs`).
The admission tolerance is 1e-8 percentage points; residuals are reported,
not silently set to zero. Source rounding and uncertainty limit those distinctions.

The table gives individual cells, five latitude bands under each of the fixed
recent, endpoint-pair and both-high-quality rosters, and all eight southern
leave-one-out calculations. Unavailable bands have blank numerical fields.
The figure shows the fixed-recent bands; 64–67°N has no complete eight-window
cohort. A bar is an absolute percentage-point change; it is not a percentage
of net change. The `level_term_pp` and `mix_term_pp` fields use midpoint open
cover and midpoint cereal share so that their sum is the absolute cereal
change. They are omitted when an endpoint's open cover is zero. This identity
is descriptive and does not assign ecological cause.

The modeled values use Fyfe, Ralph M.; Githumbi, Esther; Trondmann, Anna-Kari;
Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya;
Woodbridge, Jessie; LandClimII contributors; and Gaillard, Marie-José (2021),
*A full Holocene record of transient gridded vegetation cover in Europe*,
[PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The publication
inherits the source and scientific limitations documented in the
[parent report](../README.md).

With the locked development dependencies installed, reproduce into a new
destination from the repository root:

```sh
uv sync --locked --group dev
uv run python -m bijux_pollenomics_dev.landscape_history.landclim.component_publication \
  --repository . --destination artifacts/component-change
```

The command refuses an existing destination and cleans up its own partial files
on handled failure. Abrupt interruption can leave a partial directory. The
receipt records the source revision, input and calculation-owner hashes, and
the plotting-library version. Hashes and source reconciliation do not establish
the truth of the source values, source independence, or model validity.

## Candidate acceptance error and numerical controls

The retained research clarification interprets the proposed “±10%” as **10
percentage points of reconstructed cover**. It is provisional acceptance
guidance, not observed model accuracy, a pollen-loss threshold or an adopted
validation protocol. Before evaluation, specify the component, scientific
purpose, matched location, period, categories and footprint, observational
uncertainty, metric and prospective decision rule. Do not choose the tolerance
after viewing performance.

The [precision review inventory](../../swedish-landscape-results/precision-inventory.json)
retains an exact near-zero control: a reference of 0.01% and an estimate of
0.02% differ by 0.01 percentage points but by 100% relative error. The ten-point
candidate and a ten-percent relative rule therefore give different numerical
comparisons. A zero reference makes relative error undefined; an unavailable
reference withholds both comparisons and all error bounds. Even a supplied
reference interval yields only a conditional deterministic bound, not a total
scientific error or confidence interval. No matched observational reference or
adopted evaluation protocol is supplied by this precision audit.

A separate synthetic three-term control exercises percent conversion,
near-cancellation and binary rounding at an explicit margin. Its exact rational
residual is `1/2^53` percentage points; naive sequential binary64 arithmetic
returns zero, while compensated summation retains the residual. The control
records the common baseline shared by the first and third terms, rather than
adding marginal extrema as independent probabilities. The existing operational
31-taxon classification is also checked against its exact-binary owner on a
synthetic composition.

These numerical controls do **not** certify an empirical LandClim/OpenLand/KK10
classifier. Matched three-source support, a justified common decision function
and qualified material scientific uncertainty remain unavailable to this audit.
That refusal is explicit in the machine record. The eight-cell strict rounding
record and the 44-row physical-feasibility inventory retain their different
stated domains; neither substitutes for these missing scientific quantities.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The stated component changes describe represented LandClim II modeled cells on the declared matched whole-cell support.

**Unsupported claim.** They are not Swedish land-intersection estimates, measured local land conversion, causal attribution or a validated empirical classifier.

**Actual verification performed.** The retained source and calculation receipt, component table and precision records check represented values and stated rounding feasibility.

**Remaining input or review.** Upstream numerical error, scientific uncertainty and matched independent observational reference remain unquantified. Resolver: source and scientific reviewers. Reopen when: matched observations and an adopted evaluation protocol are qualified.

**Cause category.** uncertainty|data|comparability

**Consequence.** Six displayed decimal places or a physically feasible rounding witness do not establish ecological accuracy or a national direction.

**Precise next acceptance route.** Qualify matched spatial and temporal support, reference observations and scientific uncertainty before evaluating stronger claims.

**Negative or refused result.** The empirical LandClim/OpenLand/KK10 classifier remains unverified; unavailable component rows remain unavailable.

**Matched denominator.** The component table has 44 rows, 41 available and three without source support; the highlighted southern change uses eight fixed-recent cells.

Retained evidence: [component table](component-change.csv), [calculation receipt](receipt.json), [precision inventory](precision-inventory.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
