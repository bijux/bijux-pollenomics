import Pollenomics.Statistics.AngularInterval
open Pollenomics.AngularInterval
example (pieces : List Piece) (upper : Int) (bounds : ∀ p ∈ pieces, p.coefficient ≤ upper) :
    totalScore pieces = totalMass pieces * upper ↔
      ∀ p ∈ pieces, p.selected = 0 ∨ p.coefficient = upper :=
  upper_endpoint_exact_iff pieces upper bounds
#print axioms Pollenomics.AngularInterval.upper_endpoint_exact_iff
