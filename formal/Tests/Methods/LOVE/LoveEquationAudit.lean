import Pollenomics.Methods.LOVE.Equation

open Pollenomics

example (w t b c d r rd : Int)
    (accepted : loveEquationCheck w t b c d r rd = true) :
    0 ≤ w ∧ w ≤ t ∧ 0 < t ∧ 0 < d ∧ 0 < rd ∧
      r * (t * d) = rd * (w * d + w * b - c * t) := by
  exact loveEquationCheck_sound w t b c d r rd accepted

example : loveEquationCheck 1 10 10 10 1 (-89) 10 = true := by decide
example : loveEquationCheck 9 10 10 0 1 99 10 = true := by decide
example : loveEquationCheck 1 10 10 10 1 111 10 = false := by decide
example : loveEquationCheck 1 0 10 10 1 1 1 = false := by decide
example : loveEquationCheck 1 10 10 10 0 1 1 = false := by decide

#print axioms Pollenomics.loveEquationCheck_sound
