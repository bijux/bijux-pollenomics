# Why large-site pollen can estimate regional vegetation

**Paper and question.** Sugita, S. (2007), “[Theory of quantitative reconstruction of vegetation I: pollen from large sites REVEALS regional vegetation composition](https://doi.org/10.1177/0959683607075837),” *The Holocene* **17**(2), 229–241. This is the first Landscape Reconstruction Algorithm (LRA) theory paper, commonly cited as **Sugita (2007a)**. It asks when pollen from large depositional sites can estimate a region's plant-cover composition despite heterogeneous vegetation. The distinction matters here because numerical agreement with a REVEALS program says nothing by itself about whether its inferred cover represents the vegetation around a particular core. [Indexed publisher citation and abstract](https://journals.sagepub.com/doi/10.1177/0959683607075837); [our source-specific method account](publication-correspondence/author-method-profile.md).

**Scoped conclusion.** The supplied full article supports a conditional regional method and describes its **POLLSCAPE simulations**, including landscape, transport and error assumptions. Multiple lakes approximately **100–500 ha** can reduce variation in the simulated landscapes; this is not a universal minimum basin size or measured accuracy at a Nordic core. Its target region is **10⁴–10⁵ km²**. Our separate author-R/native comparison covers **two later LandClim II example grids**. [Sugita 2007a, pp. 234–238](https://doi.org/10.1177/0959683607075837); [two-grid execution](publication-correspondence/author-example-reexecution.md).

## The modeled quantity and source roles

A pollen percentage divides the counted grains assigned to a taxon by a defined grain sum. It is not that taxon's share of land cover: taxa produce unequal pollen quantities, grains disperse differently, and a basin receives pollen from more than its immediate shore. **REVEALS** (“Regional Estimates of VEgetation Abundance from Large Sites”) uses large-site pollen and taxon-specific relative pollen productivity estimates (**PPEs**, called RPP in some sources), with dispersal and deposition assumptions, to estimate **regional cover fractions**. Pollen fall speed, lake or bog type and basin size influence the distance weighting. These input roles are explicit in Equation (5), Tables 1–2 and Appendices A–B of the full article, and in the separate [later LandClim author-method profile](publication-correspondence/author-method-profile.md). [Sugita 2007a, pp. 231–233, 238–239](https://doi.org/10.1177/0959683607075837).

```text
regional vegetation in a simulated or observed landscape
  → taxon-specific production and transport → large-site pollen counts
  → REVEALS with declared productivity, fall speed and basin assumptions
  → estimated regional taxon-cover composition
```

## Full source, equations and published scenarios

The supplied original journal PDF contains **13 pages**, printed **229–241**, including both appendices. Its filename is `sugita-2007-theory-of-quantitative-reconstruction-of-vegetation-i-pollen-from-large-sites-reveals-regional-vegetation.pdf`, **867,410 bytes**, SHA-256 `7a1cae00b2ffad9a11f814a8a8d0bb34f51145304e657bde0dc040f64e51e4ce`. The original remains unchanged outside the repository. Text, PDF metadata and selected page images were inspected; no publisher PDF or full-text extract is redistributed here. This supersedes the earlier abstract-only access limitation.

For a site, Equation (5) and Appendix B1 close the corrected grain vector:

```text
u_i = n_i / (alpha_i K_i)
V_i = u_i / sum_j(u_j)
```

Here `alpha_i` is relative pollen productivity and `K_i` the taxon-specific dispersal/deposition coefficient. Appendix A uses Prentice transport for bogs and mires and Sugita (1993) transport for lakes. The neutral lake expression uses the **lower unregularized incomplete gamma**, of shape 8, with the three arguments `b_i (Zmax−R)^(1/8)`, `b_i (Zmax+R)^(1/8)` and `b_i (2R)^(1/8)`, multiplied by `4πR/b_i^8`. The maintained implementation uses the same gamma expression, with the rounded neutral coefficient `b_i = 75.2 × fall_speed_i / wind_speed`, as retained by the [historical publication deposition consumer](../../packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/dispersal/publication.py). It establishes published formula provenance; it does not settle the later author's unresolved comment or qualify a physical basin. The paper distinguishes this lake approximation from the **Ring-Source** model used to generate simulated pollen. [Appendix A, p. 238](https://doi.org/10.1177/0959683607075837).

The source assumptions include circular basins without pollen-producing plants within them, nondirectional airborne transport, ground-level release and constant taxon productivity. Inlet and runoff pollen are excluded; the discussion explicitly warns about water-borne input. Distances and regional extent are measured from the basin **centre**, not its shore. The regional extent is **400,000 m** in these simulations. Neutral parameters are wind **3 m/s**, vertical coefficient **0.12**, horizontal coefficient **0.21**, and empirical turbulence parameter **0.25**; the unstable case uses **0.21**, **0.20** and **0.20**, respectively. The printed vertical coefficient has units **m^(1/8)**, rather than an ordinary SI diffusivity. [Table 1 and assumptions, pp. 231–232; Appendix A, p. 238](https://doi.org/10.1177/0959683607075837).

| Published input or denominator | Exact scope |
| --- | --- |
| Default taxa, PPE and fall speed (m/s) | Poaceae `1/.035`, Picea `1.77/.056`, Betula `8.94/.024`, Quercus `7.60/.035`, Fagus `6.73/.057`; the additional Pinus transport row is `5.71/.031`. |
| Default stand mixture | Matrix and three patch types occupy `.40/.30/.20/.10`; mean patch areas are `30±10`, `15±5`, `2±1 ha`. The five-taxon regional truth vector is `.423/.232/.144/.079/.122` in the order above. |
| Spatial construction | Random nonoverlapping circular patches in a `60×60 km` plot; vegetation beyond it to 400 km is homogeneous at the plot's mean composition. |
| Default sampling | Six randomly located lakes in the central `10×10 km` square per run, five runs, **30 lakes**; **1,000 grains** per lake. |
| Size and atmosphere comparisons | Radius sweep `20–2000 m`; this landscape's homogeneity threshold is `390 m` (about `48 ha`, significance `.05`). Atmospheric comparison uses `750 m` radius (about `177 ha`), 30 lakes and four simulated/fitted atmosphere combinations. |
| Larger-patch experiment | Patch type 1 varies `15–100,000 ha`, dominated by Picea or Pinus, in a `200×200 km` plot. This changes the appropriate basin-size threshold. |
| PPE covariance estimation | A separate **30-lake, 50 m radius** simulated set is input to the described `erv-v6.exe`; covariance is the inverse expected information matrix. Its numerical covariance array is not supplied. |

These are published settings and denominators, not recovered random landscapes or per-lake count/truth/output arrays. Table 1, Table 2 and the methods on pp. 232–235 supply the settings. A source inconsistency remains: the body on p. 234 calls the larger Figure 3 lakes **750 ha**, whereas that caption says **177 ha**, and p. 235 explicitly equates **750 m radius** with **177 ha**. The conflicting labels are not silently harmonized. The **100–500 ha** guidance therefore remains context-dependent; “large” is defined by statistical homogeneity, not a mandatory numerical cutoff. [Sugita 2007a, pp. 232–237](https://doi.org/10.1177/0959683607075837).

A separate [scalar calculation check](../../packages/bijux-pollenomics-lra/tests/unit/dispersal/test_lake_publication_arithmetic.py) uses the paper's five fall speeds, wind of 3 m/s, 750 m lake radius and 400 km extent with the literal Appendix A expression. In the recorded run, a 70-digit decimal evaluation and the maintained `publication_deposition` consumer differ by at most **2.35 × 10⁻⁸** in that expression's factor convention. For Poaceae the independent factor is **237,594.733686** at 750 m; using 375 m as the radius gives **70,424.400560**, a different support. These are calculated intermediate factors, not numerical values printed by the paper or a reproduction of its POLLSCAPE runs; physical units, basin applicability and ecological validation remain open.

## What this account establishes

| Evidence | Status | Reference |
| --- | --- | --- |
| reproducible calculation | Checked | [scalar calculation](../../packages/bijux-pollenomics-lra/tests/unit/dispersal/test_lake_publication_arithmetic.py) |
| published correspondence | Compared | [Sugita 2007a](https://doi.org/10.1177/0959683607075837) |
| historical production | Not established | none |
| measured vegetation | Not established | none |

The calculation checks the stated inputs and formula. The published paper supplies settings and methods; it does not supply the original simulation inputs or an independent vegetation measurement. Neither a citation nor an archived model result establishes those missing evidence roles.

## Error propagation and the maintained conditional law

Appendix B, pp. 238–239, treats the dispersal factors as fixed and includes uncertainty in multinomial grain proportions and PPE estimates. Equation B2 retains covariance between a corrected taxon term and its closure denominator; B4 retains cross-taxon multinomial and PPE covariance. Some covariance terms and the multisite mean/variance are approximated by a **delta-method/Monte Carlo hybrid**. The article does not specify the executable, complete joint sampling law, draw count or seed needed to reproduce that hybrid exactly. The paper's description of independently obtained PPE estimates does not establish that PPE and pollen counts are statistically independent in every application. [Appendix B](https://doi.org/10.1177/0959683607075837).

There is a specific printed-formula discrepancy under the appendix's fixed-`K_i` definitions: B3 puts `var(alpha_i)/(K_i² alpha_i²)` inside the relative-variance bracket for `q_i/(alpha_i K_i)`. Direct differentiation with fixed `K_i` instead gives the PPE contribution `var(alpha_i)/alpha_i²` inside that bracket. The page image confirms the printed extra factor; this is an analytical discrepancy, not a claimed publisher erratum. The maintained [fixed-site covariance consumer](../../packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/fixed_site_covariance.py) differentiates the closed inverse explicitly, combines fixed-total multinomial counting covariance with full PSD PPE covariance, and **declares zero count/PPE cross-covariance**. Its [joint consumer](../../packages/bijux-pollenomics-lra/src/bijux_pollenomics_lra/reconstruction/joint_fixed_site_covariance.py) additionally declares support/dependence across observations. Those are conditional mathematical laws with [independent analytical checks and finite-domain refusals](method-correspondence.md#conditional-covariance-numerical-domain-refusals), not literal replication of every printed B3 term or of Sugita's unspecified hybrid. The later historical bootstrap's omission of PPE covariance remains visible in its [source profile](publication-correspondence/author-method-profile.md).

## An exact later source-to-result trace

The trace below tests an **installed calculation**, not a 2007 observation. The released **LandClim II author example** identifies `WHH05` as a grid-512 lake with a **150 m radius**. Its raw source sample at **depth 16**, **1320 cal BP**, contains **301 counted grains** across 30 named fields; the author-prepared **1500 BP** interval vector has **297 grains** across ten positive taxa, with the four-grain difference accounted for by four named, one-grain excluded fields. The age falls inside `[1250,1750)` cal BP; 1500 BP is the interval label, not the sample's measured age. The prepared model uses 31 taxa, and the source parameter table has 31 PPE means and a 31 × 31 covariance axis. [Authenticated source-to-input trace](publication-correspondence/author-example-site-replay.md).

The author R release and installed native engine then produce a **WHH05 site-level REVEALS** estimate for that 1500 BP window. In the retained paired row, *Calluna vulgaris* has author-R mean **0.9248830793** and standard error (**SE**) **0.0468069771**, both fractional-cover units. The row is one modeled taxon fraction and its model SE, not a measured cover fraction. Across the 31 means the composition sums to one to numerical precision. The maximum absolute stored R/native residual among the window's means is **3.77476 × 10⁻¹⁵**, and among SEs **9.90527 × 10⁻¹⁶**. WHH05 contributes **eight of 25** supported windows in this example. These exact source identities and denominators make a calculation check possible while leaving ecological accuracy untested. [WHH05 account](publication-correspondence/author-example-site-replay.md); [paired rows](../../docs/report/publication-replay/landclim-author-example-correspondence/paper-correspondence.csv).

The wider comparison covers **17 prepared lake sites** in two grids, **25 bins**, **31 taxa**, and **184 of 425** possible site-bins with available support. It matches **14,074 declared regional and site-level mean/SE values** within the recorded numerical tolerances. The released source is a later LandClim II author example using a 2016 REVEALS implementation; it neither reproduces Sugita's POLLSCAPE scenarios nor proves the 2007 paper's simulated error claim for historical vegetation. [Execution report](publication-correspondence/author-example-reexecution.md); [method profile](publication-correspondence/author-method-profile.md).

## What remains unresolved and how to use this account

The full article now resolves the equation, parameter-table, atmospheric-regime and error-method access gaps. It does **not** supply the original random POLLSCAPE realizations, numerical PPE covariance array, complete count/truth/result arrays, or the programs described as available on request. Figures are published evidence, not an authenticated numerical output ledger. No new simulation, refit or ecological validation was run for this source comparison. For our later example, all 17 sites are lakes, so its agreement does not check bog transport; its historical PPE covariance propagation and 1,128-sequence archive provenance retain their separate limitations. [Source-specific profile](publication-correspondence/author-method-profile.md); [publication boundary](publication-correspondence.md).

Readers can inspect the [retained WHH05 trace](publication-correspondence/author-example-site-replay.md) and [two-grid result](publication-correspondence/author-example-reexecution.md) without private input bytes. To verify the two-grid governed execution report from the repository root:

```sh
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=packages/bijux-pollenomics-dev/src \
  .venv/bin/python -m bijux_pollenomics_dev.essd_reproduction.example_reexecution \
  --verify-report docs/report/publication-replay/landclim-example-reexecution/report.json
```

A fresh R/native reexecution requires the separately identified lawful author snapshot and pinned R dependency, as specified in the [reexecution instructions](publication-correspondence/author-example-reexecution.md). It cannot rerun the 2007 simulation.

The remaining source need is the original realized landscapes and basin positions, count/parameter/covariance/truth arrays, programs and output/error arrays, with terms permitting their intended use. The full paper and its published scenario settings are already available and are no longer missing inputs. A historical cohort still needs its own basin, chronology, taxon and transport support; the article alone supplies neither that support nor measured historical vegetation. No independent scientific endorsement, original figure reproduction or colleague reading outcome is recorded here.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Full Sugita 2007a theory, published scenario settings and error-method assumptions are compared with maintained consumers; the later exact WHH05 trace remains separate.

**Unsupported claim.** Original 2007 POLLSCAPE numerical reproduction or historical Nordic vegetation accuracy.

**Actual verification performed.** Source byte/hash and 13-page identity checks, full-text reading, selected appendix page-image comparison, and maintained-consumer inspection. No new model run.

**Remaining input or review.** Original realized landscapes, numerical covariance/count/truth/output arrays and usable source programs are absent. A proposed historical application needs separately supported physical and temporal inputs. Resolver: Original theory-paper/scenario custodian and qualified REVEALS reviewer Reopen when: Original realized landscape/basin/count/covariance/truth/output arrays and usable source programs permit exact simulation reproduction; a historical application requires its separately supported physical and temporal profile.

**Cause category.** data|assumption|comparability

**Consequence.** Published equations and later code parity do not establish original experiment reproduction or physical basin validity.

**Precise next acceptance route.** Authenticate original realized inputs, programs and numeric outputs for historical reproduction; use a separately declared supported profile for any new conditional reconstruction.

**Negative or refused result.** The printed B3 fixed-factor discrepancy is retained; unavailable original numerical arrays remain unevaluated.

**Matched denominator.** Original default simulations: 30 lakes, five default taxa and 1,000 grains per lake; later example: 17 sites, 184/425 supported site-bins and 31 taxa.

Retained evidence: [reports/science/reveals-theory-paper.md](reveals-theory-paper.md), [reports/science/publication-correspondence/author-example-site-replay.md](publication-correspondence/author-example-site-replay.md).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->

## Synthetic lake-deposition quadrature sensitivity

This experiment asks how the historical DISQOVER-compatible lake calculation
changes near its 2,000 m diameter step-size threshold, conditional on the same
fitted GPM-neutral airborne curve. It uses synthetic pollen counts and parameters;
there is no basin dataset, chronology, taxon mapping or ecological validation in
this comparison. The source implementation remains unchanged.

The inputs are a circular lake, basin diameters 500, 1,999, 2,000, 2,001 and 10,000 m,
100,000 m regional cutoff, 3 m/s wind, and fall speeds 0.01, 0.03 and 0.06 m/s.
For a downstream illustration the three ordered synthetic taxa have counts
`[30, 40, 30]`, equal PPE 1, and no uncertainty. Cover is reported as percent;
differences in cover are percentage points. No source-data reuse or redistribution
is needed.

The maintained calculation uses the fitted source cubic-Hermite curve, a 2 m
travel-distance grid, and receiver-radius steps of 2 m below 2,000 m diameter
and 10 m at or above it. It stops before the lake shore and divides by the area
at the last sampled radius. The separate reference reconstructs the same fitted
Hermite curve and integrates its absolute derivative with tensor Gauss-Legendre
quadrature, splitting the geometry at the lake edge. This tests integration
conditional on the fitted curve; it does not independently validate that curve,
the source's absolute-difference convention, or lake pollen physics. A separate
scalar adaptive integration of a linear-curve witness checks the inner geometry.

| Diameter (m) | Fall speed (m/s) | Source K | Continuous reference K | Source − reference |
| ---: | ---: | ---: | ---: | ---: |
| 500 | 0.01 | 0.2758683 | 0.2764930 | -0.0006246 |
| 500 | 0.03 | 0.2023433 | 0.2033547 | -0.0010114 |
| 500 | 0.06 | 0.0596910 | 0.0605613 | -0.0008703 |
| 1999 | 0.01 | 0.2232881 | 0.2234447 | -0.0001566 |
| 1999 | 0.03 | 0.1465437 | 0.1467712 | -0.0002275 |
| 1999 | 0.06 | 0.0355063 | 0.0356914 | -0.0001851 |
| 2000 | 0.01 | 0.2226937 | 0.2234247 | -0.0007311 |
| 2000 | 0.03 | 0.1457377 | 0.1467518 | -0.0010141 |
| 2000 | 0.06 | 0.0350052 | 0.0356840 | -0.0006788 |
| 2001 | 0.01 | 0.2226026 | 0.2234048 | -0.0008022 |
| 2001 | 0.03 | 0.1456330 | 0.1467324 | -0.0010994 |
| 2001 | 0.06 | 0.0349520 | 0.0356765 | -0.0007245 |
| 10000 | 0.01 | 0.1564845 | 0.1566933 | -0.0002088 |
| 10000 | 0.03 | 0.0887538 | 0.0890176 | -0.0002638 |
| 10000 | 0.06 | 0.0166452 | 0.0168044 | -0.0001591 |

The continuous column uses 1,024 receiver and 2,048 travel-distance nodes.
Across all fifteen cases, the absolute difference from 512 by 1,024 nodes was
at most 6.4e-7. This is an observed convergence check, not a rigorous error
bound. Source-grid reconstruction agrees with the maintained scalar result to
1e-13 in all fifteen reported cases. Each continuous integral includes the source expression's
unweighted tail from twice the basin radius to the regional cutoff.

For fall speed 0.03 m/s, the following sequential controls show how the result
changes when the denominator, receiver grid and inner travel-distance integration
are changed. Both 1 m receiver-grid columns omit the interval between the last
grid point and the true shore; the continuous column integrates the full radius.
These steps interact and are not independent error components.

| Diameter (m) | Source K | Same grid, full-area denominator | 1 m receiver grid, source inner grid | 1 m receiver grid, continuous inner | Full continuous reference |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1999 | 0.1465437 | 0.1461042 | 0.1459970 | 0.1460426 | 0.1467712 |
| 2000 | 0.1457377 | 0.1428375 | 0.1462425 | 0.1462880 | 0.1467518 |
| 2001 | 0.1456330 | 0.1425923 | 0.1459590 | 0.1460046 | 0.1467324 |

For the synthetic three-taxon counts, unrounded B1 cover using source versus
continuous-reference factors is `[10.7293, 21.7976, 67.4731]` versus
`[10.7639, 21.8493, 67.3869]` at 1,999 m,
`[10.6393, 21.6764, 67.6843]` versus `[10.7629, 21.8482, 67.3888]`
at 2,000 m, and `[10.6306, 21.6654, 67.7041]` versus
`[10.7620, 21.8472, 67.3908]` at 2,001 m. The source-compatible REVEALS
workflow rounds each simulated cover to three decimal percentage points before
summary; for 2,000 m it emits `[10.639, 21.676, 67.684]`. The largest
illustrated unrounded shift is 0.313 percentage points. Replacing only the source denominator with
full lake area multiplies all three factors by the same constant and therefore
does not change normalized cover. The 1 m diameter comparisons mix a geometry
change with the source grid switch; they do not identify a real-basin error.

Reproduce the table from the repository root with:

```sh
PYTHONPATH=packages/bijux-pollenomics-lra/src python packages/bijux-pollenomics-lra/tests/reference/lake_deposition/quadrature.py
```

The reference is conditional on the selected curve and synthetic support, and
its observed convergence does not establish empirical accuracy, uncertainty
coverage, or a corrected production model.
