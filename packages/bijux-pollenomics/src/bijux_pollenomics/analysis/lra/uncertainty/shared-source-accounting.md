# Shared-source accounting across stages

This is a synthetic accounting contract, not an authenticated Swedish
uncertainty law. A source ID denotes one declared physical uncertainty and a
realization ID denotes the same retained draw wherever it is shared. Each
validation call represents one joint realization; separate draws require
separate calls. A stage
may use that draw more than once through the model, but a direct attribution
of the same source variance as a new independent input may be recorded at most
once. The ledger rejects duplicate source/stage rows and changed realization
IDs for the same declared source. Distinct source IDs do not establish physical
independence; aliases, correlated sources and source authenticity need separate
qualified evidence. The ledger does not determine an output's variance or
prove that a particular propagation is scientifically valid.

For a square-integrable output `Q=f(X,Θ)`, conditional expectation gives
`Var(Q)=E[Var(Q|Θ)]+Var(E[Q|Θ])`. To see why stage effects matter, let
independent fair `Θ,ε∈{−1,1}` and define regional `R=Θ` and local
`Q=R+Θ+ε=2Θ+ε`. The exact conditional variance is 1, the variance of the
conditional mean is 4, and total variance is 5. Replacing the second use of
Θ by an independent new fair draw produces variance 3 instead; this is a
different joint law, not an independent propagation of the original shared
source. Tests enumerate all four actual outcomes and all eight incorrectly
independent outcomes. Counting Θ once as an input does not mean its output
contribution has coefficient one: the combined effect is determined by the
actual model and covariance.

The controlled stage and realization names are synthetic. A national draw
ledger, source-owned identities, stage contracts, coupled parameters and
failed-draw accounting remain necessary before applying this comparison to
Swedish reconstruction. See #2134 and #1552.
