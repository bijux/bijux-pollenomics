import Pollenomics.Statistics.AngularPartition
open Pollenomics.AngularPartition
example (caps masses : List Nat) (coefficient : Int) (valid : Bounded caps masses) :
    Pollenomics.AngularMask.selectedScore (childChoices coefficient caps masses) = score coefficient masses ∧
      Pollenomics.AngularMask.selectedMass (childChoices coefficient caps masses) = (masses.sum : Int) :=
  child_angular_equivalence caps masses coefficient valid
#print axioms Pollenomics.AngularPartition.child_angular_equivalence
