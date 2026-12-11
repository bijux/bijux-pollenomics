import Pollenomics.Methods.LOVE.FiniteDiagonal

open Pollenomics

example : finiteDiagonalCheck [0,2] 1 8 4 = true := by decide
example : finiteDiagonalCheck [0,2] 1 8 2 = false := by decide
example : finiteDiagonalCheck [0,2] 1 7 4 = false := by decide
example : finiteDiagonalCheck [1] 1 0 1 = false := by decide
example : finiteDiagonalCheck [3,3,3] 1 0 18 = true := by decide
example : finiteDiagonalCheck [0,2] 0 8 4 = false := by decide

#print axioms Pollenomics.finiteDiagonalCheck_sound
