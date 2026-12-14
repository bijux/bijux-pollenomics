import Pollenomics.Statistics.FiniteDrawVariance

open Pollenomics.FiniteDrawVariance

example (d r : Int) (ones zeros : Nat) (hr : 0 ≤ r ∧ r < d) :
    let draws := extremalValues d r ones zeros
    (draws.length : Int) * squareSum draws - draws.sum * draws.sum =
      (draws.length : Int) * (d * draws.sum) - draws.sum * draws.sum -
        (draws.length : Int) * slack d (draws.sum % d) :=
  extremal_centered_attains d r ones zeros hr

#print axioms Pollenomics.FiniteDrawVariance.extremal_centered_attains
