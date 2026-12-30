import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List (List Int)) (axes : List Nat) (w : Nat → Int) :
    0 ≤ total axes (fun i => total axes (fun j =>
      w i * finiteCovarianceNumerator draws i j * w j)) :=
  finiteCovariance_psd draws axes w

#print axioms Pollenomics.FiniteCovariance.finiteCovariance_psd

example (draws : List (List Int)) (axis : Nat) :
    total draws (fun row => centered draws (fun draw i => draw.getD i 0) row axis) = 0 :=
  centered_draw_total draws (fun draw i => draw.getD i 0) axis

#print axioms Pollenomics.FiniteCovariance.centered_draw_total
