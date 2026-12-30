import Pollenomics.Methods.LOVE.RegionalCorrection
open Pollenomics

example (terms : List Nat) (n d r u : Nat)
    (accepted : regionalCorrectionCheck terms n d r u = true) :
    terms ≠ [] ∧ d = terms.sum ∧ 0 < d ∧ 0 < u ∧ r * d = n * u := by
  exact regionalCorrectionCheck_sound terms n d r u accepted

example : regionalCorrectionCheck [1, 2] 2 3 2 3 = true := by decide
example : regionalCorrectionCheck [1, 2] 2 2 2 3 = false := by decide
example : regionalCorrectionCheck [] 0 0 0 1 = false := by decide
#print axioms Pollenomics.regionalCorrectionCheck_sound
