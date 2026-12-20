# Swedish Figure 6 composition and weight bounds

The retained Figure 6 account transcribes nine printed integer labels from
Gaillard et al., “Holocene land-cover reconstructions for studies on
land cover–climate feedbacks,” *Climate of the Past* 6, 483–499 (2010),
[doi:10.5194/cp-6-483-2010](https://doi.org/10.5194/cp-6-483-2010),
licensed [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). These
labels are rounded chart readings, not independently observed raw vectors.
The article mentions 26 taxa, but the retained chart account does not establish
one complete, paired, 26-entry source axis for each region and each panel.
The retained-source consumer therefore refuses an empirical full-axis MAE.

For a conditional comparison, assume the pollen, REVEALS, and observed vectors
are nonnegative, use exactly the same taxon identities in each region, and each
sum to 100 percentage points. Assume each of the five Skåne and four Småland
named values lies within the closed half-point interval around its printed
label. Let gain be pollen L1 error minus REVEALS L1 error. Then gain is at least
17 percentage points in Skåne and 18 in Småland, regardless of the number or
values of the omitted entries. If a common 26-entry axis is independently
established, division by 26 gives conditional mean-error floors 17/26 and
18/26 percentage points. These are not reconstructed empirical MAEs.

For omitted entries, write their three residual masses as P, R and O. The
triangle inequality gives omitted gain at least `|P - O| - (R + O)`.
Closure substitutes the named totals into these residual masses. In Skåne,
`|P - O| >= P - O`; in Småland, `|P - O| >= 0`. For the nine named
triples, the corresponding exact lower contributions are respectively
`31, 5, 3, 43, 135` and `114, 47, 24, 33`. Subtracting 200 gives
17 and 18. Each contribution is minimized over its stated closed intervals,
so these algebraic inequalities also hold for arbitrary real inputs. The Lean
theorems establish the result for represented integers on an arbitrary common
nonnegative scale; division into percentage points requires a positive scale.

The separate nine-label weighted comparison makes no full-axis claim. A shared
observation and two predictions can change the displayed gain by at most two
percentage points under these half-point intervals. The conservative margins
are `2, 8, 10, -3, 26, 16, 15, 14, 4`: positive margins total 95, and the
only negative margin belongs to Skåne Poaceae. For positive shared weights at
most 31 times their minimum, the weighted sum is at least twice that minimum;
divide by the actual sum of weights to get a weighted-mean floor. At 32 times
the minimum this sufficient bound no longer establishes a positive sign, and
the consumer returns undecided. Other analyses or weights may yield sharper
bounds.

`swedish_axis_bounds` binds the retained CSV and report to exact byte hashes,
checks the source account through its existing owner, and submits the nine
label triples, margins and integer-scaled shared weights to the compiled Lean
checker. The checker verifies the represented label constants and sufficient
weight premise; its soundness theorem and the regional, perturbation and weight
inequalities are audited separately. A caller may supply exact, closed vectors
with explicitly identical taxon mappings and a matching denominator to test a
conditional completion. That caller-provided mapping is a premise, not evidence
of the historical axis. The host checks and compiled executable are not a
machine-checked proof of Python decoding, source authenticity, real-world
rounding, or ecological validity. The receipt records and rechecks the source-owner file, Python executable and
checker paths and hashes before and after execution, and verifies that the
loaded owner names the requested repository path. The endpoint checks are not
atomic and do not establish in-memory source equivalence or authenticate loaded
libraries.

With the pinned Lean toolchain and the repository Python environment available,
run the compiled-checker and synthetic completion controls from the repository
root, substituting the checker built from this source for the example path:

```bash
export BIJUX_LRA_SWEDISH_FIGURE_CHECKER="$PWD/artifacts/figure-bounds/lake-work/build/bin/swedish-figure-bounds-checker"
python -m pytest -q packages/bijux-pollenomics-dev/tests/essd_reproduction/test_swedish_axis_bounds.py
```

The build's Lean shared library must also be available to the checker process.
The tests construct artificial omitted identities and do not infer a published
26-taxon crosswalk.
