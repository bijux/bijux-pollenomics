import Pollenomics.Statistics.AngularCapacityOptimal
open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair
open Pollenomics.AngularCapacityScore Pollenomics.AngularCapacityOptimal
example (xs ys : List WeightedSector) (low high mass oldCut newCut : Int)
    (matched : ReverseAxes xs ys)
    (rangeOrder : low ≤ high)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalCapacity : total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors xs))
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys))
    (oldMass : (total Sector.selected (sectors xs) : Int) = mass)
    (oldChecked : Pollenomics.AngularMask.check
      ((xs.map targetSector).map Pollenomics.AngularMask.reverseSector) mass oldCut = true)
    (newChecked : Pollenomics.AngularMask.check
      ((ys.map targetSector).map Pollenomics.AngularMask.reverseSector) mass newCut = true) :
    -((high - low) * ((total removedCapacity (sectors xs) +
        total addedCapacity (sectors xs) : Nat) : Int)) ≤
        2 * (originalScore ys - originalScore xs) ∧
      2 * (originalScore ys - originalScore xs) ≤
        (high - low) * ((total removedCapacity (sectors xs) +
          total addedCapacity (sectors xs) : Nat) : Int) :=
  checked_minimum_stability xs ys low high mass oldCut newCut matched rangeOrder validOld validNew
    coefficients equalCapacity equalMass oldMass oldChecked newChecked
#print axioms Pollenomics.AngularCapacityOptimal.checked_minimum_stability
