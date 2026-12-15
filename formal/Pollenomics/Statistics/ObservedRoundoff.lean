import Lean

namespace Pollenomics.ObservedRoundoff

/-- The absolute sum is bounded by the sum of the absolute terms. -/
theorem sum_abs_le (xs : List Int) : xs.sum.natAbs ≤ (xs.map Int.natAbs).sum := by
  induction xs with
  | nil => simp
  | cons x xs ih =>
    simp only [List.sum_cons, List.map_cons]
    exact Nat.le_trans (Int.natAbs_add_le x xs.sum) (Nat.add_le_add_left ih _)

/-- A division error and signed operation errors obey the triangle bound. -/
theorem total_error_bound (errors : List Int) (division : Int) :
    (division + errors.sum).natAbs ≤ division.natAbs + (errors.map Int.natAbs).sum := by
  exact Nat.le_trans (Int.natAbs_add_le division errors.sum)
    (Nat.add_le_add_left (sum_abs_le errors) _)

/-- Host-supplied, common-scale rational error terms and tolerance. -/
structure Certificate where
  residual : Int
  division : Int
  errors : List Int
  scale : Nat
  toleranceNum : Nat
  toleranceDen : Nat
  deriving Lean.FromJson

def check (c : Certificate) : Bool :=
  decide (0 < c.scale ∧ 0 < c.toleranceDen ∧
    c.residual = c.division + c.errors.sum ∧
    (c.division.natAbs + (c.errors.map Int.natAbs).sum) * c.toleranceDen ≤ c.toleranceNum * c.scale)

/-- Acceptance bounds the supplied residual; the host owns its encoding. -/
theorem check_sound (c : Certificate) (accepted : check c = true) :
    c.residual.natAbs * c.toleranceDen ≤ c.toleranceNum * c.scale := by
  have h := of_decide_eq_true accepted
  have bound := total_error_bound c.errors c.division
  rw [← h.2.2.1] at bound
  exact Nat.le_trans (Nat.mul_le_mul_right _ bound) h.2.2.2
end Pollenomics.ObservedRoundoff
