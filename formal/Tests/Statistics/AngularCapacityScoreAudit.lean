import Pollenomics.Statistics.AngularCapacityScore
open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair Pollenomics.AngularCapacityScore
example (xs : List WeightedSector) (low high : Int)
    (rangeOrder : low ≤ high)
    (valid : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalTotal : total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors xs)) :
    ∃ addition repaired : List Nat,
      Bounded ((sectors xs).map spare) addition ∧
      repaired = combine (sectors xs) addition ∧
      Bounded ((sectors xs).map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected (sectors xs) ∧
      -((high - low) * ((total removedCapacity (sectors xs) +
        total addedCapacity (sectors xs) : Nat) : Int)) ≤
          2 * (repairedScore xs addition - originalScore xs) ∧
      2 * (repairedScore xs addition - originalScore xs) ≤
        (high - low) * ((total removedCapacity (sectors xs) +
          total addedCapacity (sectors xs) : Nat) : Int) :=
  capacity_repair_score_bound xs low high rangeOrder valid coefficients equalTotal
#print axioms Pollenomics.AngularCapacityScore.capacity_repair_score_bound
