# Joint genetic and pollen evidence

For a fully specified finite joint law of history H, genetic observation G and
pollen observation P, posterior history probabilities are the joint masses
`P(H,G,P)` divided by `P(G,P)` when that evidence is positive. The checker
rejects a zero normalizer. It can also verify the conditional-independence
equations `P(G,P|H)=P(G|H)P(P|H)` for every positive-probability history in
the supplied model. The result does not establish that the model or its
assumptions are qualified for real data.

In the synthetic counterexample, two equally likely histories are independent
of a shared fair bit B and both observations equal B. Each observation is one
with probability 1/2 conditional on either history, but their joint probability
of one is 1/2, not 1/4. The observations cannot be treated as conditionally
independent. A separate exact finite conditional-product control yields a
posterior of 3/4 versus 1/4. The checker retains the supplied joint law rather
than inferring independence from separate data sources or file formats.

Source applications require qualified genetic and pollen identities, shared
chronology, selection and sampling models, and rights to the underlying data.
This synthetic control does not support a Swedish population, land-use or
causal conclusion.
