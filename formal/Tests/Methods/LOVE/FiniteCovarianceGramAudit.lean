import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List (List Int)) (axes : List Nat) (w : Nat → Int) :
    0 ≤ total axes (fun i => total axes (fun j =>
      w i * finiteCovarianceNumerator draws i j * w j)) :=
  finiteCovariance_psd draws axes w

#print axioms Pollenomics.FiniteCovariance.finiteCovariance_psd
