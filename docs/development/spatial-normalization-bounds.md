# Spatial prediction normalization bounds

The two-axis spatial predictor forms each mass endpoint using exact rational
arithmetic on the represented productivity, cover and anchor-factor inputs.
It then computes each component's lower and upper ratio independently and
rounds the resulting binary64 endpoints outward. Each returned interval is
widened if needed to include the separately evaluated binary64 point. This
hull encloses the exact ratios for the represented box and that point; it is
not an enclosure of all possible binary64 executions.

The additive `point_factors_within_bounds` field records whether every
represented point factor lies inside its corresponding exact box. The geometry
owner permits a tolerance outside that box. The predictor relies on its supplied
qualified geometry and does not independently check that tolerance; `false` can
also identify an inconsistent caller-supplied geometry. Consumers with exact
output-shape expectations must accommodate the added field. The intervals do
not certify earlier source measurements, cover inversion, geometric integration
or the physical correctness of supplied factor bounds.

The accepted mass box must exclude a zero-total realization. A box whose two
lower mass endpoints are zero is refused even if some positive-total
realizations exist; it is not silently conditioned on those realizations.
One axis may be structurally zero when the other has a positive lower bound.
This intentionally narrows the earlier acceptance of some zero-containing
boxes.

In one local replay using the bound three-core source and the same runtime,
all 18 spatial prediction contexts remained predicted and their interval
endpoint values changed; the other previously existing fields matched the prior
implementation; the new indicator was not present in that implementation. Historical outputs were not rewritten. This is an observation
about represented input arithmetic, not evidence that a historical ecological
conclusion was wrong. The source-backed test is optional when the separately
maintained source store is unavailable.
