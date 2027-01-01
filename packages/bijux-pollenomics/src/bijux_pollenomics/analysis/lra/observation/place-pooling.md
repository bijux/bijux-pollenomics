# Pooling and shared response in a two-taxon control

For positive response vector r, define closure C(x)=x/(x₁+x₂), source
inversion Iᵣ(p)=C(p₁/r₁,p₂/r₂), and target forward map
Fᵣ(v)=C(v₁r₁,v₂r₂). All counts are nonnegative with positive total;
axes and source identities must already be matched. Equal-place pooling is
Fᵣ(meanᵢ Iᵣ(pᵢ)), with each place represented once. The maintained
matched-forward report closes each source cover before equal-place pooling and
uses source- and target-specific retained transport factors; this control
sets those factors to the same response and does not reproduce its scores.

For a common scalar c>0, I꜀ᵣ(p)=Iᵣ(p) and F꜀ᵣ(v)=Fᵣ(v), so the entire
prediction is unchanged when all responses are multiplied by c. This
scalar cancellation does not imply cancellation of a changed taxon response
ratio, or equality under a different pooling rule. For source fractions
(1/4,3/4), (3/4,1/4) and response (2,1), separately inverted covers are
(1/7,6/7), (3/5,2/5); their pooled forward prediction is (13/24,11/24).
Closing the raw pooled counts first instead yields (1/2,1/2), and a single
inversion followed by forward response returns that result. Averaging and
nonlinear source closure do not commute.

This exact synthetic counterexample advances the pooling-order question in
#1314. It neither checks the 26 matched Swedish contexts nor establishes the
reported 12 sensitive cases, loss-sign partitions, observed PPE or a formal
Lean proof. Actual place identity, source-specific transports and the
eligibility and weighting rules must remain bound to the retained producer.
