# Swedish frozen prediction scores

The four-site development comparison uses the retained EPD records for
Abborrtjärnen, Bussjösjön, Bökesjön and Lake Avegöl. Lake Avegöl is dataset 54020,
collection unit 39256 and chronology 38436, with 63 registered source samples.
The four admitted owners share 13 source point-age bins of 500 calendar years
and the same 16 literal pollen taxon labels. The count denominator is this
observed-pollen subcomposition under the declared zero-fill rule. It has no
accepted interpretation as a terrestrial pollen sum, open-land fraction or
vegetation reconstruction.

## Custody and comparison

The producer qualifies all four exact public dataset responses and the
corresponding retained source parts before it prepares observations. It verifies
native owners, complete count and age correspondence, analysis units and the
released WGS84 points. The private evidence records the Neotoma CC BY 4.0 policy,
EPD, original investigators, DOI identity and applicable Local Contexts notices.
The assessments of the public releases do not authenticate the original HTTP
acquisition or establish community consent. The product keeps the count vectors,
coordinates and age support private. [Neotoma data-use policy](https://www.neotomadb.org/data/data-use-and-embargo-policy), [Local Contexts Open to Collaborate](https://localcontexts.org/notice/open-to-collaborate/).

Every fold physically withholds all prepared outcome files for its target site.
The fitted spatial scale is the median of the three positive pairwise WGS84
distances among the other three physical sites. For Abborrtjärnen it is
244.094149 km. The earlier maintained three-site comparison has only one pair at
26.842657 km. The archived target-median scale and its scores retain their
original predictor revision. Rankings use distinct population and executed-scale
keys. Scores on different populations do not measure a gain in model accuracy.

The scorer joins its admitted observations to the frozen prediction bytes by
site, dataset, 500-year bin, method and taxon. A separate reader recomputes 208
score rows, 3,328 taxon rows, the per-site means, site-macro MAE and Hellinger
loss, and the ordering. The four-site nearest-site baseline has site-macro MAE
0.041987451 and Hellinger loss 0.308912639. The corresponding ridge values are
0.046890667 and 0.333064737. These are prior-exposed source comparisons.

The two retained Nordic routes keep their original metadata authority. The lake
transfer freeze requires its explicit metadata digest. The historical Neotoma
holdout records the digest in its separately frozen input manifest. In both
routes the checked metadata bytes enter the scorer directly, and a missing
manifest or changed metadata fails the retained authority check.

## Private replay

Use the locked development package, reviewed Neotoma policy and public-response
capture, its four archived public downloads, and the seven reviewed DataCite
record files named by lower-case DOI suffix. Set `POLICY`, `CAPTURE`,
`RESPONSES` and `DOI_RECORDS` to these exact inputs. The command creates a new
private directory and the reader repeats the independently qualified study.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation \
  --policy "$POLICY" --capture "$CAPTURE" --responses "$RESPONSES" --doi-records "$DOI_RECORDS" \
  --output artifacts/swedish-frozen-prediction-scores
python -m bijux_pollenomics_dev.source_completion.pollen_reconstruction.swedish_frozen_evaluation \
  --policy "$POLICY" --capture "$CAPTURE" --responses "$RESPONSES" --doi-records "$DOI_RECORDS" \
  --verify artifacts/swedish-frozen-prediction-scores
```

The manifest binds the native count and chronology edition, physical dataset
roster, score inputs and frozen outcomes. A loss exchange across bins retains
the prediction digests and fails score correspondence. Replacing a source
sample, chronology or NISP effort denominator fails source correspondence.
Substituting the old first-pair distance in a four-site fit fails the retained
training-only model check. The independent validations do not authorize a new
production or LRA population.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The four named physical sites have a reproducible held-out direct-pollen score comparison. Its native census, executed scale and ranking are distinct from the retained three-site scopes.

**Unsupported claim.** The prior-exposed scores establish no independent vegetation accuracy, LRA eligibility, terrestrial pollen fraction or representative Swedish trend.

**Actual verification performed.** Independent native replay checked all 208 scores and 3,328 predicted fractions. The historical archive reader verified the original predictor and inputs, and the current three-site point and interval replays preserved the 12 prediction and score files. Source-manifest and post-review score substitutions were exercised at the publication boundary.

**Remaining input or review.** Scientific interpretation beyond the named study requires prospective validation and source-appropriate coverage and rights decisions.

**Cause category.** scope|data|scientific uncertainty

**Consequence.** Use the rankings within their recorded population and scale. The table cannot compare model skill across historical and expanded populations.

**Precise next acceptance route.** Qualify source support and predeclare comparisons before evaluating an independent reconstruction cohort.

**Negative or refused result.** A wrong source edition, changed scoring denominator, mismatched training scale or altered archived score peer does not yield an admitted ranking.

**Matched denominator.** Four distinct physical sites, 291 native samples, 13 common age bins and 16 named pollen taxa underpin 208 held-out score rows.

Retained evidence: [Archived and current prediction-scale epochs](../swedish-prediction-scale-epochs/README.md).

<!-- scientific-verification-and-limits:end -->
