import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List (List Int)) (axis : Nat) :
    total draws (fun row => centered draws (fun draw i => draw.getD i 0) row axis) = 0 :=
  centered_draw_total draws (fun draw i => draw.getD i 0) axis

#print axioms Pollenomics.FiniteCovariance.centered_draw_total
