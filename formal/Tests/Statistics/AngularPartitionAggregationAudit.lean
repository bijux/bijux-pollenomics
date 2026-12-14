import Pollenomics.Statistics.AngularPartition
open Pollenomics.AngularPartition
example (groups : List SectorPartition) (plans : List (List Nat)) (valid : ChildPlans groups plans) :
    (∀ group ∈ aggregatePlan groups plans, ValidPartition group) ∧
    parentMass (aggregatePlan groups plans) = planMass plans ∧
    parentScore (aggregatePlan groups plans) = planScore groups plans := aggregate_plan groups plans valid
#print axioms Pollenomics.AngularPartition.aggregate_plan
