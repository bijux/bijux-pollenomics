# Paired local and regional cereal enrichment

These are synthetic site scenarios, not reconstructed Swedish estimates. A
state retains one local cover fraction, one regional cover fraction, a
single shared productivity-calibration identity and its joint observation
scenario. The source axis is `(local, regional)` in dimensionless terrestrial
cover units, with the same declared taxon and temporal support. The empirical
LOVE/REVEALS transfer, physical terrestrial source areas, temporal alignment,
taxon concept and joint uncertainty have not been qualified here.

For a concrete common-calibration observation model, take the synthetic
binary response `F(c;t)=c/(c+t)` with cereal cover c and its complementary
observation `1−F`. The cereal response coefficient is fixed at 1; the same
positive t is the other-taxon productivity multiplied by a fixed background
source contribution for both local and regional observations. Require local and regional
observations `2/3` and `1/2` simultaneously. These imply `local=2t` and
`regional=t`. The declared admissible baseline family is exactly
`t∈{1/10,2/5}`, yielding the two joint feasible states below. The checked
admission function applies the same t to both observations and refuses
inconsistent pairs. This is a declared response family, not a claim that a
particular physical LOVE or REVEALS calibration has this form.

The finite retained family has two states:

| Site scenario | Shared PPE | Local | Regional | Difference | Ratio |
| --- | --- | ---: | ---: | ---: | ---: |
| low | ppe-low | 1/5 | 1/10 | 1/10 | 2 |
| high | ppe-high | 4/5 | 2/5 | 2/5 | 2 |

Both ratios equal 2 and the witnesses are retained. Combining the local maximum
4/5 with the regional minimum 1/10 would report 8, but those endpoints occur
in different joint states; no state attains that ratio. Enumerating the full
finite family gives sharp extrema over that family only. A strict lower bound
above 1 supports always-above-one; exact equality, one-sided boundary equality
and crossing are reported as distinct outcomes.
An empty family is infeasible, and a state with denominator 0 makes the ratio
undefined even when the difference is positive.

A positive difference need not give a bounded ratio on an infinite family:
`r∈(0,3/4]`, `l=r+1/4` has difference exactly 1/4 while `l/r` diverges as
r tends to zero. Including `r=0` makes the ratio undefined. No finite upper
bound follows without a positive denominator bound and an appropriate compact
joint feasible family. The represented finite family does not assert an
interval between its two scenarios is feasible.

For a separate denominator counterfactual, a fixed vegetated area of 2 area
units on terrestrial areas 4 and 8 gives fractions 1/2 and 1/4. The difference
is caused by the denominator in that comparison; it is not evidence of local
ecology changing. If vegetated and terrestrial area both change, their joint
scenarios and denominator convention must be retained. See #2151, #2542 and
#2571 for actual handoff and cover interpretation.
