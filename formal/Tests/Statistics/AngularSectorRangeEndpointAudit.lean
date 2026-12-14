import Pollenomics.Statistics.AngularSectorRange
open Pollenomics.AngularPartition Pollenomics.AngularSectorRange
example (capacity : Nat) (otherCaps : List Nat) (mass : Nat)
    (fit : mass ≤ capacity + otherCaps.sum) :
    (∃ others, lowerSelection otherCaps mass ≤ capacity ∧ Bounded otherCaps others ∧
      lowerSelection otherCaps mass + others.sum = mass) ∧
    (∃ others, upperSelection capacity mass ≤ capacity ∧ Bounded otherCaps others ∧
      upperSelection capacity mass + others.sum = mass) :=
  endpoint_attainment capacity otherCaps mass fit
#print axioms Pollenomics.AngularSectorRange.endpoint_attainment
