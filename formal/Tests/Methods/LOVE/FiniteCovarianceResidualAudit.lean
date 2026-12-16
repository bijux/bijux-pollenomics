import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List (List Int)) (axes : List Nat) (i : Nat) :
    total axes (fun j => finiteCovarianceNumerator draws i j) =
      total draws (fun row =>
        centered draws (fun r k => r.getD k 0) row i *
          ((draws.length : Int) * total axes (fun k => row.getD k 0) -
            total draws (fun r => total axes (fun k => r.getD k 0)))) :=
  finiteCovariance_row_residual draws axes i

example : total [0, 1] (fun j => finiteCovarianceNumerator [[1, 1], [2, 1]] 0 j) = 2 := by decide
example : total [0, 1] (fun j => finiteCovarianceNumerator [[1, 2], [2, 1]] 0 j) = 0 := by decide
#print axioms Pollenomics.FiniteCovariance.finiteCovariance_row_residual
