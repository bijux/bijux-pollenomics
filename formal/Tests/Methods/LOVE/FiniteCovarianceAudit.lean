import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example : finiteCovarianceCheck [[0, 2], [2, 0]] 2 1 true [[8, -8], [-8, 8]] 4 = true := by decide
example : finiteCovarianceCheck [[0, 2], [2, 0]] 2 1 false [[8, -8], [-8, 8]] 8 = true := by decide
example : finiteCovarianceCheck [[0, 2], [2, 0]] 2 1 true [[8, -8], [-8, 8]] 8 = false := by decide
example : finiteCovarianceCheck [[0, 2], [2, 0]] 2 1 true [[8, -7], [-8, 8]] 4 = false := by decide
example : finiteCovarianceCheck [[1, 1]] 2 1 true [[0, 0], [0, 0]] 1 = false := by decide
example : finiteCovarianceCheck [[1, 1]] 2 1 false [[0, 0], [0, 0]] 1 = true := by decide
example : finiteCovarianceCheck [[0, 2], [2]] 2 1 true [[0, 0], [0, 0]] 4 = false := by decide

example (draws : List (List Int)) (axes : List Nat) (w : Nat → Int) :
    0 ≤ total axes (fun i => total axes (fun j =>
      w i * finiteCovarianceNumerator draws i j * w j)) :=
  finiteCovariance_psd draws axes w

example (draws : List (List Int)) (axes : List Nat) (scale : Int)
    (closed : ∀ d ∈ draws, total axes (fun i => d.getD i 0) = scale) (i : Nat) :
    total axes (fun j => finiteCovarianceNumerator draws i j) = 0 :=
  finiteCovariance_rows_zero draws axes scale closed i

#print axioms Pollenomics.FiniteCovariance.finiteCovarianceCheck_sound
