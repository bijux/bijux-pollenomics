import Pollenomics.Statistics.AngularPartition
open Pollenomics.AngularPartition
example (groups : List SectorPartition) :
    Pollenomics.AngularMask.selectedScore (groups.map parentChoice) = parentScore groups ∧
      Pollenomics.AngularMask.selectedMass (groups.map parentChoice) = (parentMass groups : Int) :=
  parent_angular_equivalence groups
#print axioms Pollenomics.AngularPartition.parent_angular_equivalence
