# Synthetic lake-deposition quadrature sensitivity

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
