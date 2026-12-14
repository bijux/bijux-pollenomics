import Pollenomics.Statistics.AngularCapacityOptimal

namespace Pollenomics.AngularCapacityAsymmetric

open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair Pollenomics.AngularCapacityScore Pollenomics.AngularCapacityOptimal

/-- Without equal totals, a feasible repair moves at most the removed capacity. -/
theorem asymmetric_repair_score_bound (xs : List WeightedSector) (low high : Int)
    (rangeOrder : low ≤ high)
    (valid : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (fit : total Sector.selected (sectors xs) ≤ total Sector.newCapacity (sectors xs)) :
    ∃ addition repaired : List Nat,
      Bounded ((sectors xs).map spare) addition ∧
      repaired = combine (sectors xs) addition ∧
      Bounded ((sectors xs).map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected (sectors xs) ∧
      -((high - low) * (total removedCapacity (sectors xs) : Int)) ≤
        repairedScore xs addition - originalScore xs ∧
      repairedScore xs addition - originalScore xs ≤
        (high - low) * (total removedCapacity (sectors xs) : Int) := by
  have validSectors : ∀ s ∈ sectors xs, s.selected ≤ s.oldCapacity := by
    intro s present
    obtain ⟨x, member, rfl⟩ := List.mem_map.mp present
    exact valid x member
  obtain ⟨addition, repaired, bounded, same, repairedBound, mass, moved⟩ :=
    repair_exists (sectors xs) fit
  have lossBound := lost_le_total_removed (sectors xs) validSectors
  have movedBound : (addition.sum : Int) ≤ (total removedCapacity (sectors xs) : Int) := by
    rw [moved]
    exact Int.ofNat_le.mpr lossBound
  have identities := transfer_identities xs addition bounded
  have balance : addedMass (transfers xs addition) = removedMass (transfers xs addition) := by
    rw [identities.1, identities.2.1, moved]
  have limits := transfer_score_bound (transfers xs addition) low high
    (transfer_coefficients xs addition low high coefficients) balance
  rw [identities.1, identities.2.2] at limits
  have rangeNonnegative : 0 ≤ high - low := by omega
  have wider := Int.mul_le_mul_of_nonneg_left movedBound rangeNonnegative
  have lowBound : -((high - low) * (total removedCapacity (sectors xs) : Int)) ≤
      repairedScore xs addition - originalScore xs := by omega
  have highBound : repairedScore xs addition - originalScore xs ≤
      (high - low) * (total removedCapacity (sectors xs) : Int) := by omega
  exact ⟨addition, repaired, bounded, same, repairedBound, mass, lowBound, highBound⟩

theorem comparable_fit (xs ys : List WeightedSector) (matched : ReverseAxes xs ys)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys)) :
    total Sector.selected (sectors xs) ≤ total Sector.newCapacity (sectors xs) ∧
    total Sector.selected (sectors ys) ≤ total Sector.newCapacity (sectors ys) := by
  have oldValid : ∀ s ∈ sectors xs, s.selected ≤ s.oldCapacity := by
    intro s present
    obtain ⟨x, member, rfl⟩ := List.mem_map.mp present
    exact validOld x member
  have newValid : ∀ s ∈ sectors ys, s.selected ≤ s.oldCapacity := by
    intro s present
    obtain ⟨y, member, rfl⟩ := List.mem_map.mp present
    exact validNew y member
  have oldFit := selected_le_old_total (sectors xs) oldValid
  have newFit := selected_le_old_total (sectors ys) newValid
  have summary := reverse_summary xs ys matched
  constructor <;> omega

theorem compare_maximum_asymmetric (old new oldRepair newRepair removed added : Int)
    (newOptimal : newRepair ≤ new) (oldOptimal : oldRepair ≤ old)
    (forward : -removed ≤ newRepair - old)
    (backward : -added ≤ oldRepair - new) :
    -removed ≤ new - old ∧ new - old ≤ added := by
  constructor <;> omega

theorem compare_minimum_asymmetric (old new oldRepair newRepair removed added : Int)
    (newOptimal : new ≤ newRepair) (oldOptimal : old ≤ oldRepair)
    (forward : newRepair - old ≤ removed)
    (backward : oldRepair - new ≤ added) :
    -added ≤ new - old ∧ new - old ≤ removed := by
  constructor <;> omega

/-- With unequal total capacities, added and removed capacity control the
opposite directions of checked maximum change. -/
theorem checked_maximum_asymmetric (xs ys : List WeightedSector) (low high mass oldCut newCut : Int)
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
        (high - low) * (total addedCapacity (sectors xs) : Int) := by
  have summary := reverse_summary xs ys matched
  have reverseCoeff := reverse_coefficients xs ys matched low high coefficients
  have fits := comparable_fit xs ys matched validOld validNew equalMass
  have newMass : (total Sector.selected (sectors ys) : Int) = mass := by rw [← equalMass, oldMass]
  have newOptimal := checked_maximum_against_repairs xs ys mass newCut matched newChecked newMass
  have oldOptimal := checked_maximum_against_repairs ys xs mass oldCut
    (reverse_axes_symm xs ys matched) oldChecked oldMass
  obtain ⟨addX, repairX, boundX, sameX, validX, massX, lowerX, upperX⟩ :=
    asymmetric_repair_score_bound xs low high rangeOrder validOld coefficients fits.1
  obtain ⟨addY, repairY, boundY, sameY, validY, massY, lowerY, upperY⟩ :=
    asymmetric_repair_score_bound ys low high rangeOrder validNew reverseCoeff fits.2
  have bestNew := newOptimal addX repairX boundX sameX validX (by rw [← equalMass]; exact massX)
  have bestOld := oldOptimal addY repairY boundY sameY validY (by rw [equalMass]; exact massY)
  rw [← summary.2.2.2] at lowerY
  exact compare_maximum_asymmetric _ _ _ _ _ _ bestNew bestOld lowerX lowerY

/-- Unequal total capacities reverse the added/removed roles for minima. -/
theorem checked_minimum_asymmetric (xs ys : List WeightedSector) (low high mass oldCut newCut : Int)
    (matched : ReverseAxes xs ys)
    (rangeOrder : low ≤ high)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys))
    (oldMass : (total Sector.selected (sectors xs) : Int) = mass)
    (oldChecked : Pollenomics.AngularMask.check
      ((xs.map targetSector).map Pollenomics.AngularMask.reverseSector) mass oldCut = true)
    (newChecked : Pollenomics.AngularMask.check
      ((ys.map targetSector).map Pollenomics.AngularMask.reverseSector) mass newCut = true) :
    -((high - low) * (total addedCapacity (sectors xs) : Int)) ≤
        originalScore ys - originalScore xs ∧
      originalScore ys - originalScore xs ≤
        (high - low) * (total removedCapacity (sectors xs) : Int) := by
  have summary := reverse_summary xs ys matched
  have reverseCoeff := reverse_coefficients xs ys matched low high coefficients
  have fits := comparable_fit xs ys matched validOld validNew equalMass
  have newMass : (total Sector.selected (sectors ys) : Int) = mass := by rw [← equalMass, oldMass]
  have newOptimal := checked_minimum_against_repairs xs ys mass newCut matched newChecked newMass
  have oldOptimal := checked_minimum_against_repairs ys xs mass oldCut
    (reverse_axes_symm xs ys matched) oldChecked oldMass
  obtain ⟨addX, repairX, boundX, sameX, validX, massX, lowerX, upperX⟩ :=
    asymmetric_repair_score_bound xs low high rangeOrder validOld coefficients fits.1
  obtain ⟨addY, repairY, boundY, sameY, validY, massY, lowerY, upperY⟩ :=
    asymmetric_repair_score_bound ys low high rangeOrder validNew reverseCoeff fits.2
  have bestNew := newOptimal addX repairX boundX sameX validX (by rw [← equalMass]; exact massX)
  have bestOld := oldOptimal addY repairY boundY sameY validY (by rw [equalMass]; exact massY)
  rw [← summary.2.2.2] at upperY
  exact compare_minimum_asymmetric _ _ _ _ _ _ bestNew bestOld upperX upperY

end Pollenomics.AngularCapacityAsymmetric
