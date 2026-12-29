# Swedish regional operator comparison

This is a conditional numerical comparison for the public Bökesjön Neotoma pollen dataset 54001, collection unit 39241 and selected LANDCLIM chronology 38422. Native samples 552391 and 552390 have reported point ages 10 and 59 years BP and no age bounds; the request pools 355 Betula, 9 Fraxinus and 11 Ulmus grains in `[0,100)` BP. Those 375 selected grains are a three-taxon panel, not the 1,070-grain full pollen total. The [source assessment](../bokesjon-pilot/README.md) and [source packet](../../../../data/neotoma/raw/bokesjon-core-sources/README.md) record the input identities and notices. Attribute the Neotoma Paleoecology Database, European Pollen Database, Marie-José Gaillard-Lemdahl and chronology contributor Anna-Kari Trondman. The public pollen metadata declares [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); the packet retains the additional notices. The private workbook is not used.

The source-compatible host was freshly run using a declared 160 m lake diameter, neutral Gaussian-plume model, 100,000 m regional cutoff and the public LandClim productivity profile: Fyfe, Ralph M; Githumbi, Esther; Trondmann, Anna-Kari; Mazier, Florence; Nielsen, Anne Birgitte; Poska, Anneli; Sugita, Shinya; Woodbridge, Jessie; LandClimII contributors; Gaillard, Marie-José (2021), *A full Holocene record of transient gridded vegetation cover in Europe*, [PANGAEA 937075](https://doi.org/10.1594/PANGAEA.937075), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Its [retained product](host-product/manifest.json) has manifest SHA-256 `b6d8c41233345cf35628a26ff469e7fd7fb75ba8d12e86c3634c656c92afa9f1`. It reports 78.475%, 9.314% and 12.211% for the selected taxa. The [comparison](comparison.json) retains the counts, taxon order, PPEs, emitted deposition factors, unrounded current outputs, exact rational reference, signed differences and controlled refusals. Its SHA-256 is `cc6662bb00d0cd5b01978c80d0455034af5d41ed9c3296c42d0d1936939d90b1`.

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
python -c 'from pathlib import Path; from bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.retained import verify_retained; root=Path.cwd(); verify_retained(root, root/"reports/science/pollen-reconstruction/swedish-regional-comparison", expected_report_sha256="cc6662bb00d0cd5b01978c80d0455034af5d41ed9c3296c42d0d1936939d90b1")'
```

The retained original lock and newly declared execution lock are distinct. The recorded lock and runtime identities do not by themselves prove that the installed environment matches the lock. Source and owner hashes are checked around the calculation, but this is not an atomic snapshot and does not authenticate transitive runtime dependencies.

## Published southern Swedish benchmark

O’Dwyer, Marquer, Trondman and Jönsson (2021), [*Spatially Continuous Land-Cover Reconstructions Through the Holocene in Southern Sweden*](https://doi.org/10.1007/s10021-020-00594-5), *Ecosystems* 24, 1450–1467, used 41 small-site LOVE records and four large-lake REVEALS inputs. The study modeled 25 pollen types, with separate lake and bog dispersal models, then interpolated local distance-weighted vegetation into five land-cover classes. Its Table 1 selected 15 calibrated-BP windows from 44 candidate windows. Its Table 2 places both *Cerealia*-t and *Secale cereale* in open land and arable land. These classes overlap. The article is licensed CC BY 4.0. Use of underlying pollen records and supplementary files requires separate permission review.

This retained result is a three-taxon, one-lake regional REVEALS calculation on `[0,100)` BP. The study reports local LOVE estimates and interpolated classes based on 25 pollen types. The study’s selected recent windows have bounds 0–50 and 50–100 BP. Each overlaps the retained window with different bounds. The article’s endpoint convention remains unresolved here. The named site and core, chronology, pollen denominator and data-use crosswalks remain unresolved. A direct residual, replication or numerical accuracy comparison with the published study is therefore unavailable. A future comparison requires independently qualified common support.

The author’s [2019 Lund thesis](https://lup.lub.lu.se/luur/download?fileOId=8997921&func=downloadFile&recordOId=8997920), Table 3 on page 17, lists Bökesjön as BOKE at 55°34′32″N, 13°26′15″E, a lake of 2 ha and 80 m radius. The retained Neotoma source identifies dataset 54001, site 28872 and collection unit 39241 as Bökesjön/BOKE, with site coordinates 55.57556°N, 13.4375°E. The name, handle and rounded site coordinates support a candidate site match. The source reports no core GPS or site area, and Table 3 has no Neotoma core identifier. The retained request declares a 160 m lake diameter, numerically equal to the thesis’s 80 m radius. Physical core ancestry and the historical geometry remain unresolved. The journal’s four named REVEALS inputs are Fiolen, Kansjön, Trummen and Krageholmssjön. The thesis BOKE row is a local-site candidate and does not make the retained regional run one of those four inputs.

The publisher lists electronic supplementary material and refers to Table A1 for the 45-record metadata. The publisher article and candidate supplementary URLs returned HTTP 503 in the direct retrieval attempted here. The A1 supplement and its precise file identity were not recovered, so its full cohort and core crosswalk remain unchecked. Access to the public thesis establishes no permissions for its underlying pollen dataset or the journal supplement.

The article’s leave-one-out RMSE assesses interpolation of LOVE point estimates. Independent measured vegetation error for this REVEALS calculation remains unmeasured. Its separate CORINE comparison uses 2012 land-cover classes against the 2010–1950 interpolated window and has different spatial and temporal support. An error estimate for the retained regional product remains unavailable.

Reopen the retained comparison and print its window relations and refusal:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.regional_comparison.southern_benchmark --repository "$PWD"
```

This command verifies the retained comparison and product through their existing owner before reading the case. It uses the published Table 1 bounds as transcribed facts. Article and underlying data bytes require separate retrieval and authentication. Verification and subsequent reads occur outside an atomic snapshot.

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
