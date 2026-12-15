import Pollenomics.Statistics.RadialDiscriminant

namespace Pollenomics.RadialDiscriminant

/-- Check a saved rational value and its exact absolute residual from the field. -/
def checkFieldResidual (ax ay bx bY x y scale p q observedNum observedDen errorNum errorDen : Int) : Bool :=
  checkFieldCandidate ax ay bx bY x y scale p q && decide
    (0 < observedDen ∧ 0 < errorDen ∧ 0 ≤ errorNum ∧
      errorNum*q*observedDen = (Int.natAbs (p*observedDen-observedNum*q) : Int)*errorDen)

/-- An accepted residual is the exact absolute difference of the two fractions. -/
theorem checkFieldResidual_sound (ax ay bx bY x y scale p q observedNum observedDen errorNum errorDen : Int)
    (accepted : checkFieldResidual ax ay bx bY x y scale p q observedNum observedDen errorNum errorDen = true) :
    0 < q ∧ 0 ≤ p ∧ p ≤ q ∧ 0 < observedDen ∧ 0 < errorDen ∧ 0 ≤ errorNum ∧
    errorNum*q*observedDen = (Int.natAbs (p*observedDen-observedNum*q) : Int)*errorDen := by
  simp only [checkFieldResidual, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rcases accepted with ⟨field, observed0, error0, errorNonneg, binding⟩
  have fieldSound := checkFieldCandidate_sound ax ay bx bY x y scale p q field
  exact ⟨fieldSound.1, fieldSound.2.1, fieldSound.2.2.1, observed0, error0, errorNonneg, binding⟩

end Pollenomics.RadialDiscriminant
