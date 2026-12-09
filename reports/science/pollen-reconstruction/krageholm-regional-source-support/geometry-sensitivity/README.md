# Krageholm point-age geometry sensitivity

This is a conditional Betula–Ulmus REVEALS calculation for the first of the
six [source-supported windows](../README.md), `[2700,3200)` cal BP. The
[protocol](protocol.json) fixes the counts, point-age rule, parameter table,
GPM profile and regional extent while varying the declared basin diameter.
It does not establish a historical shoreline or the regional applicability of
either circle.

The named Neotoma dataset 23013, site 3204 and core 16622 use explicitly
selected calibrated chronology 13366. Its four selected sample owners have
point ages 2701, 2826, 2957 and 3093 BP; their respective reported bounds are
2203–3272, 2320–3404, 2441–3541 and 2569–3683 BP. All four bounds extend
outside the requested window. Selection here uses the points only; the bounds
are checked against the source, not used to establish interval membership or
propagate age uncertainty. Chronology 13365 remains a separate native default
reference and must not be silently substituted. The source accounts contain
506 Betula and 36 Ulmus grains in a total 3,973 reported pollen grains.

| Conditional profile | Diameter | Betula / Ulmus panel (%) | Reader product |
| --- | ---: | ---: | --- |
| Declared 837 m radius | 1,674 m | 72.170 / 27.830 | [Manifest](declared-radius/manifest.json) |
| Nearest integer diameter to a 186 ha circle | 1,539 m | 72.226 / 27.774 | [Manifest](area-approximation/manifest.json) |

The exact diameter of a circle with area 186 ha is approximately
1,538.904010394 m. The current engine refuses that noninteger diameter; the
second row is a separately declared nearest-metre approximation, not the exact
area or a correction of the first radius. Its Betula result is 0.056 percentage
points higher after the engine's three-decimal rounding. Both calculations use
the same 100 km extent, neutral GPM, public PPE and fall-speed table and two
deterministic iterations. An independent Decimal calculation from the emitted
factors gives 72.1697308375% and 72.2264254853% Betula before rounding.

## Effect of weighting the four sample estimates

For the same four source owners and the declared 1,674 m profile, pooling
all 506 Betula and 36 Ulmus counts gives **72.170% Betula**. Computing a
separate estimate for each owner and giving the four estimates equal weight
gives **71.558%**, a change of **−0.612 percentage points** from the pooled
estimate. The individual Betula estimates are 58.196%, 78.359%, 78.394%
and 71.284%, respectively. These are two different weighting estimands;
neither is a confidence interval or a demonstrated improvement in regional
accuracy.

The host validates each original owner in a separate half-open one-year
technical bin around its recorded point age. Those bins isolate source rows;
they do not establish one-year ecological support. All four point ages lie
in the original 2700–3200 BP window, and all four reported age bounds cross
that window. The calculation retains all owners and does not propagate age
uncertainty or validate the physical regional source. Its full reported pollen
N is 3,973 and its Betula–Ulmus panel N is 542, not a complete vegetation
denominator.

From the repository root, regenerate and reopen the pooled product and four
single-owner products in a new artifacts directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python -B -m \
  bijux_pollenomics_dev.source_completion.pollen_reconstruction.krageholm_sample_weighting \
  --repository "$PWD" --output "$PWD/artifacts/krageholm-sample-weighting"
```

The producer binds the retained request and public Neotoma source by SHA-256,
reopens each product through the host reader, and compares its rounded value
with a separate Decimal calculation from the emitted factors. The source and
conditional-use qualifications above continue to apply.

These are modeled percentages within the two-taxon panel, not full vegetation
cover or measured vegetation accuracy. The point-age and basin choices,
parameter applicability, source-use rights and qualified scientific acceptance
remain separate. Identical deterministic draws do not estimate uncertainty.
The five source-wide missing Ulmus entries remain missing, outside these six
windows; they are not converted to zero.

To rerun one retained request through the host reader, choose an absent output
directory under `artifacts/` and run from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics/src:packages/bijux-pollenomics-lra/src \
  python -B - <<'PY'
import json
from pathlib import Path
from bijux_pollenomics.analysis.lra.execution.service import run_lra_request
from bijux_pollenomics.analysis.lra.outputs.reading import read_lra_product

root = Path.cwd()
request = json.loads((root / 'reports/science/pollen-reconstruction/krageholm-regional-source-support/geometry-sensitivity/declared-radius/request.json').read_text())
product = run_lra_request(request, input_root=root, destination=root / 'artifacts/krageholm-geometry-replay')
verified = read_lra_product(product.directory, expected_manifest_sha256=product.manifest_sha256)
print(verified.manifest()['chronology_posture'])
print((product.directory / 'numerical/reconstruction.csv').read_text())
PY
```

The request, scientific manifest, numerical factors and results are retained
for each profile. A fresh product's execution receipt may differ; compare its
scientific request, factors and numerical output rather than assuming byte
identity of all execution metadata.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The source-bound reader produces two conditional point-age panel calculations using the stated integer basin diameters, and a conditional sample-weighting comparison at the declared diameter.

**Unsupported claim.** Historical basin geometry, time-bin interval membership, full vegetation cover or measured vegetation accuracy.

**Actual verification performed.** Native ages, bounds and counts were checked against the retained source; reader outputs, including the sample-weighting comparison, were checked with an independent Decimal calculation from the emitted factors.

**Remaining input or review.** Chronology, basin applicability, parameter transfer and source-use rights remain open. Resolver: source and scientific reviewers. Reopen when: the relevant chronology, geometry, parameter and use decisions are supplied.

**Cause category.** data|assumption|comparability|qualified review

**Consequence.** Keep both geometries and the approximate area conversion distinct; do not infer landscape cover or uncertainty from the deterministic panel.

**Precise next acceptance route.** Qualify the age and basin support, parameter applicability and a separately matched measured reference before stronger interpretation.

**Negative or refused result.** The engine refuses the exact noninteger area-derived diameter; the rounded profile is a separate calculation.

**Matched denominator.** Four source owners, 542 selected panel grains and 3,973 reported pollen grains in the point-selected window.

Retained evidence: [declared radius](declared-radius/manifest.json), [area approximation](area-approximation/manifest.json), [protocol](protocol.json).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
