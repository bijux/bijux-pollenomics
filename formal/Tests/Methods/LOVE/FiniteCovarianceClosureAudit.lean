import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List (List Int)) (axes : List Nat) (scale : Int)
    (closed : ∀ d ∈ draws, total axes (fun i => d.getD i 0) = scale) (i : Nat) :
    total axes (fun j => finiteCovarianceNumerator draws i j) = 0 :=
  finiteCovariance_rows_zero draws axes scale closed i

#print axioms Pollenomics.FiniteCovariance.finiteCovariance_rows_zero
