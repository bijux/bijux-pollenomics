# Paired LOVE radius covariance

`bijux_pollenomics_lra.reconstruction.paired_radius.compare_love_radii` compares
two named rings within one retained analytical LOVE result produced with the
shared-local-repeat and ordered-ring profiles and paired regional draws. The
repeat number is local to that result. It is not a global identity, and a seed
or two separate marginal summaries do not establish pairing. The result content
receipt and local input hashes are checked before and after the calculation;
these checks do not authenticate the original scientific inputs or make the
read atomic. The regional draw hash is a receipt, not a separately retained draw
payload. Existing per-ring summaries are unchanged.

`compare_paired_rings` also accepts explicitly declared ring, repeat and taxon
identities. Its callers own their correctness. It joins repeat identities,
reports absent and invalid statuses separately, and uses only repeats valid in
both rings for cross-ring covariance. Each ring's all-valid mean is retained
separately. For each taxon, writing A and B for the rings and C for their common
valid population, the all-valid shift is exactly

`(B_C - A_C) + (B_all - B_C) - (A_all - A_C)`.

When a population is empty the corresponding mean or decomposition term is
unavailable. At least two common repeats are required for sample covariance.
The joint matrix uses axes ordered as all taxa of A then all taxa of B. The
contrast matrix is the sample covariance of B minus A, including both cross
blocks. Fractions are exact for the stored binary64 values; the existing
conditioned covariance consumer is also checked and reports its numerical
disposition. The bounded interface admits at most 128 repeats per ring and 16
taxa. It does not establish statistical independence, a sampling distribution,
or a physical effect of radius.

The controlled packaged example runs the actual current LOVE consumer with 32
shared local, PPE and regional repeats. Its test checks fixture byte identities,
the complete source-axis mapping and the actual finite Gram checker, including
an altered certificate refusal. This is a synthetic numerical witness, not a
historical source replay or ecological validation. The bundled example is covered
by the LRA package notice; separate rights and correctness of underlying field
observations are not established here. Current engine files differ from the
older retained audit's pinned engine, so that audit is not claimed as a replay.

Lean proves integer common-scale contrast and selection identities. The existing
checker validates the represented joint Gram and a weighted contrast witness;
Python owns the identities, selection and conversion into the integer payload.
Neither proof authenticates inputs, establishes source completeness, or bounds
floating-point error in the preceding LOVE calculation.
