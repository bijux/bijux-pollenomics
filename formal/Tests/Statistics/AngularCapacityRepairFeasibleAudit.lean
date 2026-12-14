import Pollenomics.Statistics.AngularCapacityRepair
open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair
example (xs : List Sector)
    (fit : total Sector.selected xs ≤ total Sector.newCapacity xs) :
    ∃ addition repaired : List Nat,
      Bounded (xs.map spare) addition ∧
      repaired = combine xs addition ∧
      Bounded (xs.map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected xs ∧
      addition.sum = total lost xs :=
  repair_exists xs fit
#print axioms Pollenomics.AngularCapacityRepair.repair_exists
