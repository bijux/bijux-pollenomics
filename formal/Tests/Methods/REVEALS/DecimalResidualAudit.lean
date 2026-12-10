import Pollenomics.Methods.REVEALS.DecimalResidual

open Pollenomics

example (n d w t : Nat) (accepted : decimalResidualCheck n d w t = true) :
    0 < d ∧ 0 < t ∧ w ≤ t ∧
    2000*n*t ≤ 2000*100*w*d + d*t ∧
    2000*100*w*d ≤ 2000*n*t + d*t := by
  exact decimalResidualCheck_sound n d w t accepted

example : decimalResidualCheck 500005 10000 1 2 = true := by decide
example : decimalResidualCheck 499995 10000 1 2 = true := by decide
example : decimalResidualCheck 500006 10000 1 2 = false := by decide
example : decimalResidualCheck 499994 10000 1 2 = false := by decide
example : decimalResidualCheck 0 0 1 2 = false := by decide
example : decimalResidualCheck 0 1 0 0 = false := by decide

#print axioms Pollenomics.decimalResidualCheck_sound
