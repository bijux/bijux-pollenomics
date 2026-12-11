import Lean

namespace Pollenomics

/-- Exact percentage `n / d` lies in the nearest-even cell for output thousandth `m`.
The two cell edges are included precisely when `m` is even. -/
def NearestEvenPercent (n d m : Nat) : Prop :=
  0 < d ∧ n ≤ 100 * d ∧ m ≤ 100000 ∧
  (2 * m * d < 2000 * n + d ∨
    (2 * m * d = 2000 * n + d ∧ m % 2 = 0)) ∧
  (2000 * n < 2 * m * d + d ∨
    (2000 * n = 2 * m * d + d ∧ m % 2 = 0))

instance (n d m : Nat) : Decidable (NearestEvenPercent n d m) := by
  unfold NearestEvenPercent
  infer_instance

def nearestEvenPercentCheck (n d m : Nat) : Bool :=
  decide (NearestEvenPercent n d m)

/-- Accepted outputs satisfy the bounded percentage and parity-dependent interval. -/
theorem nearestEvenPercentCheck_sound (n d m : Nat)
    (accepted : nearestEvenPercentCheck n d m = true) : NearestEvenPercent n d m := by
  exact of_decide_eq_true accepted

/-- Every bounded value inside the stated interval is accepted. -/
theorem nearestEvenPercentCheck_complete (n d m : Nat)
    (valid : NearestEvenPercent n d m) : nearestEvenPercentCheck n d m = true := by
  exact decide_eq_true valid

end Pollenomics
