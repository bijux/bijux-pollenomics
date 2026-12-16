# Older observed pollen as a persistence baseline

For each retained Swedish target bin, this comparison carries the observed
31-taxon pollen subcomposition from the immediately older 500-year BP bin
forward and compares it with the retained spatial predictions on the same
site, bin and taxon axis. The inputs and outcomes were already exposed. The
rule is a retrospective analysis choice, not a prospective holdout design.

Of 54 declared target bins, 48 have the older positive-count bin and all three
spatial predictions: 19, 18 and 11 at sites 13338, 28869 and 28872. Three
bins lack the adjacent older bin and three lack spatial prediction support.
Each missing case remains in the emitted disposition list. Within each site,
matched bins receive equal weight; the three site means then receive equal
weight. Mean absolute fraction errors, lower being better, are:

| Method | Equal-site mean absolute error |
| --- | ---: |
| Older-bin persistence | 0.0079001 |
| Inverse-distance squared | 0.0288883 |
| Nearest site | 0.0299181 |
| Training mean | 0.0318246 |

Persistence has lower error in each of the three represented sites. These are
observed pollen fractions, not measured vegetation, and they do not establish
future predictive skill. No uncertainty interval is estimated from these three
exposed groups; independence and a representative population are unverified.
The 31-target denominator is the retained prepared subcomposition, not all
native pollen taxa or evidence that unreported taxa were absent.

The emitted account also reports stable Hellinger distances on the same
matched bins and a per-site, per-method tally of taxon cells where a positive
observed count has zero predicted probability. Each affected bin retains a
null deviance and an explicit flag. Under a literal conditional multinomial
model these observations have zero likelihood; no pseudocount or smoothing is
introduced. True zero counts at zero probability are not failures. These
conditional support dispositions do not invalidate the reported compositional
MAE or Hellinger distances and do not imply a different prediction population.

The maintained preparation reproduced the retained outcome and site metadata
bytes. The comparison also pins the prepared training profiles and independently
reconstructs the positive-count training roster for each declared candidate bin.
All 153 recorded prediction rows match those rosters, and the three recorded
refusals match bins with fewer than two eligible groups. The prepared inputs
contain 81 distinct recorded training sites, none with a Swedish target label.
These checks reconcile retained records; they do not authenticate the sources,
prove physical-site identity or establish what the historical process read.
A separate decimal arithmetic calculation agreed with the four means
to within 1e-15. The compiled Lean checker verifies adjacent bin index order,
the emitted same-site labels, and absence of the target label from the
recorded spatial-training labels for each matched pair and method. Source
parsing, physical-group ancestry, recorded training claims, preprocessing,
taxon mapping, actual sample ages, score arithmetic and checker identity are
outside that proof. The check does not make the bins a chronology posterior.

To print the per-bin dispositions, site results, source hashes and proof
status, supply the built `persistence-separation-checker`:

```sh
python -m bijux_pollenomics_dev.source_completion.nordic.swedish_persistence \
  . --checker /path/to/persistence-separation-checker
```

Without `--checker`, the same calculation is reported with formal separation
marked unchecked. This advances [#1503](https://github.com/bijux/bijux-pollenomics/issues/1503);
source admission, broader leakage review and human scientific assessment remain
separate obligations.
