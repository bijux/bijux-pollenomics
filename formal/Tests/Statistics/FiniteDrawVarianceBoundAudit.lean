import Pollenomics.Statistics.FiniteDrawVariance

open Pollenomics.FiniteDrawVariance

example (d : Int) (draws : List Int) (positive : 0 < d)
    (bounded : ∀ x ∈ draws, 0 ≤ x ∧ x ≤ d) :
    (draws.length : Int) * squareSum draws - draws.sum * draws.sum ≤
      (draws.length : Int) * (d * draws.sum) - draws.sum * draws.sum -
        (draws.length : Int) * slack d (draws.sum % d) :=
  centered_variance_bound d draws positive bounded

#print axioms Pollenomics.FiniteDrawVariance.centered_variance_bound
