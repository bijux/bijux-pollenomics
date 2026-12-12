import Lean

namespace Pollenomics

/-- Positive and negative magnitudes decompose total absolute movement. -/
theorem directionalCancellation (p n : Nat) :
    (p - n) + (n - p) + 2 * min p n = p + n := by
  by_cases h : p ≤ n
  · simp only [Nat.min_eq_left h, Nat.sub_eq_zero_of_le h, Nat.zero_add]
    omega
  · have hn : n ≤ p := Nat.le_of_not_ge h
    simp only [Nat.min_eq_right hn, Nat.sub_eq_zero_of_le hn, Nat.add_zero]
    omega

/-- A concrete scaled witness records signed change, magnitude and cancellation. -/
def directionalCancellationCheck (p n : Nat) (signed : Int) (absolute cancel : Nat) : Bool :=
  decide (signed = (p : Int) - (n : Int) ∧
    absolute = (p - n) + (n - p) ∧ cancel = min p n)

theorem directionalCancellationCheck_sound (p n : Nat) (signed : Int) (absolute cancel : Nat)
    (accepted : directionalCancellationCheck p n signed absolute cancel = true) :
    signed = (p : Int) - (n : Int) ∧ absolute ≤ p + n ∧
    p + n = absolute + 2 * cancel := by
  have facts : signed = (p : Int) - (n : Int) ∧
      absolute = (p - n) + (n - p) ∧ cancel = min p n := by
    exact of_decide_eq_true accepted
  rcases facts with ⟨hs, ha, hc⟩
  have identity := directionalCancellation p n
  rw [← ha, ← hc] at identity
  exact ⟨hs, by omega, identity.symm⟩

end Pollenomics
