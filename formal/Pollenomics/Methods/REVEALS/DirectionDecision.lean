import Pollenomics.Methods.REVEALS.FiniteDirection

namespace Pollenomics.FiniteDirection

/-- Distinguish supported directional conclusions from mixed and invalid inputs. -/
inductive Decision where
  | increasing | decreasing | equal | unsupportedMixed | rejected
  deriving DecidableEq, Repr

/-- The typed decision owns the ordering and fallback of the finite checks. -/
def evaluateDirection (a b : Int) (xs : List (Int × Int × Int)) : Decision :=
  if increasingCheck a b xs then .increasing
  else if decreasingCheck a b xs then .decreasing
  else if equalCheck a b xs then .equal
  else if validCommon a b xs then .unsupportedMixed
  else .rejected

/-- An increasing decision entails positive totals and its precise inequality. -/
theorem evaluateIncreasing_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : evaluateDirection a b xs = .increasing) :
    0 < firstTotal xs ∧ 0 < secondTotal xs ∧ a * secondTotal xs < b * firstTotal xs := by
  by_cases h : increasingCheck a b xs = true
  · exact increasingCheck_sound a b xs h
  · cases d : decreasingCheck a b xs <;> cases e : equalCheck a b xs <;>
      cases v : validCommon a b xs <;> simp [evaluateDirection, h, d, e, v] at accepted

/-- A decreasing decision entails positive totals and its precise inequality. -/
theorem evaluateDecreasing_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : evaluateDirection a b xs = .decreasing) :
    0 < firstTotal xs ∧ 0 < secondTotal xs ∧ b * firstTotal xs < a * secondTotal xs := by
  by_cases i : increasingCheck a b xs = true
  · simp [evaluateDirection, i] at accepted
  · by_cases d : decreasingCheck a b xs = true
    · exact decreasingCheck_sound a b xs d
    · cases e : equalCheck a b xs <;> cases v : validCommon a b xs <;>
        simp [evaluateDirection, i, d, e, v] at accepted

/-- An equal decision entails positive totals and its precise equality. -/
theorem evaluateEqual_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : evaluateDirection a b xs = .equal) :
    0 < firstTotal xs ∧ 0 < secondTotal xs ∧ a * secondTotal xs = b * firstTotal xs := by
  by_cases i : increasingCheck a b xs = true
  · simp [evaluateDirection, i] at accepted
  · by_cases d : decreasingCheck a b xs = true
    · simp [evaluateDirection, i, d] at accepted
    · by_cases e : equalCheck a b xs = true
      · exact equalCheck_sound a b xs e
      · cases v : validCommon a b xs <;> simp [evaluateDirection, i, d, e, v] at accepted

/-- Mixed is a valid domain outside all three certified directional cases. -/
theorem evaluateMixed_sound (a b : Int) (xs : List (Int × Int × Int))
    (accepted : evaluateDirection a b xs = .unsupportedMixed) :
    validCommon a b xs = true ∧ increasingCheck a b xs = false ∧
      decreasingCheck a b xs = false ∧ equalCheck a b xs = false := by
  simp only [evaluateDirection] at accepted
  split at accepted <;> simp_all
  all_goals split at accepted <;> simp_all
  all_goals split at accepted <;> simp_all
  all_goals split at accepted <;> simp_all

end Pollenomics.FiniteDirection
