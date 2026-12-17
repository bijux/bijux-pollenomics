# Shared donor withdrawal in retained Nordic pollen

The shared donor withdrawal analysis reads the hash-pinned retained Nordic
cohort, training inventory, country predictions, prediction table and scores.
It joins the represented target site/bin identities, verifies the recorded
prediction and scoring rosters, and counts a donor site once per bin even when
several training datasets represent that site. The source snapshot admits bare
numeric site and dataset IDs only for its Swedish training rows; the other
sources use qualified Neotoma IDs. A shared withdrawal removes the same
represented site from every affected fold.

For each budget the analysis counts newly unsupported target bins that
originally had at least two distinct positive-support donors and retain fewer
than two after withdrawal. A bin with more than budget plus one donors cannot
be newly unsupported. The search therefore enumerates all subsets of the
union of the remaining vulnerable donors, up to the budget, and reports an
attaining set. It returns inconclusive if the reduced site set exceeds its
explicit search limit. Initially unsupported bins and retained scored methods
remain distinct in the per-target result.

The bound concerns the represented donor-support rule and retained candidate
population. It does not refit models, recompute target outcomes, establish a
post-withdrawal method or whole-fold result, or validate physical site identity
against original records. In particular, a sufficient donor count is not proof
that model fitting succeeds. Country ownership comes from the retained training
inventory, and neither a shared withdrawal nor its count is a probability of
site loss or a field validation of predictive skill.
