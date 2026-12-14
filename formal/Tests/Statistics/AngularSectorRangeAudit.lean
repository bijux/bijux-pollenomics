import Pollenomics.Statistics.AngularSectorRange
open Pollenomics.AngularPartition Pollenomics.AngularSectorRange
example (capacity : Nat) (otherCaps : List Nat) (mass chosen : Nat) :
    (∃ otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass) ↔
    lowerSelection otherCaps mass ≤ chosen ∧ chosen ≤ upperSelection capacity mass :=
  attainable_iff_range capacity otherCaps mass chosen
#print axioms Pollenomics.AngularSectorRange.attainable_iff_range
