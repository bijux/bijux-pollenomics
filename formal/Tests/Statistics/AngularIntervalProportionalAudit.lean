import Pollenomics.Statistics.AngularInterval
open Pollenomics.AngularInterval
example (pieces : List Piece)
    (proportional : ∀ p ∈ pieces,
      (p.selected : Int) * capacityMass pieces = totalMass pieces * (p.capacity : Int)) :
    totalScore pieces * capacityMass pieces = totalMass pieces * capacityScore pieces :=
  proportional_coarsening pieces proportional
#print axioms Pollenomics.AngularInterval.proportional_coarsening
