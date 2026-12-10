import Pollenomics.Methods.LOVE.Covariance

open Pollenomics

example (first second third weights : List Int) (matrix : List (List Int))
    (accepted : covarianceCheck first second third weights matrix = true) :
    0 ≤ covarianceDot weights (matrix.map (covarianceDot weights)) := by
  exact covarianceCheck_sound first second third weights matrix accepted

example : covarianceCheck [1, 2] [3, 1] [2, 0] [-1, 2] [[6, -3], [-3, 6]] = true := by decide
example : covarianceCheck [1, 2] [3, 1] [2, 0] [-1, 2] [[7, -3], [-3, 6]] = false := by decide
example : covarianceCheck [1, 2] [3, 1] [2, 0] [] [] = false := by decide

#print axioms Pollenomics.covarianceCheck_sound
