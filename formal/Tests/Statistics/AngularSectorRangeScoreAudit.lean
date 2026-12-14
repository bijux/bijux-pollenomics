import Pollenomics.Statistics.AngularSectorRange
open Pollenomics.AngularPartition Pollenomics.AngularSectorRange
example (capacity : Nat) (otherCaps : List Nat) (mass chosen : Nat) (coefficient : Int)
    (lower : lowerSelection otherCaps mass ≤ chosen)
    (upper : chosen ≤ upperSelection capacity mass) :
    ∃ otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass ∧
      score coefficient (chosen::otherMasses) = (mass : Int)*coefficient :=
  range_witness_preserves_score capacity otherCaps mass chosen coefficient lower upper
#print axioms Pollenomics.AngularSectorRange.range_witness_preserves_score
