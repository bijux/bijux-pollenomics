import Pollenomics.Statistics.AngularPartition

namespace Pollenomics.AngularCapacityRepair

open Pollenomics.AngularPartition

structure Sector where
  oldCapacity : Nat
  newCapacity : Nat
  selected : Nat

def retained (s : Sector) : Nat := min s.selected s.newCapacity

def lost (s : Sector) : Nat := s.selected - retained s

def spare (s : Sector) : Nat := s.newCapacity - retained s

def removedCapacity (s : Sector) : Nat := s.oldCapacity - s.newCapacity

def addedCapacity (s : Sector) : Nat := s.newCapacity - s.oldCapacity

def total (f : Sector → Nat) (xs : List Sector) : Nat := (xs.map f).sum

theorem retained_fits (s : Sector) : retained s ≤ s.newCapacity := by
  exact Nat.min_le_right _ _

theorem retained_selected (s : Sector) : retained s ≤ s.selected := by
  exact Nat.min_le_left _ _

theorem lost_le_removed (s : Sector) (valid : s.selected ≤ s.oldCapacity) :
    lost s ≤ removedCapacity s := by
  unfold lost removedCapacity retained
  omega

theorem retained_and_lost (xs : List Sector) :
    total retained xs + total lost xs = total Sector.selected xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    have h : retained x + lost x = x.selected := by
      unfold lost
      have bound := retained_selected x
      omega
    simp only [total, List.map_cons, List.sum_cons] at *
    omega

theorem retained_and_spare (xs : List Sector) :
    total retained xs + total spare xs = total Sector.newCapacity xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    have h : retained x + spare x = x.newCapacity := by
      unfold spare
      have bound := retained_fits x
      omega
    simp only [total, List.map_cons, List.sum_cons] at *
    omega

theorem selected_le_old_total (xs : List Sector)
    (valid : ∀ s ∈ xs, s.selected ≤ s.oldCapacity) :
    total Sector.selected xs ≤ total Sector.oldCapacity xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    have hx := valid x (by simp)
    have ht := ih (by intro y hy; exact valid y (by simp [hy]))
    simp only [total, List.map_cons, List.sum_cons] at *
    omega

theorem lost_le_total_removed (xs : List Sector)
    (valid : ∀ s ∈ xs, s.selected ≤ s.oldCapacity) :
    total lost xs ≤ total removedCapacity xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    have hx := lost_le_removed x (valid x (by simp))
    have ht := ih (by intro y hy; exact valid y (by simp [hy]))
    simp only [total, List.map_cons, List.sum_cons] at *
    omega

theorem capacity_balance_identity (xs : List Sector) :
    total Sector.newCapacity xs + total removedCapacity xs =
      total Sector.oldCapacity xs + total addedCapacity xs := by
  induction xs with
  | nil => simp [total]
  | cons x xs ih =>
    have head : x.newCapacity + removedCapacity x =
        x.oldCapacity + addedCapacity x := by
      unfold removedCapacity addedCapacity
      omega
    simp only [total, List.map_cons, List.sum_cons] at *
    omega

theorem capacity_balance (xs : List Sector)
    (equalTotal : total Sector.oldCapacity xs = total Sector.newCapacity xs) :
    total removedCapacity xs = total addedCapacity xs := by
  have h := capacity_balance_identity xs
  omega

theorem lost_fits_spare (xs : List Sector)
    (fit : total Sector.selected xs ≤ total Sector.newCapacity xs) :
    total lost xs ≤ total spare xs := by
  have a := retained_and_lost xs
  have b := retained_and_spare xs
  omega

theorem spare_replacement_exists (xs : List Sector)
    (fit : total Sector.selected xs ≤ total Sector.newCapacity xs) :
    ∃ addition : List Nat, Bounded (xs.map spare) addition ∧
      addition.sum = total lost xs := by
  apply refinement_witness
  exact lost_fits_spare xs fit

def combine (xs : List Sector) (addition : List Nat) : List Nat :=
  List.zipWith (fun s extra => retained s + extra) xs addition

theorem combine_valid (xs : List Sector) (addition : List Nat)
    (bounded : Bounded (xs.map spare) addition) :
    Bounded (xs.map Sector.newCapacity) (combine xs addition) ∧
      (combine xs addition).sum = total retained xs + addition.sum := by
  induction xs generalizing addition with
  | nil =>
    cases bounded
    simp [combine, total, Bounded.nil]
  | cons x xs ih =>
    cases addition with
    | nil => cases bounded
    | cons y ys =>
      cases bounded with
      | cons h rest =>
        have ht := ih ys rest
        have hcap := retained_fits x
        have hextra : retained x + y ≤ x.newCapacity := by
          unfold spare at h
          omega
        constructor
        · exact Bounded.cons hextra ht.1
        · simp only [combine, List.zipWith_cons_cons, List.sum_cons, total, List.map_cons] at *
          omega

theorem repair_exists (xs : List Sector)
    (fit : total Sector.selected xs ≤ total Sector.newCapacity xs) :
    ∃ addition repaired : List Nat,
      Bounded (xs.map spare) addition ∧
      repaired = combine xs addition ∧
      Bounded (xs.map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected xs ∧
      addition.sum = total lost xs := by
  obtain ⟨addition, bounded, sum⟩ := spare_replacement_exists xs fit
  have combined := combine_valid xs addition bounded
  have conserved := retained_and_lost xs
  refine ⟨addition, combine xs addition, bounded, rfl, combined.1, ?_, sum⟩
  rw [combined.2, sum]
  exact conserved

/-- A feasible selection can be repaired on the same axis, moving no more than
half the total absolute capacity change when total capacity is conserved. -/
theorem bounded_repair (xs : List Sector)
    (valid : ∀ s ∈ xs, s.selected ≤ s.oldCapacity)
    (equalTotal : total Sector.oldCapacity xs = total Sector.newCapacity xs) :
    ∃ addition repaired : List Nat,
      Bounded (xs.map spare) addition ∧
      repaired = combine xs addition ∧
      Bounded (xs.map Sector.newCapacity) repaired ∧
      repaired.sum = total Sector.selected xs ∧
      2 * addition.sum ≤ total removedCapacity xs + total addedCapacity xs := by
  have fit : total Sector.selected xs ≤ total Sector.newCapacity xs := by
    rw [← equalTotal]
    exact selected_le_old_total xs valid
  obtain ⟨addition, repaired, bound, same, newBound, mass, moved⟩ := repair_exists xs fit
  have lossBound := lost_le_total_removed xs valid
  have balance := capacity_balance xs equalTotal
  refine ⟨addition, repaired, bound, same, newBound, mass, ?_⟩
  rw [moved]
  omega

end Pollenomics.AngularCapacityRepair
