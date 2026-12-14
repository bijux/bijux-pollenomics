import Pollenomics.Statistics.AngularGroupedOptimum
open Pollenomics.AngularMask Pollenomics.AngularPartition Pollenomics.AngularGroupedOptimum
example (groups : List SectorPartition) (plans : List (List Nat)) (mass : Nat)
    (threshold : Int) (valid : ChildPlans groups plans)
    (accepted : check (groups.map parentSector) mass threshold = true)
    (sameMass : planMass plans = mass) : planScore groups plans ≤ parentScore groups :=
  checked_maximum_child_plan groups plans mass threshold valid accepted sameMass
#print axioms Pollenomics.AngularGroupedOptimum.checked_maximum_child_plan
