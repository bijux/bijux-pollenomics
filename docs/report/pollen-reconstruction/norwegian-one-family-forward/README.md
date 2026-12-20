# Norwegian one-family pollen forward development

Two actual calibrated training cores, Mukkavaara (dataset 4286, chronology 30602) and Rattuvarri (4372, 25351), predict the literal Betula/Poaceae pollen panel at the already exposed Dalmutladdo target (20034, 11601). Both training cores share primary publication 1096; retained secondary reference 1149 does not create another independent family. This is a conditional cross-core development result.

The declared support extends workbook grids 1486 and 1436 within 100 km of the native target point. The assumed static receiver radii are 252, 98 and 160 m, with land annuli from the receiver edge to 100 km, wind 3 m/s and the source's empirical metre-based coefficient 0.12. Every admitted sample has actual integer NISP pollen counts for both literal labels; missing rows remain refusals. Native calibrated BP points relative to AD 1950 determine half-open windows. Native age bounds are preserved privately; most admitted training bounds cross windows and all 72 target bounds are missing. No interpolation or calibration is performed.

The source census admits 55/56 Mukk, 30/32 Rattu and 72/72 Dalmut samples. Both training cores support 20 windows; 18 have target outcomes, with 17,935 unique paired target panel counts. All 20 windows generate all three predictions. The complete 60-vector ledger is written and hashed before a separate scoring loop reads its frozen predictions. Two older windows retain absent target outcomes, yielding 54 scored and six unscored method records. The target data were previously inspected; this is not untouched confirmation.

The physical inverse uses

\[
U_i=\sum_s \frac{n_{si}}{K_{si}p_i},\qquad c_i=\frac{U_i}{\sum_jU_j}.
\]

Forward closure at the target gives

\[
\operatorname{close}(K_{\mathrm{target},i}p_i c_i)
=\operatorname{close}\left(K_{\mathrm{target},i}\sum_s\frac{n_{si}}{K_{si}}\right).
\]

Positive shared PPE cancels from this pollen prediction. Lower pollen scores therefore cannot identify PPE or validate reconstructed vegetation cover. Conditional training-cover covariance still includes fixed-total multinomial counts and shared diagonal PPE variance, with count-site independence and zero count–PPE cross-covariance as working assumptions. Unknown shared investigator and chronology correlations are omitted; no forward predictive uncertainty or empirical coverage is claimed.

All three methods share the same observed source/window/spatial support. Equal-window squared panel-fraction error is 0.0046395958 for the physical method, 0.0047549467 for count-pooled pollen and 0.0049424239 for the equal-source mean. The physical method has lower error in 18/18 windows against count pooling and 15/18 against equal-source averaging; windows 17, 19 and 21 retain poorer physical results. Both equal-window and target-count-weighted summaries and every paired contrast remain in comparisons.json. The improvement is modest development evidence, not ecological truth.

The actual native collector exited 0 with 15 source controls. An independent Decimal50 consumer checked 632 saved cover, covariance, prediction, score and contrast cells, with maximum absolute difference 1.6914e-16. Its own scalar circle-lens integration checked the two new 252 m response tuples across 40 window/taxon uses, with maximum factor difference 2.8872e-13. Existing 98/160 m qualifications cover only their exact reused tuples. Error and convergence estimates are numerical diagnostics, not rigorous bounds or empirical transport validation.

The original numerical report's pending flag is retained unchanged because it preceded the oracle. Separate later review and native-terminal hashes establish the scoped numerical qualification. The maintained writer replays this retained account and does not rerun the model. Native per-sample counts, age bounds and identifiers stay in the private qualified source store. Rights, qualified external review, two independent training families, full taxon panels, historical reproduction, vegetation accuracy and untouched validation remain open.

Producer module: `bijux_pollenomics_dev.source_completion.pollen_reconstruction.norwegian_one_family_forward.producer`. Its pinned source descriptor is `configs/ci/qualified-report-sources/norwegian-one-family-forward.json`; the ordinary artifact output contains only report.json, comparisons.json, assumptions.json and source-account.json.

At clean repository commit `ccf3631ab872f0c17de43e56d466c6284192c6ca`, the configured report owner ran separate reference and replay lanes against the 36-file qualified snapshot. Both reproduced the four tracked account products byte for byte. A different source root without that snapshot was refused before output. This checks the retained account writer and source identities; it does not rerun the model, physical integration or numerical oracle, and it does not establish analytical rights.

To repeat the configured check from a clean checkout, set `source_root` to the separate qualified snapshot store containing `nordic/norwegian-one-family-forward/manifest.json`, and use an unused artifact directory:

```sh
source_root="/path/to/qualified-scientific-sources"
mkdir -p artifacts/jobs/norwegian-forward-owner
python -m bijux_pollenomics_dev.ci.report_rebuild plan \
  --repo-root . --policy configs/ci/reproducible-report-build.json \
  --output artifacts/jobs/norwegian-forward-owner/plan.json
for lane in reference replay; do
  python -m bijux_pollenomics_dev.ci.report_rebuild.configured_owner \
    --repository . --plan artifacts/jobs/norwegian-forward-owner/plan.json \
    --lane "$lane" --owner-id pollen-reconstruction/norwegian-one-family-forward/account-products \
    --source-root "$source_root" --evidence-root "artifacts/jobs/norwegian-forward-owner/$lane"
done
```

Each lane validates the snapshot and compares its four output bytes with the tracked products. A new commit needs a new bound plan and receipts; the result above belongs to the named commit.

For an additional numerical check of the retained homogeneous-cover target calculation, the same source-bound producer accepts `--check-forward`:

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.norwegian_one_family_forward.producer \
  --repository . --source-root "$source_root" \
  --output artifacts/jobs/norwegian-forward-owner/checked-account --check-forward
```

The opt-in check compares 40 two-taxon fractions from the checked one-ring profile with the 20 retained physical predictions at an absolute tolerance of 1e-12. Its printed aggregate includes the checked engine and retained source identities; the four ordinary account files remain unchanged. The target response and PPE come from the authenticated snapshot. This is a correspondence check on the previously exposed result, with a homogeneous-cover assumption and the stated static radius; it is not a new fit, an outcome-blind evaluation, a geometry qualification, an independent vegetation comparison or permission to use the source.


<!-- scientific-account-route:begin -->
## Scientific verification and limits

Source-bound conditional reconstruction or exposed pollen development wrapper; own source assumptions and exact scored/refused populations must be preserved alongside account links.

**Supported claim.** On the declared two-label/geometry/point-window support, two calibrated Norwegian training cores from one primary-publication family predict exposed Dalmutladdo pollen. Physical, count-pooled and equal-source methods are compared on identical support, preserving poorer physical contrasts.

**Unsupported claim.** Two independent training families, identified PPE, vegetation accuracy, full pollen assemblage cover, source-authenticated historical geometry, predictive uncertainty coverage or untouched confirmation.

**Actual verification performed.** The source reader, retained report/comparisons/assumptions and source-account were inspected. The retained native collector reports exit 0 with 15 source controls, Decimal 50 verification of 632 saved cells and independent circle-lens checks for two new 252 m response tuples. The maintained writer reuses qualified outputs; this qualification runs no model or quadrature.

**Remaining input or review.** The training cores share primary publication 1096; secondary reference 1149 is not another family. Radii are assumed static, training age bounds mostly cross windows and all 72 target bounds are absent. Investigator/chronology dependence and forward uncertainty are unmodeled; source rights and qualified ecological review remain distinct.

**Cause category.** data | assumption | comparability | access/rights | qualified review

**Consequence.** Keep this as a one-family cross-core development comparison. Shared positive PPE cancels from the forward pollen prediction, so its lower error cannot identify PPE or validate reconstructed vegetation.

**Precise next acceptance route.** For independent-family or ecological claims, qualify additional source families, full/native taxon/count support, age/geometry inputs and matched vegetation reference; declare a new frozen evaluation before unexposed outcomes. Supply an explicit predictive uncertainty model before coverage claims.

**Negative or refused result.** Two of 20 source windows have no target outcome, preserving 6 unscored method records. Physical error is poorer than the equal-source mean in windows 17, 19, 21; missing observations are not scored zeros. The original report’s pending flag predates the separate later numerical qualification and remains historical.

**Matched denominator.** Mukkavaara 55/56, Rattuvarri 30/32 and Dalmutladdo 72/72 source samples; literal Betula/Poaceae only. 20 training windows ×3 methods =60 frozen vectors; 18 target-supported windows ×3 =54 scored records and 6 unscored. Unique paired target panel counts total 17,935. These are one training publication family, not two.

- [Retained qualification evidence: docs/report/pollen-reconstruction/norwegian-one-family-forward/report.json](report.json) (SHA-256 `4fc496f10a53cde6722a3ab7546e8dc8d134b74d4c4890d05e5e2ee5f179f466`).

- [Retained qualification evidence: docs/report/pollen-reconstruction/norwegian-one-family-forward/comparisons.json](comparisons.json) (SHA-256 `ac4cfcbc501367e9c11a5e5b8ec054fbb563caca0902f49aba22d308760b755b`).

- [Retained qualification evidence: docs/report/pollen-reconstruction/norwegian-one-family-forward/source-account.json](source-account.json) (SHA-256 `e0782c216600c9094d7c08ef663b07685a80abc70a5b3c4fc8885ac0842c6f7b`).

- [Canonical scientific account: reports/science/pollen-prediction.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/pollen-prediction.md).

- [Canonical scientific account: reports/science/source-cohorts.md](https://github.com/bijux/bijux-pollenomics/blob/main/reports/science/source-cohorts.md).

JSON and CSV retain their domain source and numerical manifests; a reading route does not rerun those producers. PDF exports retain their export inventory and source pins and must be regenerated when their canonical account changes.
<!-- scientific-account-route:end -->
