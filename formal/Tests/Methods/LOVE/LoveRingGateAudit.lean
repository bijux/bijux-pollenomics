import Pollenomics.Methods.LOVE.RingGate

open Pollenomics

example (n d t u : Nat) (observed : Bool)
    (accepted : loveRingGateCheck n d t u observed = true) :
    0 < d ∧ 0 < u ∧ (observed = true ↔ t*d < n*u) := by
  exact loveRingGateCheck_sound n d t u observed accepted

example : loveRingGateCheck 15 2 15 2 false = true := by decide
example : loveRingGateCheck 15 2 15 2 true = false := by decide
example : loveRingGateCheck 16 2 15 2 true = true := by decide
example : loveRingGateCheck 14 2 15 2 false = true := by decide
example : loveRingGateCheck 1 0 1 1 true = false := by decide
example : loveRingGateCheck 1 1 1 0 true = false := by decide

#print axioms Pollenomics.loveRingGateCheck_sound
