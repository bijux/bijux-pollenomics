import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List α) (left right : α → Int) (a b : Int) :
    (draws.length : Int) * total draws (fun d => (a * left d) * (b * right d)) -
      total draws (fun d => a * left d) * total draws (fun d => b * right d) =
    (a * b) * ((draws.length : Int) * total draws (fun d => left d * right d) -
      total draws left * total draws right) :=
  cross_numerator_scale draws left right a b

#print axioms Pollenomics.FiniteCovariance.cross_numerator_scale
