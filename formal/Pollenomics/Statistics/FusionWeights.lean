import Std

/-! Finite nonnegative weights cannot lower the shared-error scale below one. -/
namespace Pollenomics.FusionWeights

/-- On an integer-scaled simplex, the weighted scale (1, 2, 3) is at least the total weight. -/
theorem shared_scale_lower (w1 w2 w3 total : Nat)
    (normalized : w1 + w2 + w3 = total) :
    total ≤ w1 + 2 * w2 + 3 * w3 := by
  omega

end Pollenomics.FusionWeights
