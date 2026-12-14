import Pollenomics.Statistics.AngularCapacityRepair
open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair
example (xs : List Sector)
    (valid : ∀ s ∈ xs, s.selected ≤ s.oldCapacity)
    (equalTotal : total Sector.oldCapacity xs = total Sector.newCapacity xs) :
    ∃ addition repaired : List Nat,
      Bounded (xs.map spare) addition ∧
      repaired = combine xs addition ∧
      Bounded (xs.map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected xs ∧
      2 * addition.sum ≤ total removedCapacity xs + total addedCapacity xs :=
  bounded_repair xs valid equalTotal
#print axioms Pollenomics.AngularCapacityRepair.bounded_repair
