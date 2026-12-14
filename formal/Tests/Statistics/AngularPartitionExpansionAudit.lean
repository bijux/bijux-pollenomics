import Pollenomics.Statistics.AngularPartition
open Pollenomics.AngularPartition
example (groups : List SectorPartition) (valid : ∀ group ∈ groups, ValidPartition group) :
    ChildPlans groups (expandPlan groups) ∧
      planMass (expandPlan groups) = parentMass groups ∧
      planScore groups (expandPlan groups) = parentScore groups := expansion_witness groups valid
#print axioms Pollenomics.AngularPartition.expansion_witness
