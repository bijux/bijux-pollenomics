# Finite succession paths and observation timing

The declared finite model consists of an initial state distribution, one
normalized Markov transition matrix, a state-dependent emission distribution,
and a finite sequence of discrete chronology indices. Observations at distinct
indices are conditionally independent given the path. The checker enumerates
every state sequence, multiplies its initial, transition and observed-emission
probabilities exactly, and returns all positive joint-mass paths. Paths with a
zero transition or zero emission have zero probability and are excluded. For
these finite inputs a unique positive-mass path is sufficient for path
identification conditional on the model and observations; ambiguity means no
claim that the true path is identified from those observations.
The implementation refuses more than 32 states, 128 time steps or 100,000
candidate paths. These are computational limits, not ecological assumptions;
an over-limit case is unresolved rather than an empty feasible set.

In the synthetic model, `start` moves with probability 1/2 to either `forest`
or `grass`; both then move to `end`. Emissions identify each state exactly.
Observing only start and end leaves both intermediate histories compatible,
each with joint mass 1/2. Adding an independently observed intermediate forest
state admits only the forest path. Observing grass at the initial time is
incompatible. If the start observation is instead assumed to occur at the
middle time, the same reported start/end observations have no admissible path;
the two time schedules are separate alternatives, not independently sampled
dates or a probability distribution over chronology.

Swapping hidden labels together with every transition and emission parameter
does not change the observed probability law; different names alone do not
establish distinct ecological processes. Distinct compatible state paths need
not have equal complete sampling laws, and the endpoint ambiguity above is a
statement about the declared endpoint design. Applying the model to pollen
requires qualified state definitions, transitions, observations, source
identity, emission uncertainty and jointly dated sampling times. These
synthetic paths do not establish a historical succession.
