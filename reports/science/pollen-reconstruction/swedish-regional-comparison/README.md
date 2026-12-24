# Swedish regional operator comparison

This is a conditional numerical comparison for the public Bökesjön Neotoma pollen dataset 54001, collection unit 39241 and selected LANDCLIM chronology 38422. Native samples 552391 and 552390 have reported point ages 10 and 59 years BP and no age bounds; the request pools 355 Betula, 9 Fraxinus and 11 Ulmus grains in `[0,100)` BP. Those 375 selected grains are a three-taxon panel, not the 1,070-grain full pollen total. The [source assessment](../bokesjon-pilot/README.md) and [source packet](../../../../data/neotoma/raw/bokesjon-core-sources/README.md) record the input identities and notices. Attribute the Neotoma Paleoecology Database, European Pollen Database, Marie-José Gaillard-Lemdahl and chronology contributor Anna-Kari Trondman. The public pollen metadata declares [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the packet retains the additional notices. The private workbook is not used.

The source-compatible host was freshly run using a declared 160 m lake diameter, neutral Gaussian-plume model, 100,000 m regional cutoff and the public LandClim productivity profile: Fyfe, Ralph M; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; Gaillard, Marie-José (2021), *A full Holocene record of transient gridded vegetation cover in Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Its [retained product](host-product/manifest.json) has manifest SHA-256 `25c80ea5b40a4c383858fbf6ab249fde959440c61e7515d25113065c956e20af`. It reports 78.475%, 9.314% and 12.211% for the selected taxa. The [comparison](comparison.json) retains the counts, taxon order, PPEs, emitted deposition factors, unrounded current outputs, exact rational reference, signed differences and controlled refusals. Its SHA-256 is `745c2c70b99baac08758d3e5b0b2a31115f3887fc4344821df3aa391b86812d0`.

The separately implemented reference treats each supplied binary64 count, PPE and host-emitted factor as an exact represented value, divides count by PPE and factor using rational arithmetic, then closes the weights to 100%. The largest absolute observed difference for this case is approximately `7.86e-15` percentage points. Acceptance in the machine record uses an absolute tolerance of `1e-10` percentage points and, for positive components, a relative tolerance of `1e-10`; the rounded host table is compared within `0.000501` percentage points. These are checks for the declared cases, not a general floating-point error proof. The reference and host share the REVEALS equation and the host's deposition factors; this is independent arithmetic, not an independent transport model.

Reordered taxa, a one-grain perturbation, structural zero, missing factor, zero total and two extreme positive-response controls are retained. Missing support and zero totals are refused. For a deterministic box allowing each nonzero weight to vary by 1%, the receipt gives each component's marginal range; those endpoints need not be jointly attainable and the box is not an empirical or probabilistic uncertainty model. The exact local absolute Jacobian row sums with respect to positive log weights are approximately 0.338, 0.169 and 0.214; structural zero weights are held fixed. Their general upper bound is one half for cover fractions. This quantifies conditional normalization sensitivity, not PPE, chronology or model-form uncertainty.

The [DISQOVER 0.9.14 source archive](../../../../packages/bijux-pollenomics-lra/vendor/disqover_0.9.14.tar.gz) is pinned and reviewed under its [GPL-2.0-or-later notice](../../../../packages/bijux-pollenomics-lra/NOTICE). Its regional source offers both neutral Gaussian plume and unstable Lagrangian stochastic transport. A direct comparison must match the chosen method, geometry, parameters and axes; the two transport models are not interchangeable. No fresh R execution is asserted here. The existing [historical R certificate](../../../../docs/report/method-certification/original-r-reference/README.md) is a separate bounded comparison, and the Python engine is an adaptation of DISQOVER rather than an independent implementation of that source.

Generate a new local result from the retained sources and separately archived execution lock:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.workflow \
  --repository "$PWD" --output "$PWD/artifacts/regional-operator-comparison"
```

The output directory must be absent. It contains the full host product and `comparison.json`. A new execution records its own runtime and product identity, so compare the declared numerical results and tolerances rather than expecting its manifest digest to match the retained run. The verifier can check the retained report against its externally supplied digest, source request, separately archived dependency locks, saved product and rational arithmetic:

```sh
python -c 'from pathlib import Path; from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.retained import verify_retained; root=Path.cwd(); verify_retained(root, root/"reports/science/pollen-reconstruction/swedish-regional-comparison", expected_report_sha256="745c2c70b99baac08758d3e5b0b2a31115f3887fc4344821df3aa391b86812d0")'
```

The retained original lock and newly declared execution lock are distinct. The recorded lock and runtime identities do not by themselves prove that the installed environment matches the lock. Source and owner hashes are checked around the calculation, but this is not an atomic snapshot and does not authenticate transitive runtime dependencies.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The declared current host regional calculation agrees with exact represented-input rational closure on the stated source panel and numerical controls within their recorded tolerances.

**Unsupported claim.** This comparison does not establish source truth, transport accuracy, historical basin geometry, national coverage, independently observed vegetation or ecological validation.

**Actual verification performed.** The public request and retained product were pinned, historical and current dependency locks were separately checked, a current host product was generated and reopened, and the rational reference and refusal controls were exercised.

**Remaining input or review.** Joint chronological and parameter uncertainty, historical geometry, physical representativeness and independent matched vegetation observations are unresolved. Resolver: qualified pollen, chronology, transport and reference-data reviewers. Reopen when: independently qualified physical inputs and matching observations become available.

**Cause category.** assumption|data|comparability|qualified review

**Consequence.** Treat this as a three-taxon conditional numerical comparison, not an expanded Swedish reconstruction.

**Precise next acceptance route.** Qualify physical basin and dispersal assumptions, source coverage and independent same-support observations before interpreting or extending the result.

**Negative or refused result.** Zero pollen support and a missing deposition factor are refused; no unavailable R result or unknown ecological uncertainty is filled in.

**Matched denominator.** Two point-aged samples contribute 375 selected grains in three taxa, within 1,070 total reported pollen grains.

Retained evidence: [comparison](comparison.json) and [host product](host-product/manifest.json).
<!-- scientific-verification-and-limits:end -->
