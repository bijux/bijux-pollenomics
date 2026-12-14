import Pollenomics.Statistics.AngularInterval
open Pollenomics.AngularInterval
example (pieces : List Piece) (lower : Int) (bounds : ∀ p ∈ pieces, lower ≤ p.coefficient) :
    totalScore pieces = totalMass pieces * lower ↔
      ∀ p ∈ pieces, p.selected = 0 ∨ p.coefficient = lower :=
  lower_endpoint_exact_iff pieces lower bounds
#print axioms Pollenomics.AngularInterval.lower_endpoint_exact_iff
