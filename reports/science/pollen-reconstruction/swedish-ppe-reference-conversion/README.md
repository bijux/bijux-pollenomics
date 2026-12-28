# Swedish pollen-productivity reference conversion

The [retained Swedish parameter-transfer report](../../../../docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/README.md) applies a single PANGAEA.937075 edition to several conditional panels. This comparison asks whether a change of reference within that edition preserves both the estimated composition and its conditional uncertainty. It uses the retained Bussjösjön source case, Neotoma dataset 53995 and chronology 38418. The case uses 66 of 69 original samples in 21 occupied windows, five transport responses, and a 21-taxon hypothesis panel. Its `Cerealia-t` component uses a large-grass proxy. The conversion retains actual source presence, imposed zeros, panel grain counts and residual reported grains at each window.

For PPE vector \(p\) and positive reference \(p_r\), the new ratios are \(u_i=p_i/p_r\). The ratio Jacobian is \(J_{ij}=\delta_{ij}/p_r-p_i\delta_{rj}/p_r^2\), and the first-order covariance is \(J\Sigma J^T\). The reference row in the ratio covariance is zero. Variation in the old Betula coefficient induces shared covariance between other ratios even under the original working diagonal PPE covariance. The fixed-site producer tests the source and converted parameters with the same counts, transport, count-sampling assumptions and conditional comparison tolerance. A separate Decimal quotient derivative checks the reconstructed composition and PPE covariance. Keeping only the marginal variances of the converted ratios changes the propagated covariance in the retained cases. This working covariance supplies neither a joint posterior nor independent empirical observations.

The same-profile cycle checks the exact Poaceae → Betula → `Cerealia-t` ratio against the direct Poaceae → `Cerealia-t` ratio. It tests algebra within one edition. The historical comparison separately reads Sugita et al. (1999) values in [PANGAEA.922661](https://doi.org/10.1594/PANGAEA.922661), Table A1, and finds correspondence with the attributed ratios printed in [Hellman et al.](https://doi.org/10.1007/s00334-008-0149-7), Table 3. The 0.48 Graminae-to-Juniperus estimate gives ratios \(25/12\) and \(73/24\), within 0.005 of the printed 2.08 and 3.04. Table A2 excludes study 37 from the compilation. The original workbook cells, printed labels and use scope remain separate. The study has no qualified joint uncertainty for this conversion. The comparison supplies no exchangeable cross-study parameters or new taxon mapping.

## Reproduce the private comparison

Use the locked development environment with the `site-plates` extra for PDF reading. Supply the original PANGAEA Tables A1 and A2 and an authorized copy of the Hellman article. Work from the repository root. The command authenticates the existing capture owner and exact input bytes, and places the result in the private artifact directory.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.parameter_reference \
  --table-a1 "$SUGITA_TABLE_A1" --table-a2 "$SUGITA_TABLE_A2" \
  --hellman "$HELLMAN_SAMPLING_PDF" \
  --output artifacts/ppe-reference-conversion/comparison.json
```

Repeat the command in the same locked environment with `--verify` instead of `--output` to reopen the original inputs, repeat the numerical and historical checks, and compare the saved artifact. Original reports, workbook bytes and publisher PDF remain in their existing custody. Keep the generated comparison private. Eligible regional open-land and cereal results, transferable edges between independently admitted source profiles and their joint dependence remain unavailable here.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** Re-expressing the declared Bussjösjön PPE scenario from Poaceae to Betula preserves the fixed-site conditional estimates and covariance when the transformed shared covariance is retained.

**Unsupported claim.** An eligible regional Open Land or cereal comparison, transferable cross-study parameter graph, calibrated PPE uncertainty or empirical vegetation validation remains unavailable.

**Actual verification performed.** The same counts and response vectors were evaluated under both parameterizations across all 105 retained window and transport combinations. An independent Decimal calculation checked the original quotient derivatives. All compared published marginal points and available covariance matrices met the absolute tolerance of 2 × 10⁻¹³. Two original Sugita ratios agree with the separately read printed Hellman values at their stated rounding precision.

**Remaining input or review.** Swedish regional eligibility, independently qualified profile edges and their joint dependence require additional source evidence. Resolver: regional reconstruction and productivity source owners. Reopen when: the same regional targets have compatible qualified taxon panels, source editions and joint uncertainty authority.

**Cause category.** data|identity|comparability|uncertainty

**Consequence.** The conditional large-grass proxy stays distinct from a measured cereal or Open Land result. Historical value correspondence stays distinct from an independently observed cycle.

**Precise next acceptance route.** Qualify the competing parameter profiles, compare supported direct and indirect edges, and rerun matched regional purposes with their documented covariance or explicit bounds.

**Negative or refused result.** Removing shared reference covariance changes all 105 conditional PPE covariance results. Historical joint uncertainty and regional impact are recorded as unavailable.

**Matched denominator.** One native dataset, 66 selected of 69 original samples, 21 occupied windows, five transport responses and a shared 21-taxon hypothesis panel.

Retained evidence: [Swedish parameter-transfer report](../../../../docs/report/pollen-reconstruction/swedish-parameter-transfer-scenarios/report.json), [Bussjösjön source scope](../bussjosjon-point-reveals/README.md), [PANGAEA.922661](https://doi.org/10.1594/PANGAEA.922661), [Hellman et al.](https://doi.org/10.1007/s00334-008-0149-7).

<!-- scientific-verification-and-limits:end -->
