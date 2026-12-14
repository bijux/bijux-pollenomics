import Pollenomics.Statistics.AngularSectorRange
open Pollenomics.AngularPartition Pollenomics.AngularSectorRange
example (capacity : Nat) (otherCaps : List Nat) (mass : Nat)
    (excess : capacity + otherCaps.sum < mass) :
    ¬ ∃ chosen otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass := over_capacity_refused capacity otherCaps mass excess
#print axioms Pollenomics.AngularSectorRange.over_capacity_refused
