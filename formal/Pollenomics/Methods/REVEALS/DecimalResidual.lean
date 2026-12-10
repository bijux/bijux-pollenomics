import Lean

namespace Pollenomics

/-- The exact reported percentage lies within half a thousandth of the ideal ratio. -/
def DecimalResidualValid (observed_num observed_den weight_num weight_total : Nat) : Prop :=
  0 < observed_den ∧ 0 < weight_total ∧ weight_num ≤ weight_total ∧
  2000 * observed_num * weight_total ≤
    2000 * 100 * weight_num * observed_den + observed_den * weight_total ∧
  2000 * 100 * weight_num * observed_den ≤
    2000 * observed_num * weight_total + observed_den * weight_total

instance (observed_num observed_den weight_num weight_total : Nat) :
    Decidable (DecimalResidualValid observed_num observed_den weight_num weight_total) := by
  unfold DecimalResidualValid
  infer_instance

def decimalResidualCheck (observed_num observed_den weight_num weight_total : Nat) : Bool :=
  decide (DecimalResidualValid observed_num observed_den weight_num weight_total)

/-- Acceptance establishes both exact error inequalities and positive denominators. -/
theorem decimalResidualCheck_sound (observed_num observed_den weight_num weight_total : Nat)
    (accepted : decimalResidualCheck observed_num observed_den weight_num weight_total = true) :
    DecimalResidualValid observed_num observed_den weight_num weight_total := by
  change decide (DecimalResidualValid observed_num observed_den weight_num weight_total) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
