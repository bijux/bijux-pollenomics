import Pollenomics.Statistics.AngularCapacityScore

namespace Pollenomics.AngularCapacityOptimal

open Pollenomics.AngularPartition Pollenomics.AngularCapacityRepair Pollenomics.AngularCapacityScore

/-- Matched sectors keep their identity and coefficient while swapping capacity roles. -/
inductive ReverseAxes : List WeightedSector → List WeightedSector → Prop
  | nil : ReverseAxes [] []
  | cons {x y : WeightedSector} {xs ys : List WeightedSector} :
      x.coefficient = y.coefficient →
      x.sector.oldCapacity = y.sector.newCapacity →
      x.sector.newCapacity = y.sector.oldCapacity →
      ReverseAxes xs ys → ReverseAxes (x :: xs) (y :: ys)

theorem reverse_summary (xs ys : List WeightedSector) (matched : ReverseAxes xs ys) :
    total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors ys) ∧
    total Sector.newCapacity (sectors xs) = total Sector.oldCapacity (sectors ys) ∧
    total removedCapacity (sectors xs) = total addedCapacity (sectors ys) ∧
    total addedCapacity (sectors xs) = total removedCapacity (sectors ys) := by
  induction matched with
  | nil => simp [total, sectors]
  | @cons x y xs ys coeff old new rest ih =>
    simp only [total, sectors, List.map_cons, List.sum_cons] at *
    have rem : removedCapacity x.sector = addedCapacity y.sector := by
      unfold removedCapacity addedCapacity
      rw [old, new]
    have add : addedCapacity x.sector = removedCapacity y.sector := by
      unfold removedCapacity addedCapacity
      rw [old, new]
    simp only [old, new, rem, add, ih.1, ih.2.1, ih.2.2.1, ih.2.2.2]
    exact ⟨trivial, trivial, trivial, trivial⟩

theorem reverse_coefficients (xs ys : List WeightedSector) (matched : ReverseAxes xs ys)
    (low high : Int)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high) :
    ∀ y ∈ ys, low ≤ y.coefficient ∧ y.coefficient ≤ high := by
  induction matched with
  | nil => simp
  | @cons x y xs ys coeff old new rest ih =>
    intro z present
    simp only [List.mem_cons] at present
    rcases present with same | tail
    · subst z
      rw [← coeff]
      exact coefficients x (by simp)
    · exact ih (by intro z member; exact coefficients z (by simp [member])) z tail

/-- The target dominates each feasible same-axis repaired selection at its mass. -/
def MaximumAgainstRepairs (source target : List WeightedSector) : Prop :=
  ∀ addition repaired : List Nat,
    Bounded ((sectors source).map spare) addition →
    repaired = combine (sectors source) addition →
    Bounded ((sectors source).map Sector.newCapacity) repaired →
    repaired.sum = total Sector.selected (sectors target) →
    repairedScore source addition ≤ originalScore target

theorem compare_maximum_values (old new oldRepair newRepair radius : Int)
    (newOptimal : newRepair ≤ new) (oldOptimal : oldRepair ≤ old)
    (forward : -radius ≤ 2 * (newRepair - old))
    (backward : -radius ≤ 2 * (oldRepair - new)) :
    -radius ≤ 2 * (new - old) ∧ 2 * (new - old) ≤ radius := by
  constructor <;> omega

theorem matched_maximum_stability (xs ys : List WeightedSector) (low high : Int)
    (matched : ReverseAxes xs ys)
    (rangeOrder : low ≤ high)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalCapacity : total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors xs))
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys))
    (newOptimal : MaximumAgainstRepairs xs ys)
    (oldOptimal : MaximumAgainstRepairs ys xs) :
    -((high - low) * ((total removedCapacity (sectors xs) +
        total addedCapacity (sectors xs) : Nat) : Int)) ≤
        2 * (originalScore ys - originalScore xs) ∧
      2 * (originalScore ys - originalScore xs) ≤
        (high - low) * ((total removedCapacity (sectors xs) +
          total addedCapacity (sectors xs) : Nat) : Int) := by
  have summary := reverse_summary xs ys matched
  have reverseTotal : total Sector.oldCapacity (sectors ys) =
      total Sector.newCapacity (sectors ys) := by omega
  have reverseCoeff := reverse_coefficients xs ys matched low high coefficients
  have distance : total removedCapacity (sectors ys) + total addedCapacity (sectors ys) =
      total removedCapacity (sectors xs) + total addedCapacity (sectors xs) := by
    rw [← summary.2.2.2, ← summary.2.2.1, Nat.add_comm]
  obtain ⟨addX, repairX, boundX, sameX, validX, massX, lowerX, upperX⟩ :=
    capacity_repair_score_bound xs low high rangeOrder validOld coefficients equalCapacity
  obtain ⟨addY, repairY, boundY, sameY, validY, massY, lowerY, upperY⟩ :=
    capacity_repair_score_bound ys low high rangeOrder validNew reverseCoeff reverseTotal
  have bestNew := newOptimal addX repairX boundX sameX validX (by rw [← equalMass]; exact massX)
  have bestOld := oldOptimal addY repairY boundY sameY validY (by rw [equalMass]; exact massY)
  rw [distance] at lowerY
  exact compare_maximum_values _ _ _ _ _ bestNew bestOld lowerX lowerY

/-- The target is no larger than any feasible same-axis repaired selection. -/
def MinimumAgainstRepairs (source target : List WeightedSector) : Prop :=
  ∀ addition repaired : List Nat,
    Bounded ((sectors source).map spare) addition →
    repaired = combine (sectors source) addition →
    Bounded ((sectors source).map Sector.newCapacity) repaired →
    repaired.sum = total Sector.selected (sectors target) →
    originalScore target ≤ repairedScore source addition

theorem compare_minimum_values (old new oldRepair newRepair radius : Int)
    (newOptimal : new ≤ newRepair) (oldOptimal : old ≤ oldRepair)
    (forward : 2 * (newRepair - old) ≤ radius)
    (backward : 2 * (oldRepair - new) ≤ radius) :
    -radius ≤ 2 * (new - old) ∧ 2 * (new - old) ≤ radius := by
  constructor <;> omega

theorem matched_minimum_stability (xs ys : List WeightedSector) (low high : Int)
    (matched : ReverseAxes xs ys)
    (rangeOrder : low ≤ high)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalCapacity : total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors xs))
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys))
    (newOptimal : MinimumAgainstRepairs xs ys)
    (oldOptimal : MinimumAgainstRepairs ys xs) :
    -((high - low) * ((total removedCapacity (sectors xs) +
        total addedCapacity (sectors xs) : Nat) : Int)) ≤
        2 * (originalScore ys - originalScore xs) ∧
      2 * (originalScore ys - originalScore xs) ≤
        (high - low) * ((total removedCapacity (sectors xs) +
          total addedCapacity (sectors xs) : Nat) : Int) := by
  have summary := reverse_summary xs ys matched
  have reverseTotal : total Sector.oldCapacity (sectors ys) =
      total Sector.newCapacity (sectors ys) := by omega
  have reverseCoeff := reverse_coefficients xs ys matched low high coefficients
  have distance : total removedCapacity (sectors ys) + total addedCapacity (sectors ys) =
      total removedCapacity (sectors xs) + total addedCapacity (sectors xs) := by
    rw [← summary.2.2.2, ← summary.2.2.1, Nat.add_comm]
  obtain ⟨addX, repairX, boundX, sameX, validX, massX, lowerX, upperX⟩ :=
    capacity_repair_score_bound xs low high rangeOrder validOld coefficients equalCapacity
  obtain ⟨addY, repairY, boundY, sameY, validY, massY, lowerY, upperY⟩ :=
    capacity_repair_score_bound ys low high rangeOrder validNew reverseCoeff reverseTotal
  have bestNew := newOptimal addX repairX boundX sameX validX (by rw [← equalMass]; exact massX)
  have bestOld := oldOptimal addY repairY boundY sameY validY (by rw [equalMass]; exact massY)
  rw [distance] at upperY
  exact compare_minimum_values _ _ _ _ _ bestNew bestOld upperX upperY

def targetSector (x : WeightedSector) : Pollenomics.AngularMask.Sector :=
  { capacity := x.sector.oldCapacity, coefficient := x.coefficient,
    selected := x.sector.selected }

def comparisonChoices (xs : List WeightedSector) (selection : List Nat) :
    List Pollenomics.AngularMask.Choice :=
  List.zipWith (fun x (amount : Nat) => ⟨targetSector x, (amount : Int)⟩) xs selection

def selectionScore (xs : List WeightedSector) (selection : List Nat) : Int :=
  (List.zipWith (fun x (amount : Nat) => (amount : Int) * x.coefficient) xs selection).sum

theorem comparison_properties (xs : List WeightedSector) (selection : List Nat)
    (bounded : Bounded ((sectors xs).map Sector.oldCapacity) selection) :
    (comparisonChoices xs selection).map Pollenomics.AngularMask.Choice.sector =
        xs.map targetSector ∧
    (∀ c ∈ comparisonChoices xs selection, 0 ≤ c.other ∧ c.other ≤ c.sector.capacity) ∧
    Pollenomics.AngularMask.otherMass (comparisonChoices xs selection) = (selection.sum : Int) ∧
    Pollenomics.AngularMask.otherScore (comparisonChoices xs selection) = selectionScore xs selection ∧
    Pollenomics.AngularMask.selectedScore (comparisonChoices xs selection) = originalScore xs := by
  induction xs generalizing selection with
  | nil =>
    cases bounded
    simp [comparisonChoices, Pollenomics.AngularMask.otherMass,
      Pollenomics.AngularMask.otherScore, Pollenomics.AngularMask.selectedScore,
      selectionScore, originalScore]
  | cons x xs ih =>
    cases selection with
    | nil => cases bounded
    | cons y ys =>
      cases bounded with
      | cons h rest =>
        have ht := ih ys rest
        constructor
        · simp only [comparisonChoices, List.zipWith_cons_cons, List.map_cons]
          simp only [comparisonChoices] at ht
          rw [ht.1]
        constructor
        · intro c present
          simp only [comparisonChoices, List.zipWith_cons_cons, List.mem_cons] at present
          rcases present with same | tail
          · subst c
            constructor
            · exact Int.natCast_nonneg _
            · exact Int.ofNat_le.mpr h
          · exact ht.2.1 c tail
        constructor
        · simp only [Pollenomics.AngularMask.otherMass, comparisonChoices,
            List.zipWith_cons_cons, List.map_cons, List.sum_cons, Int.natCast_add] at *
          rw [ht.2.2.1]
        constructor
        · simp only [Pollenomics.AngularMask.otherScore, selectionScore, comparisonChoices,
            List.zipWith_cons_cons, List.map_cons, List.sum_cons] at *
          rw [ht.2.2.2.1]
          rfl
        · simp only [Pollenomics.AngularMask.selectedScore, originalScore, comparisonChoices,
            targetSector, List.zipWith_cons_cons, List.map_cons, List.sum_cons] at *
          rw [ht.2.2.2.2]

theorem reverse_capacity_axis (xs ys : List WeightedSector) (matched : ReverseAxes xs ys) :
    (sectors xs).map Sector.newCapacity = (sectors ys).map Sector.oldCapacity := by
  induction matched with
  | nil => rfl
  | @cons x y xs ys coeff old new rest ih =>
    simp only [sectors, List.map_cons] at *
    rw [new, ih]

theorem repair_score_alignment (xs ys : List WeightedSector) (addition : List Nat)
    (matched : ReverseAxes xs ys)
    (bounded : Bounded ((sectors xs).map spare) addition) :
    selectionScore ys (combine (sectors xs) addition) = repairedScore xs addition := by
  induction matched generalizing addition with
  | nil =>
    cases bounded
    rfl
  | @cons x y xs ys coeff old new rest ih =>
    cases addition with
    | nil => cases bounded
    | cons first more =>
      cases bounded with
      | cons head tail =>
        have h := ih more tail
        simp only [selectionScore, combine, sectors, repairedScore, List.map_cons,
          List.zipWith_cons_cons, List.sum_cons] at *
        rw [← coeff, h]

/-- A checked threshold optimum dominates all feasible repairs from the matched axis. -/
theorem checked_maximum_against_repairs (xs ys : List WeightedSector)
    (mass threshold : Int) (matched : ReverseAxes xs ys)
    (accepted : Pollenomics.AngularMask.check (ys.map targetSector) mass threshold = true)
    (targetMass : (total Sector.selected (sectors ys) : Int) = mass) :
    MaximumAgainstRepairs xs ys := by
  intro addition repaired bounded same repairedBound repairedMass
  have targetBound : Bounded ((sectors ys).map Sector.oldCapacity) repaired := by
    rw [← reverse_capacity_axis xs ys matched]
    exact repairedBound
  have properties := comparison_properties ys repaired targetBound
  have otherMass : Pollenomics.AngularMask.otherMass (comparisonChoices ys repaired) = mass := by
    rw [properties.2.2.1, repairedMass, targetMass]
  have optimum := Pollenomics.AngularMask.check_optimal (ys.map targetSector) mass threshold
    (comparisonChoices ys repaired) accepted properties.1 properties.2.1 otherMass
  rw [properties.2.2.2.1, properties.2.2.2.2, same,
    repair_score_alignment xs ys addition matched bounded] at optimum
  exact optimum

/-- The negated-coefficient checker supplies the corresponding minimum claim. -/
theorem checked_minimum_against_repairs (xs ys : List WeightedSector)
    (mass threshold : Int) (matched : ReverseAxes xs ys)
    (accepted : Pollenomics.AngularMask.check
      ((ys.map targetSector).map Pollenomics.AngularMask.reverseSector) mass threshold = true)
    (targetMass : (total Sector.selected (sectors ys) : Int) = mass) :
    MinimumAgainstRepairs xs ys := by
  intro addition repaired bounded same repairedBound repairedMass
  have targetBound : Bounded ((sectors ys).map Sector.oldCapacity) repaired := by
    rw [← reverse_capacity_axis xs ys matched]
    exact repairedBound
  have properties := comparison_properties ys repaired targetBound
  have otherMass : Pollenomics.AngularMask.otherMass (comparisonChoices ys repaired) = mass := by
    rw [properties.2.2.1, repairedMass, targetMass]
  have optimum := Pollenomics.AngularMask.check_minimal (ys.map targetSector) mass threshold
    (comparisonChoices ys repaired) accepted properties.1 properties.2.1 otherMass
  rw [properties.2.2.2.1, properties.2.2.2.2, same,
    repair_score_alignment xs ys addition matched bounded] at optimum
  exact optimum

theorem reverse_axes_symm (xs ys : List WeightedSector) (matched : ReverseAxes xs ys) :
    ReverseAxes ys xs := by
  induction matched with
  | nil => exact ReverseAxes.nil
  | @cons x y xs ys coeff old new rest ih =>
    exact ReverseAxes.cons coeff.symm new.symm old.symm ih

/-- Checked maxima at the same positive mass obey the capacity-distance bound. -/
theorem checked_maximum_stability (xs ys : List WeightedSector) (low high mass oldCut newCut : Int)
    (matched : ReverseAxes xs ys)
    (rangeOrder : low ≤ high)
    (validOld : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (validNew : ∀ y ∈ ys, y.sector.selected ≤ y.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalCapacity : total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors xs))
    (equalMass : total Sector.selected (sectors xs) = total Sector.selected (sectors ys))
    (oldMass : (total Sector.selected (sectors xs) : Int) = mass)
    (oldChecked : Pollenomics.AngularMask.check (xs.map targetSector) mass oldCut = true)
    (newChecked : Pollenomics.AngularMask.check (ys.map targetSector) mass newCut = true) :
    -((high - low) * ((total removedCapacity (sectors xs) +
        total addedCapacity (sectors xs) : Nat) : Int)) ≤
        2 * (originalScore ys - originalScore xs) ∧
      2 * (originalScore ys - originalScore xs) ≤
        (high - low) * ((total removedCapacity (sectors xs) +
          total addedCapacity (sectors xs) : Nat) : Int) := by
  have newMass : (total Sector.selected (sectors ys) : Int) = mass := by rw [← equalMass, oldMass]
  have forward := checked_maximum_against_repairs xs ys mass newCut matched newChecked newMass
  have backward := checked_maximum_against_repairs ys xs mass oldCut
    (reverse_axes_symm xs ys matched) oldChecked oldMass
  exact matched_maximum_stability xs ys low high matched rangeOrder validOld validNew
    coefficients equalCapacity equalMass forward backward

/-- Checked minima obey the same symmetric capacity-distance bound. -/
theorem checked_minimum_stability (xs ys : List WeightedSector) (low high mass oldCut newCut : Int)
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
          total addedCapacity (sectors xs) : Nat) : Int) := by
  have newMass : (total Sector.selected (sectors ys) : Int) = mass := by rw [← equalMass, oldMass]
  have forward := checked_minimum_against_repairs xs ys mass newCut matched newChecked newMass
  have backward := checked_minimum_against_repairs ys xs mass oldCut
    (reverse_axes_symm xs ys matched) oldChecked oldMass
  exact matched_minimum_stability xs ys low high matched rangeOrder validOld validNew
    coefficients equalCapacity equalMass forward backward

end Pollenomics.AngularCapacityOptimal
