# Swedish direct-pollen prediction scales

The archived point and interval predictions execute the median distance from the held-out target to its two training sites. Their saved configurations describe a training-pair distance. Both configuration and prediction bytes retain this discrepancy as part of the archive. The maintained predictor uses the one positive distance between the two distinct outer-training sites. For Abborrtjärnen, the archived scale is 932.796773 km and the current training-pair scale is 26.842657 km. Both comparisons use an exact-name, 16-taxon observed-pollen subcomposition under whole-site holdout. The held-out location enters prediction and its pollen counts enter only scoring.

The interval consumer matches three sites and four bins (3, 4, 5 and 9) under one executed scale rule at a time. The archived and current comparisons remain separately identified in the result. Archived and maintained policies yield different paired deltas on that same support.

| Executed scale | Point MAE | Interval MAE | Interval minus point MAE | Interval minus point Hellinger |
| --- | ---: | ---: | ---: | ---: |
| Archived target median | 0.059051458 | 0.058751107 | −0.000300350 | −0.001214658 |
| Current training pair | 0.058471573 | 0.058246420 | −0.000225154 | −0.000861653 |

The earlier mixed comparison paired the current interval estimates with archived point scores and returned a larger MAE change of −0.000805038. A permitted interval effect holds the scale rule fixed. The age interval applies to the Abborrtjärnen source only. The other site profiles must retain the same counts, ownership and windows across the point and interval comparison.

## Reproduction

Run the ordinary staged consumer from the repository root in the locked development environment. The output must be absent under `artifacts/`. It prepares, predicts, scores and independently reopens the evidence before export.

```sh
python -m bijux_pollenomics_dev.source_completion.pollen_age_support.interval_sensitivity \
  --repository "$PWD" \
  --output "$PWD/artifacts/swedish-scale-epochs/producer-output/source-products"
```

The seven current products are exported under `source-products/`. Its retained sibling `retained-work/` includes the age-support ledger, current prepared inputs and scored predictions. Run `python docs/report/pollen-reconstruction/age-interval-sensitivity/replay.py verify --repository "$PWD" --output "$PWD/artifacts/swedish-scale-epochs/retained-work"` to repeat the paired producer and compare the saved evidence. The archived v1 score and prediction files stay source-locked at their publication paths. The original source bodies are available at [point producer revision](https://github.com/bijux/bijux-pollenomics/tree/30686f5445179be884d61c4289cc28837bc863d7) and [interval producer revision](https://github.com/bijux/bijux-pollenomics/tree/d2c1aae69b92efeaf3a2e90da0e52ee6edd024fa). The recorded current and historical scores are prior-exposed development comparisons.

<!-- scientific-verification-and-limits:begin -->
## Scientific verification and limits

**Supported claim.** The current producer uses the training-pair scale on both sides of the interval comparison. A separately reopened historical record uses the executed target-median scale and retains the original declaration.

**Unsupported claim.** This comparison supplies no independent predictions of vegetation, reconstruction accuracy, joint chronology posterior, or generalization to other sites.

**Actual verification performed.** Reopened 39 archived point ridge fits and 12 interval fits with a separate two-donor CLR calculation. Recomputed all 204 archived method scores and repeated both current products on the authorized count inputs. The maintained source-lock gate verifies the historical numerical epoch. The staged current consumer recomputes the score and comparison outputs before export.

**Remaining input or review.** Independent validation and representative geographic support remain outside the scope of this development comparison. Resolver: Swedish spatial evaluation and source owners. Reopen when: untouched site-level validation and a declared reference estimand become available.

**Cause category.** identity|assumption|comparability

**Consequence.** The age-support contrast requires an unchanged executed scale and the same bin roster. The current and archived values remain separate in the readback evidence.

**Precise next acceptance route.** Hold out independent site data under a reviewed scale and time-support design, then identify the outcome denominator and predeclared generalization population.

**Negative or refused result.** A mixed scale epoch, a changed training or target owner, missing paired window, altered scale, or a stale score peer fails validation.

**Matched denominator.** Three observed sites, 16 exact pollen labels, 39 point site-bin folds and 12 interval site-bin folds. The contrast compares the same 12 site-bin slots separately under each scale.

Retained evidence: [point study](../../../../docs/report/pollen-reconstruction/swedish-direct-pollen/REPORT.md), [archived interval study](../../../../docs/report/pollen-reconstruction/age-interval-sensitivity/README.md), [archived interval comparison](../../../../docs/report/pollen-reconstruction/age-interval-sensitivity/comparison.json).

<!-- scientific-verification-and-limits:end -->
