# Hellinger donor weights after panel restriction

For a donor's positive retained panel mass `m`, re-closing that donor divides
its retained square-root components by `sqrt(m)`. To reproduce restriction of
the full Hellinger barycentre, its reclosed panel must therefore receive a
weight proportional to the original weight multiplied by `sqrt(m)`. Retaining
unchanged donor weights can give a different panel prediction.

The Lean checker verifies a two-taxon finite witness with nonnegative integer
weights and common-scale integer square roots. It checks the two square-sum
identities, positive retained panel mass for every listed donor, exact root
scaling and a claimed normalized first share. Its theorem proves the same
cross-multiplied first share after donor reweighting. Positive panel mass for
zero-weight donors is a stronger sufficient restriction: a mathematical
construction could omit them. No positive weight or no retained support is
refused. The checker has per-field and roster bounds, but reads the request
before applying them; it is intended for trusted local inputs.

The Python consumer constructs ideal rational compositions from the checked
integer roots, converts them to binary64, and calls the actual Hellinger
barycentre for full, reweighted and unchanged-weight predictions. The tests
compare those results numerically. The proof is about represented exact roots,
not arbitrary real roots, binary64 error, source correctness, ecological support
or the correctness of the executable supplied by the caller. A result uses an
owned copy of submitted donor fields after the check; capture itself is not
atomic against concurrent caller mutation.

The separate [donor-sensitivity account](hellinger-donor-sensitivity.md)
derives conditional real-valued scale limits, remote-target behavior and
leave-one-donor changes, and exhibits an interior scale excursion. Those
results do not extend this finite checker into a real-number formal proof.
