import Pollenomics.Methods.LOVE.FiniteCovariance

open Pollenomics.FiniteCovariance

example (draws : List α) (raw : α → β → Int) (i j : β) :
    gram draws (centered draws raw) i j =
      (draws.length : Int) *
        ((draws.length : Int) * total draws (fun d => raw d i * raw d j) -
          total draws (fun d => raw d i) * total draws (fun d => raw d j)) :=
  centered_gram_cross draws raw i j

#print axioms Pollenomics.FiniteCovariance.centered_gram_cross
