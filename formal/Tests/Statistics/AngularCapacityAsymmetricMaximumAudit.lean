import Pollenomics.Statistics.AngularCapacityAsymmetric
open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair
open Pollenomics.AngularCapacityScore Pollenomics.AngularCapacityOptimal Pollenomics.AngularCapacityAsymmetric
example (xs ys : List WeightedSector) (low high mass oldCut newCut : Int)
    (matched : ReverseAxes xs ys)
    (rangeOrder : low ≤ high)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys))
    (oldMass : (total Sector.selected (sectors xs) : Int) = mass)
    (oldChecked : Pollenomics.AngularMask.check (xs.map targetSector) mass oldCut = true)
    (newChecked : Pollenomics.AngularMask.check (ys.map targetSector) mass newCut = true) :
    -((high - low) * (total removedCapacity (sectors xs) : Int)) ≤
        originalScore ys - originalScore xs ∧
      originalScore ys - originalScore xs ≤
        (high - low) * (total addedCapacity (sectors xs) : Int) :=
  checked_maximum_asymmetric xs ys low high mass oldCut newCut matched rangeOrder validOld validNew
    coefficients equalMass oldMass oldChecked newChecked
#print axioms Pollenomics.AngularCapacityAsymmetric.checked_maximum_asymmetric
