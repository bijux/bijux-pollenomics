# Synthetic source-dependent taxon reporting

For source s, let latent taxon composition pₛ be closed and let a taxon-i label be independently retained with probability qₛᵢ. Conditional on a retained label, its composition is rₛᵢ=pₛᵢqₛᵢ/Σⱼpₛⱼqₛⱼ. A zero denominator means no recorded support and is refused. For a fixed positive number nₛ of independently retained labels per source, the pooled sample proportion has expectation Σₛ nₛrₛᵢ/Σₛnₛ. It equals the corresponding fixed-weight latent target precisely when those two weighted sums agree; equal positive reporting across taxa within each source is a sufficient condition, not a necessary one. This is an estimator-expectation statement conditional on fixed recorded sample sizes, not a claim that an arbitrary ratio with random denominator is unbiased.

With latent (1/2,1/2), reporting (1,1/2) gives recorded composition (2/3,1/3). The same observed law also arises from latent (2/3,1/3) with reporting (1,1), so unknown reporting is not identified by recorded proportions alone. Reporting probabilities may themselves depend on source composition: for example a source may choose q₂=1/2 when p₁≤1/2 and q₂=1 otherwise. Under that rule p=(1/2,1/2) records (2/3,1/3), whereas p=(3/4,1/4) records (3/4,1/4). A true zero, a missing label and a taxon reported with zero recorded counts are distinct states. `reported_composition` checks these fixed-probability controls, and `reporting_svg` renders the synthetic contrast.

For count-dependent reporting, let X~Binomial(n,p) and let the source report X=k with declared probability qₖ. The observed likelihood has P(reported k)=P(X=k)qₖ and P(unreported)=ΣₖP(X=k)(1−qₖ), with unreported a separate outcome. With n=1, p=1/2, q₀=1 and q₁=1/2, the masses are reported zero 1/2, reported one 1/4 and unreported 1/4. Coding every unreported outcome as zero gives an apparent one proportion 1/4 instead of 1/2. `observed_count_law` retains all three outcomes, including the n=0 case.

| Source status | Protocol | Interpretation |
| --- | --- | --- |
| Synthetic equal reporting | equal positive q | retained proportions match latent proportions |
| Synthetic selective reporting | q varies by taxon or count | target requires the stated reporting model |
| Swedish registry protocols | not qualified here | reporting probabilities and unreported labels remain unknown |

Source-qualified SEAD and Neotoma protocols, comparable taxon concepts, Swedish eligible counts and data rights are still needed; absence of a taxon cannot determine q. This model does not infer registry-level selection from missing metadata. Related taxonomy and reporting work is #2631 and #2704.

Render the synthetic figure after creating `artifacts` with `PYTHONPATH=packages/bijux-pollenomics/src python -c "from bijux_pollenomics.analysis.lra.inverse_certificates.taxon_reporting import reporting_svg; print(reporting_svg())" > artifacts/taxon-reporting.svg`.
