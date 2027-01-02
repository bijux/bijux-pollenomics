import Lean

namespace Pollenomics.FiniteMomentSeparation

/-- Each row is a nonnegative mass and its signed dual score on a support point. -/
def dualPairing (rows : List (Int × Int)) : Int :=
  (rows.map fun row => row.1 * row.2).sum

/-- A nonnegative combination of nonnegative support scores is nonnegative. -/
theorem dualPairing_nonnegative (rows : List (Int × Int))
    (valid : ∀ row ∈ rows, 0 ≤ row.1 ∧ 0 ≤ row.2) :
    0 ≤ dualPairing rows := by
  induction rows with
  | nil => simp [dualPairing]
  | cons row rest ih =>
      have hrow := valid row (by simp)
      have hrest : ∀ x ∈ rest, 0 ≤ x.1 ∧ 0 ≤ x.2 := by
        intro x hx
        exact valid x (by simp [hx])
      have hprod := Int.mul_nonneg hrow.1 hrow.2
      have hsum := ih hrest
      simp only [dualPairing, List.map_cons, List.sum_cons] at hsum ⊢
      omega

/-- A strictly negative target score excludes all such nonnegative masses. -/
theorem negative_target_excludes_witness (rows : List (Int × Int)) (target : Int)
    (valid : ∀ row ∈ rows, 0 ≤ row.1 ∧ 0 ≤ row.2)
    (matching : dualPairing rows = target) (negative : target < 0) : False := by
  have nonnegative := dualPairing_nonnegative rows valid
  omega

/-- Two simplex vertices contribute no cross moment at any integer weight scale. -/
theorem two_vertex_cross_zero (left right : Int) :
    left * (1 * 0) + right * (0 * 1) = 0 := by omega

/-- A strictly positive scaled cross moment cannot arise from those vertices. -/
theorem two_vertex_positive_cross_excluded (left right cross : Int)
    (matching : left * (1 * 0) + right * (0 * 1) = cross)
    (positive : 0 < cross) : False := by omega

end Pollenomics.FiniteMomentSeparation
