import Pollenomics.Statistics.AngularCapacityRepair

namespace Pollenomics.AngularCapacityScore

structure Transfer where
  added : Nat
  removed : Nat
  coefficient : Int

def addedMass (xs : List Transfer) : Int := (xs.map fun x => (x.added : Int)).sum

def removedMass (xs : List Transfer) : Int := (xs.map fun x => (x.removed : Int)).sum

def addedScore (xs : List Transfer) : Int :=
  (xs.map fun x => (x.added : Int) * x.coefficient).sum

def removedScore (xs : List Transfer) : Int :=
  (xs.map fun x => (x.removed : Int) * x.coefficient).sum

theorem score_interval (xs : List Transfer) (low high : Int)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high) :
    low * addedMass xs ≤ addedScore xs ∧ addedScore xs ≤ high * addedMass xs ∧
    low * removedMass xs ≤ removedScore xs ∧ removedScore xs ≤ high * removedMass xs := by
  induction xs with
  | nil =>
    simp only [addedMass, removedMass, addedScore, removedScore, List.map_nil, List.sum_nil, Int.mul_zero]
    exact ⟨Int.le_refl _, Int.le_refl _, Int.le_refl _, Int.le_refl _⟩
  | cons x xs ih =>
    have hx := coefficients x (by simp)
    have ht := ih (by intro y hy; exact coefficients y (by simp [hy]))
    have h1 := Int.mul_le_mul_of_nonneg_left hx.1 (Int.natCast_nonneg x.added)
    have h2 := Int.mul_le_mul_of_nonneg_left hx.2 (Int.natCast_nonneg x.added)
    have h3 := Int.mul_le_mul_of_nonneg_left hx.1 (Int.natCast_nonneg x.removed)
    have h4 := Int.mul_le_mul_of_nonneg_left hx.2 (Int.natCast_nonneg x.removed)
    have a : (x.added : Int) * low = low * (x.added : Int) := by ac_rfl
    have b : (x.added : Int) * high = high * (x.added : Int) := by ac_rfl
    have c : (x.removed : Int) * low = low * (x.removed : Int) := by ac_rfl
    have d : (x.removed : Int) * high = high * (x.removed : Int) := by ac_rfl
    rw [a] at h1
    rw [b] at h2
    rw [c] at h3
    rw [d] at h4
    simp only [addedMass, removedMass, addedScore, removedScore, List.map_cons,
      List.sum_cons, Int.mul_add] at *
    exact ⟨Int.add_le_add h1 ht.1, Int.add_le_add h2 ht.2.1,
      Int.add_le_add h3 ht.2.2.1, Int.add_le_add h4 ht.2.2.2⟩

theorem transfer_score_bound (xs : List Transfer) (low high : Int)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (balanced : addedMass xs = removedMass xs) :
    -((high - low) * addedMass xs) ≤ addedScore xs - removedScore xs ∧
      addedScore xs - removedScore xs ≤ (high - low) * addedMass xs := by
  have h := score_interval xs low high coefficients
  rw [← balanced] at h
  simp only [Int.sub_mul] at *
  constructor <;> omega

open Pollenomics.AngularPartition
open Pollenomics.AngularCapacityRepair

structure WeightedSector where
  sector : Pollenomics.AngularCapacityRepair.Sector
  coefficient : Int

def sectors (xs : List WeightedSector) : List Pollenomics.AngularCapacityRepair.Sector :=
  xs.map WeightedSector.sector

def transfers (xs : List WeightedSector) (addition : List Nat) : List Transfer :=
  List.zipWith (fun x extra => ⟨extra, lost x.sector, x.coefficient⟩) xs addition

def originalScore (xs : List WeightedSector) : Int :=
  (xs.map fun x => (x.sector.selected : Int) * x.coefficient).sum

def repairedScore (xs : List WeightedSector) (addition : List Nat) : Int :=
  (List.zipWith (fun x extra => ((retained x.sector + extra : Nat) : Int) * x.coefficient)
    xs addition).sum

theorem retained_identity (x : Pollenomics.AngularCapacityRepair.Sector) :
    retained x + lost x = x.selected := by
  unfold lost
  have bound := retained_selected x
  omega

theorem score_combination (a b c d e f g h : Int)
    (part : a + b = c) (tail : d - e = f - g) :
    h + d - (b + e) = a + h + f - (c + g) := by omega

theorem transfer_identities (xs : List WeightedSector) (addition : List Nat)
    (bounded : Bounded ((sectors xs).map spare) addition) :
    addedMass (transfers xs addition) = (addition.sum : Int) ∧
    removedMass (transfers xs addition) = (total lost (sectors xs) : Int) ∧
    addedScore (transfers xs addition) - removedScore (transfers xs addition) =
      repairedScore xs addition - originalScore xs := by
  induction xs generalizing addition with
  | nil =>
    cases bounded
    simp only [addedMass, removedMass, addedScore, removedScore, transfers, sectors,
      total, originalScore, repairedScore, List.zipWith_nil_left, List.map_nil,
      List.sum_nil, Int.natCast_zero, Int.sub_self, and_self]
  | cons x xs ih =>
    cases addition with
    | nil => cases bounded
    | cons y ys =>
      cases bounded with
      | cons h rest =>
        have ht := ih ys rest
        have part := retained_identity x.sector
        simp only [addedMass, removedMass, addedScore, removedScore, transfers, sectors,
          total, originalScore, repairedScore, List.map_cons, List.zipWith_cons_cons,
          List.sum_cons, Int.natCast_add, Int.add_mul] at *
        have partInt : ((retained x.sector : Int) + (lost x.sector : Int)) * x.coefficient =
            (x.sector.selected : Int) * x.coefficient := by
          rw [← Int.natCast_add, part]
        simp only [Int.add_mul] at partInt
        constructor
        · rw [ht.1]
        constructor
        · rw [ht.2.1]
        · exact score_combination _ _ _ _ _ _ _ _ partInt ht.2.2

theorem transfer_coefficients (xs : List WeightedSector) (addition : List Nat)
    (low high : Int)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high) :
    ∀ t ∈ transfers xs addition, low ≤ t.coefficient ∧ t.coefficient ≤ high := by
  induction xs generalizing addition with
  | nil => simp [transfers]
  | cons x xs ih =>
    cases addition with
    | nil => simp [transfers]
    | cons y ys =>
      intro t present
      simp only [transfers, List.zipWith_cons_cons, List.mem_cons] at present
      rcases present with same | tail
      · subst t
        exact coefficients x (by simp)
      · apply ih ys (by intro z member; exact coefficients z (by simp [member]))
        exact tail

/-- Every equal-total capacity change admits a mass-preserving repair whose
score change is bounded by the coefficient range times the moved mass. -/
theorem repaired_score_bound (xs : List WeightedSector) (low high : Int)
    (valid : ∀ x ∈ xs, x.sector.selected ≤ x.sector.oldCapacity)
    (coefficients : ∀ x ∈ xs, low ≤ x.coefficient ∧ x.coefficient ≤ high)
    (equalTotal : total Sector.oldCapacity (sectors xs) = total Sector.newCapacity (sectors xs)) :
    ∃ addition repaired : List Nat,
      Bounded ((sectors xs).map spare) addition ∧
      repaired = combine (sectors xs) addition ∧
      Bounded ((sectors xs).map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected (sectors xs) ∧
      2 * addition.sum ≤ total removedCapacity (sectors xs) + total addedCapacity (sectors xs) ∧
      -((high - low) * (addition.sum : Int)) ≤ repairedScore xs addition - originalScore xs ∧
      repairedScore xs addition - originalScore xs ≤ (high - low) * (addition.sum : Int) := by
  have validSectors : ∀ s ∈ sectors xs, s.selected ≤ s.oldCapacity := by
    intro s present
    obtain ⟨x, member, rfl⟩ := List.mem_map.mp present
    exact valid x member
  obtain ⟨addition, repaired, bounded, same, repairedBound, mass, movedBound⟩ :=
    bounded_repair (sectors xs) validSectors equalTotal
  have validCombine := combine_valid (sectors xs) addition bounded
  have conserved := retained_and_lost (sectors xs)
  have moved : addition.sum = total lost (sectors xs) := by
    rw [same, validCombine.2] at mass
    omega
  have identities := transfer_identities xs addition bounded
  have balance : addedMass (transfers xs addition) = removedMass (transfers xs addition) := by
    rw [identities.1, identities.2.1, moved]
  have limits := transfer_score_bound (transfers xs addition) low high
    (transfer_coefficients xs addition low high coefficients) balance
  rw [identities.1, identities.2.2] at limits
  exact ⟨addition, repaired, bounded, same, repairedBound, mass, movedBound, limits⟩

theorem twice_score_bound (range moved distance delta : Int)
    (rangeNonnegative : 0 ≤ range) (movement : 2 * moved ≤ distance)
    (lower : -(range * moved) ≤ delta) (upper : delta ≤ range * moved) :
    -(range * distance) ≤ 2 * delta ∧ 2 * delta ≤ range * distance := by
  have scaled := Int.mul_le_mul_of_nonneg_left movement rangeNonnegative
  have factor : range * (2 * moved) = 2 * (range * moved) := by ac_rfl
  rw [factor] at scaled
  constructor <;> omega

/-- A same-axis equal-total capacity change admits a repair with a score error
bounded by coefficient range times half the capacity L1 distance. -/
theorem capacity_repair_score_bound (xs : List WeightedSector) (low high : Int)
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
          total addedCapacity (sectors xs) : Nat) : Int) := by
  obtain ⟨addition, repaired, bounded, same, repairBound, mass, moved, lower, upper⟩ :=
    repaired_score_bound xs low high valid coefficients equalTotal
  have movedInt : 2 * (addition.sum : Int) ≤
      ((total removedCapacity (sectors xs) + total addedCapacity (sectors xs) : Nat) : Int) := by
    have cast := Int.ofNat_le.mpr moved
    simpa only [Int.natCast_mul] using cast
  have limits := twice_score_bound (high - low) (addition.sum : Int)
    ((total removedCapacity (sectors xs) + total addedCapacity (sectors xs) : Nat) : Int)
    (repairedScore xs addition - originalScore xs) (by omega) movedInt lower upper
  exact ⟨addition, repaired, bounded, same, repairBound, mass, limits⟩

end Pollenomics.AngularCapacityScore
