# Attrition and missingness identification

Let Y be a binary cereal indicator on a fixed finite population and R indicate
whether Y is recorded. The observable law consists of `P(R=1,Y=0)`,
`P(R=1,Y=1)` and `P(R=0)`; Y is not observed when R=0. In the absence of
observed covariates, missing at random means R and Y are independent. It is
not an empirically verifiable conclusion from the observed law alone.

| Joint mass | MAR law | Nonignorable law |
|---|---:|---:|
| Y=0, R=1 | 1/4 | 1/4 |
| Y=1, R=1 | 1/4 | 1/4 |
| Y=0, R=0 | 1/4 | 0 |
| Y=1, R=0 | 1/4 | 1/2 |

Both laws have the same observed masses (1/4, 1/4, 1/2), yet complete-frame
means are 1/2 and 3/4. Under the first law recording probability is 1/2 for
both outcomes. Under the second it is 1 for Y=0 and 1/3 for Y=1, so recording
depends on the missing outcome. The exact checker validates the complete laws;
it does not infer the hidden cells from the observation. When either outcome
stratum has zero population probability, the comparison is reported unresolved
instead of dividing by zero.

This synthetic counterexample addresses one missingness-identification question
in #2136. It does not show that the Swedish archive follows either mechanism;
the actual source and admission frame, independently justified selection
restrictions and source-qualified sensitivity analysis remain required.
