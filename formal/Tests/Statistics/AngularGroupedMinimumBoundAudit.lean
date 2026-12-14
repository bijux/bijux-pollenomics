import Pollenomics.Statistics.AngularGroupedOptimum
open Pollenomics.AngularMask Pollenomics.AngularPartition Pollenomics.AngularGroupedOptimum
example (groups : List SectorPartition) (plans : List (List Nat)) (mass : Nat)
    (threshold : Int) (valid : ChildPlans groups plans)
    (accepted : check ((groups.map parentSector).map reverseSector) mass threshold = true)
    (sameMass : planMass plans = mass) : parentScore groups ≤ planScore groups plans :=
  checked_minimum_child_plan groups plans mass threshold valid accepted sameMass
#print axioms Pollenomics.AngularGroupedOptimum.checked_minimum_child_plan
