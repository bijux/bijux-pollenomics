# Bussjösjön: conditional inflow sensitivity

The [retained point-REVEALS product](../bussjosjon-point-reveals/README.md) uses two Neotoma samples from dataset 53995, site 28869 and collection unit 39238. Their recorded point ages are 14.4 and 54.2 calibrated years BP relative to 1950 CE, without reported age bounds. They correspond to approximately 1936 and 1896 CE under that declared point chronology. They are not a before-and-after comparison of a drainage intervention.

[Thuning and Linderson’s 1986 Bussjösjön field study](https://lup.lub.lu.se/luur/download?fileOId=2543300&func=downloadFile&recordOId=2371167#page=9) describes a stream that formerly crossed the study area and was culverted south of the lake in 1954, reducing its drainage area. Its sediment discussion associates increased historical sedimentation with erosion and transport in the surrounding area. These observations do not quantify waterborne pollen or establish that the study's profiles are Neotoma core 39238. The [basin review](../../../../docs/report/source-relations/neotoma/bussjosjon-basin/README.md) retains incompatible site and inventory coordinates separated by 2.5264 km and does not admit a historical basin or BUS sample for LRA. The core-to-basin link therefore remains **unresolved**. Even if the stated point chronology and field history apply to the same physical lake, the two point ages precede the reported diversion; their missing age bounds and the unverified physical link prevent a causal timing claim.

## Fixed-response count scenarios

The pinned source request has 52 Betula and 8 Ulmus grains in a 60-grain modeled panel, within 1,838 reported pollen grains. The manifest binds the request and emitted deposition factors. For this conditional calculation, let a hypothetical contribution be removed from the observed two-taxon counts, hold the emitted deposition factors and requested productivity parameters fixed, and close the remaining two adjusted counts. Removing a count is a mathematical counterfactual, not an identification of an actual waterborne grain. The zero-input calculation reproduces the saved 56.55% Betula point estimate at its displayed precision.

| Hypothetical removed counts: Betula / Ulmus | Remaining panel | Betula share | Interpretation |
| --- | --- | ---: | --- |
| 0 / 0 | 52 / 8 | 56.550% | No extra input removed. |
| 26 / 4 | 26 / 4 | 56.550% | A proportional one-half contribution leaves the two-taxon share unchanged. |
| 12 / 0 | 40 / 8 | 50.029% | Betula-biased contribution just before the strict crossing. |
| 13 / 0 | 39 / 8 | 49.396% | One additional removed Betula count crosses below one half. |
| 0 / 4 | 52 / 4 | 72.245% | An opposing Ulmus-biased contribution raises the Betula share. |

For the Betula-only removal family, 13 is the first integer count that takes the share strictly below one half; equality is not counted as a strict crossing. With no scientifically justified limit on the hypothetical contribution, all 476 nonempty nonnegative integer removal pairs within the observed two-taxon counts are possible in this mathematical family, and the share ranges from 0 to 1. Those endpoints are not credible estimates of water transport. They show that an unconstrained attribution cannot determine a narrower share from this panel alone.

The calculation is conditional on the saved response and productivity profile, not a rerun of REVEALS for altered observations. A different productivity profile can move the threshold. It does not establish how many grains, if any, arrived by water; infer a before-and-after effect; validate the physical core, basin, chronological support or source permissions; or represent vegetation outside the two selected taxa. The other 1,778 reported pollen grains are not silently assigned to either selected taxon.

## Reproduce

From the repository root, using the locked development environment and a new output directory:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src \
  python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.bussjosjon_inflow \
  --repository "$PWD" --output "$PWD/artifacts/bussjosjon-inflow-sensitivity"
```

The producer verifies the pinned product manifest and the request, factor and result identities before comparing exact represented fractions. It refuses negative, noninteger, excessive or total-panel removals. To strengthen the scientific interpretation, identify the physical BUS core and its basin and dated inflow history, establish age support and quantify taxon-specific waterborne contributions on the same support. Until then this is a conditional sensitivity analysis, not a source-qualified water-transport attribution.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Under the fixed-response two-taxon scenario, the stated count removals yield the reported conditional shares.

**Unsupported claim.** The calculation does not establish waterborne pollen, physical core identity, a drainage effect or broader vegetation cover.

**Actual verification performed.** The source-bound producer checks the retained request and response identities and the represented removal calculations.

**Remaining input or review.** The physical core-to-basin link, age support and waterborne contributions remain unresolved. Resolver: source and basin evidence owners. Reopen when: matched physical and dated transport evidence is qualified.

**Cause category.** data|identity|comparability

**Consequence.** Hypothetical removed counts cannot be interpreted as measured water transport or a causal before-and-after effect.

**Precise next acceptance route.** Establish the core, basin and chronology correspondence, then measure taxon-specific transport on the same support.

**Negative or refused result.** The source-basin review does not admit the physical link, and the stated points precede the reported diversion.

**Matched denominator.** Two source samples; a modeled 60-grain Betula–Ulmus panel within 1,838 reported pollen grains.

Retained evidence: [point-REVEALS account](../bussjosjon-point-reveals/README.md), [basin review](../../../../docs/report/source-relations/neotoma/bussjosjon-basin/README.md).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
