# Finite tracer transport and mixing depth

On unit-spaced depth cells, the steady model balances downward upwind advection,
conservative nearest-neighbour diffusive flux, shared upwind advective interface
flux and a nonnegative first-order loss. Concentration is fixed at the surface
and lower boundary. The first
`m` cell interfaces have a specified common diffusivity, and the remaining
interfaces have zero diffusivity. Each positive velocity defines the outgoing
advective flux for its cell; the same flux enters the next cell. The tracer
observation operator selects specified cells, with a declared Euclidean
error radius. The linear system is solved using exact rational arithmetic.
The model is a finite discretization; its physical rates, boundary conditions,
loss and grid resolution need separate qualification.

A depth is globally identified within a declared finite candidate family when
exactly one candidate prediction lies in the observation error ball. This
finite enumeration gives an exhaustive compatibility result under fixed
nuisance inputs. It does not guarantee global identification if diffusivity,
velocity, boundaries or the observation operator are also unknown. The tests
independently verify the cell balances, enumerate four depths, demonstrate
ambiguity under bounded noise and confirm that vanishing diffusivity leaves
all depth labels observationally equivalent. The one-cell observation and the
full profile are different designs. No general stability estimate follows from
local sensitivity; finite separation only implies stability below half the
minimum pairwise profile distance under the same norm and fixed model family.

This is a synthetic example. A real estimate needs a qualified tracer, sediment
geometry, boundaries, mixing mechanism, rate and uncertainty law. A fitted
tracer profile does not establish biological mixing depth or calibrate a
Swedish core. See the related sediment-mixing and lead-210 work in #2675 and
#2742.
