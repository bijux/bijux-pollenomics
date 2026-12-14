import Pollenomics.Statistics.AngularMassSegment

namespace Pollenomics.AngularMassMinimumSegment

open Pollenomics.AngularMask Pollenomics.AngularMassSegment Pollenomics.AngularMassAffine

def reverseColumn (x : Column) : Column :=
  { capacity := x.capacity, coefficient := -x.coefficient }

def minimumSegment (low : List Column) (ties : List Nat) (high : List Column)
    (threshold : Int) (residual : Nat) : List Sector :=
  (segment (low.map reverseColumn) ties (high.map reverseColumn) (-threshold) residual).map reverseSector

theorem reverse_column_mass (xs : List Column) : highMass (xs.map reverseColumn) = highMass xs := by
  simp only [highMass, List.map_map]
  rfl

theorem reverse_sector_involution (x : Sector) : reverseSector (reverseSector x) = x := by
  cases x
  simp [reverseSector]

theorem reverse_list_involution (xs : List Sector) :
    (xs.map reverseSector).map reverseSector = xs := by
  induction xs with
  | nil => rfl
  | cons x xs ih =>
    simp only [List.map_cons, reverse_sector_involution, ih]

theorem reversed_above (xs : List Column) (threshold : Int)
    (below : ∀ x ∈ xs, x.coefficient < threshold) :
    ∀ x ∈ xs.map reverseColumn, -threshold < x.coefficient := by
  intro x member
  obtain ⟨y, present, rfl⟩ := List.mem_map.mp member
  have h := below y present
  simp only [reverseColumn]
  omega

theorem reversed_below (xs : List Column) (threshold : Int)
    (above : ∀ x ∈ xs, threshold < x.coefficient) :
    ∀ x ∈ xs.map reverseColumn, x.coefficient < -threshold := by
  intro x member
  obtain ⟨y, present, rfl⟩ := List.mem_map.mp member
  have h := above y present
  simp only [reverseColumn]
  omega

/-- Every positive mass in a declared minimum cutoff segment has an explicit
allocation accepted by the negated-coefficient threshold checker. -/
theorem checked_minimum_segment_witness (low : List Column) (ties : List Nat) (high : List Column)
    (threshold : Int) (residual : Nat)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass low + residual) :
    check ((minimumSegment low ties high threshold residual).map reverseSector)
      (highMass low + residual : Nat) (-threshold) = true := by
  unfold minimumSegment
  rw [reverse_list_involution]
  have witness := checked_segment_witness (low.map reverseColumn) ties (high.map reverseColumn)
    (-threshold) residual (reversed_above low threshold below) (reversed_below high threshold above)
    fit (by rw [reverse_column_mass]; exact positive)
  rw [reverse_column_mass] at witness
  exact witness

def lowPremium (low : List Column) (threshold : Int) : Int :=
  (low.map fun x => (x.capacity : Int) * (x.coefficient - threshold)).sum

theorem reversed_premium (low : List Column) (threshold : Int) :
    highPremium (low.map reverseColumn) (-threshold) = -lowPremium low threshold := by
  induction low with
  | nil => simp [highPremium, lowPremium]
  | cons x xs ih =>
    simp only [highPremium, lowPremium, List.map_cons, List.sum_cons, List.map_map,
      reverseColumn] at *
    have negDifference : -x.coefficient - -threshold = -(x.coefficient - threshold) := by omega
    rw [negDifference, Int.mul_neg, ih]
    omega

/-- The minimum segment has an explicit affine score on the declared range. -/
theorem checked_minimum_segment_formula (low : List Column) (ties : List Nat) (high : List Column)
    (threshold : Int) (residual : Nat)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass low + residual) :
    score (minimumSegment low ties high threshold residual) =
      threshold * ((highMass low + residual : Nat) : Int) + lowPremium low threshold := by
  have formula := checked_segment_formula (low.map reverseColumn) ties (high.map reverseColumn)
    (-threshold) residual (reversed_above low threshold below) (reversed_below high threshold above)
    fit (by rw [reverse_column_mass]; exact positive)
  rw [reverse_column_mass, reversed_premium] at formula
  unfold minimumSegment
  rw [reversed_score, formula]
  simp only [Int.neg_mul]
  omega

end Pollenomics.AngularMassMinimumSegment
