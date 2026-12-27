# Swedish counting protocols and cereal detection

The private counting-protocol review inventories the source and sample owners in the Swedish register and retains available source method notes, attribution, source-use decisions and unresolved stopping rules. It distinguishes a source-reported back-calculation from an observed counting effort. The output is an internal review bundle; it does not establish a historical terrestrial pollen sum, a cereal detection limit or a national reconstruction.

The retained source register used in the initial review contains 106 datasets and 5,926 samples, including records whose country remains unassigned. Source notes for datasets 44727 and 44763 describe an assumed 200-grain sum used for back-calculation; these values are not recorded counting effort. The review retains same-site literature leads without assigning those protocols to native samples: [Giesecke (2004), p. 14](https://www.diva-portal.org/smash/get/diva2%3A165274/FULLTEXT01.pdf), describes at least 1,000 pollen and spores in nearly all study samples and a separate extended Picea count; [Schroeder (2019), p. 16](https://lup.lub.lu.se/luur/download?fileOId=8985529&func=downloadFile&recordOId=8985524), reports 1,000 pollen per sampled level in a Bussjösjön study. Neither lead is bound to the registered native samples or a cereal supplementary scan. The primary counting and supplementary-scan rules are unverified for the present sample frame. The matched Swedish cereal endpoint comparison is withheld until the source protocols, reporting decisions and compatible denominators are established.

The controlled figure and table compare a fixed count of 100, a Poisson-area count with expectation 100, and stopping on first detection or at 100 grains. Each grain has a fixed independent target probability. Fixed-area detection and estimator moments condition on a nonempty count; its zero-count probability is recorded separately. These are model calculations, not measurements of historical Swedish counting practices. The naive observed fraction under an adaptive stopping rule is not assumed unbiased.

A complete checkout with its locked development environment can build the private bundle using the registered source snapshot, source-use capture and source register:

```sh
python -m bijux_pollenomics_dev.source_completion.neotoma.counting_protocols.review \
  --repository . --raw-root "$RAW_ROOT" --normalized-root "$NORMALIZED_ROOT" \
  --register "$REGISTER" --register-sha256 "$REGISTER_SHA256" \
  --retained-screen "$SCREEN" --policy "$POLICY" \
  --capture-receipt "$CAPTURE_RECEIPT" --trusted-capture-sha256 "$CAPTURE_SHA256" \
  --public-responses "$PUBLIC_RESPONSES" --historical-records "$HISTORICAL_RECORDS" \
  --output artifacts/counting-protocol-review
```

The new output directory must not exist. `dataset-protocols.csv` and `sample-protocol-status.csv` preserve the source inventory and unresolved dispositions. `controlled-stopping-rules.csv`, `detection.svg` and `estimator-bias.svg` record the declared synthetic comparison, including conditional versus unconditional expected counting effort. `receipt.json` identifies the source snapshot, input and output hashes, per-source use decisions, generating command and producer identities. Source values are not authorized for public redistribution by this private review.

The original counting sheets, supplementary scan scopes and compatible matched cereal endpoint cohort remain necessary for an empirical comparison. Unknown or unreported cereal observations are not measured zeroes. The source-accounting denominator constraints are owned by the [pollen count balance](../../../../docs/report/source-relations/neotoma/swedish-count-balance/README.md); candidate count totals are not an authenticated investigator pollen sum.


<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The private source inventory and declared stopping-rule models distinguish reported protocols from controlled hypothetical counting outcomes.

**Unsupported claim.** The assumed 200-grain back-calculation is not observed counting effort, an original pollen sum or a cereal detection limit.

**Actual verification performed.** The review retains source owners and use decisions and compares fixed-count, fixed-area and adaptive controls under their stated model.

**Remaining input or review.** Counting sheets, supplementary scan scopes and a compatible endpoint cohort are unverified. Resolver: source and protocol reviewers. Reopen when: source-specific counting and reporting evidence is matched.

**Cause category.** data|protocol|comparability

**Consequence.** Unreported cereal counts cannot be treated as zero or used to claim a matched empirical detection comparison.

**Precise next acceptance route.** Bind original protocols, scan scopes and denominator evidence to native samples and a compatible cohort.

**Negative or refused result.** The matched Swedish cereal endpoint comparison remains withheld, and the literature protocols are not assigned to native samples.

**Matched denominator.** The retained inventory contains 106 datasets and 5,926 samples, including unassigned-country records; model controls use their explicitly stated counting rules.

Retained evidence: [pollen count balance](../../../../docs/report/source-relations/neotoma/swedish-count-balance/README.md), [counting-protocol producer](../../../../packages/bijux-pollenomics-dev/src/bijux_pollenomics_dev/source_completion/neotoma/counting_protocols/review.py).

This account preserves the verification scope and source limitations; rendering these statements does not rerun or qualify the underlying science.

<!-- scientific-verification-and-limits:end -->
