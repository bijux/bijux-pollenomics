import Pollenomics.Statistics.AngularInterval
open Pollenomics.AngularInterval
example (pieces : List Piece) (lower upper : Int)
    (coefficients : ∀ p ∈ pieces, lower ≤ p.coefficient ∧ p.coefficient ≤ upper)
    (capacities : ∀ p ∈ pieces, p.selected ≤ p.capacity) :
    totalMass pieces ≤ capacityMass pieces ∧
      totalMass pieces * lower ≤ totalScore pieces ∧
      totalScore pieces ≤ totalMass pieces * upper :=
  coarse_outer_bound pieces lower upper coefficients capacities
#print axioms Pollenomics.AngularInterval.coarse_outer_bound
