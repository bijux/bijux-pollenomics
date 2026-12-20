# Conditional Bussjösjön binomial calibration

The retained BUS point-age REVEALS product identifies site 28869, dataset
53995, collection unit 39238 and chronology 38418. Its `[0,100)` panel contains
native samples 552110 and 552109 with literal Betula/Ulmus counts `(20,5)` and
`(32,3)`. The 60 selected panel grains are part of 1,838 reported pollen
grains; they are not the full terrestrial-pollen denominator. The maintained
native-window audit resolves both owner IDs and literal taxon cells from the
hash-pinned public Neotoma source, while the retained manifest binds the
request, ordered response parameters and deposition factors. The source
provider's use policy and contributor attribution remain applicable.

A fresh current-host execution of that request is compared with the retained
product by `compare_current_host`. On the reviewed environment, Betula's
deposition decimal matched and Ulmus was `0.24336747379028567` in the fresh
product versus `0.2433674737902857` in the retained product. The comparison
preserves both values, requires the same taxon order and uses a declared
absolute tolerance of `10^-15`; it does not claim bitwise equality or an
execution of historical code. The exact calibration below uses the retained
represented factors, not a claim that the fresh factors are identical.

Under a declared common two-taxon cover share `x` and positive fixed response
factors `a,b`, the forward conditional Betula probability is
`p = a*x / (a*x + b*(1-x))`. At hypothetical equal cover `x=1/2`, the
represented PPE and deposition decimals give `p≈0.8331727819`. If exactly 60
independent identically distributed grains follow that probability, the
inclusive probability of at least 52 Betula grains is approximately
`0.3108835114`; the inclusive tails at 55 and 56 are approximately
`0.0508805469` and `0.0200432360`. Thus 56 is the first count at or below the
declared one-sided five-percent threshold. Equal pollen probability and a
strict tail are different scenarios. The observed counts were already pooled
and examined, so this is an illustration, not a new confirmatory test.
The maintained homogeneous forward producer is also checked for a single
ring, zero regional background and these represented response products; that
control does not assert those hypothetical geometry inputs describe the lake.

The finite law starts at mass one and repeatedly applies the independent
Bernoulli convolution `M_(n+1,k)=(1-p) M_(n,k) + p M_(n,k-1)`, with zero
outside support. Lean proves that the integer common-denominator mass vector
equals the weighted independent Bernoulli decision tree for every finite test
function and that its sum is the denominator to the effort power. The compiled
checker compares the actual host-provided numerators, inclusive and strict
tails with that recurrence. Python source parsing, rational encoding and the
consumer's floating-point implementation are not proved by Lean. The source
and product re-read detects persistent changes but is not an atomic snapshot.
The runtime receipt identifies the named loaded source, product, service,
reader and inverse owners, not every transitive import. The checker is a
trusted executable identified by its before/after digest. Its admitted
positive effort is at most 128 and the reduced probability denominator is
less than `2^64`; these are computational limits, not biological ones.

The fixed-response inverse at count `k` is
`b*k / (b*k + a*(60-k))`. Summing this value over all 61 exact conditional
masses at the declared equal-cover truth gives expected cover approximately
`0.5101134904`, or an illustrative bias of `+0.0101134904` on the unit scale.
This is a fixed-response estimator calculation, not measured vegetation error.
The unrounded maintained REVEALS consumer is checked on every count outcome.

As a separate hypothetical interval template, take the plug-in two-standard-
error pollen interval `[k/n ± 2 sqrt((k/n)(1-k/n)/n)]`, clipped to `[0,1]`,
and map it monotonically through the fixed-response inverse. The complete
coverage event includes every `k` for which the declared true pollen
probability lies in that interval. Exact finite summation gives approximately
`0.9325256951` under this one declared equal-cover, 60-grain law. It does not
claim the repository advertises this template as a calibrated confidence
procedure, and it supplies no guaranteed field coverage.

Counts, chronology membership, geometry, response transfer, source rights and
independent sampling remain separate scientific premises. The retained
calculation does not establish historical basin geometry, physical vegetation
truth, an independent ecological replicate, or parity with a historical LOVE
execution. Source changes, invalid probability domains, incorrect integer mass
vectors and inconsistent tail numerators are refused by the corresponding
checks.

To replay the source-bound checks, build `bus-binomial-checker` with the
repository's pinned Lean toolchain and set `BIJUX_LRA_BUS_BINOMIAL_CHECKER` to
its executable. Then run the focused test
`packages/bijux-pollenomics-dev/tests/source_completion/pollen_reconstruction/test_bussjosjon_binomial.py`
with the repository's developer test environment. Without the checker, the
checker-dependent test is skipped and the formal source binding is not tested.
