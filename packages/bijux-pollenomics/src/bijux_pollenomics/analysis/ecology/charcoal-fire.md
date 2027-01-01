# Conditional charcoal and forest attribution

For each finite candidate history, a named site, ordered sample IDs and one
chronology are shared by pollen, charcoal and nuisance inputs. Initial forest
fraction lies in [0,1]; nonnegative fire, climate and grazing losses are
subtracted cumulatively at each sample. A synthetic pollen response equals
remaining forest fraction. Synthetic charcoal equals a nonnegative background
plus a fixed nonnegative charcoal-per-fire factor times local fire. These
dimensionless responses are model assumptions. Closed observation intervals
constrain pollen, charcoal and, separately, independently qualified background;
missing intervals do not mean zero. The checker filters complete joint histories
and returns the smallest cumulative fire with an attaining state. An empty
compatible set is an incompatibility under the declared model, not a fire bound.

For the synthetic lake, one sample and observed pollen 3/4 and charcoal 1/4,
the complete finite candidate ledger is:

| History | Chronology | Fire | Climate loss | Background | Pollen only | With charcoal |
| --- | --- | ---: | ---: | ---: | --- | --- |
| no-fire | joint-a | 0 | 1/4 | 1/4 | yes | yes |
| fire | joint-b | 1/4 | 0 | 0 | yes | yes |
| quiet-no-fire | joint-c | 0 | 1/4 | 0 | yes | no |

Without charcoal all three histories are admitted. The stated charcoal value
excludes the quiet-no-fire history but not the no-fire background alternative.
Thus without independently qualified background, the sharp lower bound is
zero, attained by the no-fire state. Conditioning on an independently known
zero background excludes that state and makes the lower bound 1/4 in this
finite family. Charcoal 1/2 instead conflicts with both admitted histories.
Chronology alternatives are complete coupled states; they are not drawn
independently for pollen and charcoal. An observed local charcoal concentration
need not equal local fire: the response must address transported material,
sampling support and background.

The sensitivity figure can be regenerated from the repository root:

```sh
mkdir -p artifacts
PYTHONPATH=packages/bijux-pollenomics/src python -m bijux_pollenomics.analysis.ecology.charcoal_fire > artifacts/charcoal-fire-sensitivity.svg
```

No qualified Swedish pollen or charcoal source, laboratory recovery,
chronology, background or fire-response data are claimed here. Source rights
and those measurements are required before reporting a real per-site bound;
modelled fire is not automatically anthropogenic.
