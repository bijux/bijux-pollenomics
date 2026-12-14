import Pollenomics.Statistics.AngularPartition
import Pollenomics.Statistics.AngularMassAffine

namespace Pollenomics.AngularMassSegment

open Pollenomics.AngularMask Pollenomics.AngularPartition

structure Column where
  capacity : Nat
  coefficient : Int

def highSector (x : Column) : Sector :=
  { capacity := x.capacity, coefficient := x.coefficient, selected := x.capacity }

def lowSector (x : Column) : Sector :=
  { capacity := x.capacity, coefficient := x.coefficient, selected := 0 }

def tieSectors (threshold : Int) : List Nat → List Nat → List Sector
  | cap :: caps, selected :: rest =>
    { capacity := cap, coefficient := threshold, selected := selected } :: tieSectors threshold caps rest
  | _, _ => []

def highMass (high : List Column) : Nat := (high.map Column.capacity).sum

theorem high_valid (high : List Column) (threshold : Int)
    (above : ∀ x ∈ high, threshold < x.coefficient) :
    ∀ x ∈ high.map highSector, 0 ≤ x.selected ∧ x.selected ≤ x.capacity ∧
      (threshold < x.coefficient → x.selected = x.capacity) ∧
      (x.coefficient < threshold → x.selected = 0) := by
  intro x member
  obtain ⟨y, present, rfl⟩ := List.mem_map.mp member
  have h := above y present
  simp only [highSector]
  exact ⟨Int.natCast_nonneg _, Int.le_refl _, by intro _; trivial, by intro impossible; omega⟩

theorem low_valid (low : List Column) (threshold : Int)
    (below : ∀ x ∈ low, x.coefficient < threshold) :
    ∀ x ∈ low.map lowSector, 0 ≤ x.selected ∧ x.selected ≤ x.capacity ∧
      (threshold < x.coefficient → x.selected = x.capacity) ∧
      (x.coefficient < threshold → x.selected = 0) := by
  intro x member
  obtain ⟨y, present, rfl⟩ := List.mem_map.mp member
  have h := below y present
  simp only [lowSector]
  exact ⟨Int.le_refl _, Int.natCast_nonneg _, by intro impossible; omega, by intro _; trivial⟩

theorem tie_valid (caps selected : List Nat) (threshold : Int)
    (valid : Bounded caps selected) :
    ∀ x ∈ tieSectors threshold caps selected, 0 ≤ x.selected ∧ x.selected ≤ x.capacity ∧
      (threshold < x.coefficient → x.selected = x.capacity) ∧
      (x.coefficient < threshold → x.selected = 0) := by
  induction valid with
  | nil => simp [tieSectors]
  | @cons cap amount caps amounts h rest ih =>
    intro x member
    simp only [tieSectors, List.mem_cons] at member
    rcases member with same | tail
    · subst x
      simp only
      exact ⟨Int.natCast_nonneg _, Int.ofNat_le.mpr h, by intro impossible; omega,
        by intro impossible; omega⟩
    · exact ih x tail

theorem high_selected_mass (high : List Column) :
    ((high.map highSector).map Sector.selected).sum = (highMass high : Int) := by
  induction high with
  | nil => simp [highMass]
  | cons x xs ih =>
    simp only [highMass, List.map_cons, List.sum_cons, List.map_map, highSector,
      Int.natCast_add] at *
    rw [ih]

theorem low_selected_mass (low : List Column) :
    ((low.map lowSector).map Sector.selected).sum = 0 := by
  induction low with
  | nil => simp
  | cons x xs ih =>
    simp only [List.map_cons, List.sum_cons, List.map_map, lowSector] at *
    simpa using ih

theorem tie_selected_mass (caps selected : List Nat) (threshold : Int)
    (valid : Bounded caps selected) :
    ((tieSectors threshold caps selected).map Sector.selected).sum = (selected.sum : Int) := by
  induction valid with
  | nil => simp [tieSectors]
  | @cons cap amount caps amounts h rest ih =>
    simp only [tieSectors, List.map_cons, List.sum_cons, Int.natCast_add] at *
    rw [ih]

theorem int_sum_append (left right : List Int) : (left ++ right).sum = left.sum + right.sum := by
  induction left with
  | nil => simp
  | cons x xs ih => simp only [List.cons_append, List.sum_cons, ih, Int.add_assoc]

def segment (high : List Column) (ties : List Nat) (low : List Column)
    (threshold : Int) (residual : Nat) : List Sector :=
  high.map highSector ++ tieSectors threshold ties (allocate ties residual) ++ low.map lowSector

/-- Every positive mass in a declared cutoff segment has an explicit checked
allocation; ties divide the residual without changing the coefficient. -/
theorem checked_segment_witness (high : List Column) (ties : List Nat) (low : List Column)
    (threshold : Int) (residual : Nat)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass high + residual) :
    check (segment high ties low threshold residual) (highMass high + residual : Nat) threshold = true := by
  apply decide_eq_true
  unfold certificate
  constructor
  · exact Int.ofNat_lt.mpr positive
  constructor
  · have allocated := allocate_sum ties residual fit
    have valid := allocate_bounded ties residual
    have tieMass := tie_selected_mass ties (allocate ties residual) threshold valid
    simp only [segment, List.map_append, int_sum_append]
    rw [high_selected_mass, tieMass, allocated, low_selected_mass]
    simp only [Int.add_zero, Int.natCast_add]
  · intro x member
    simp only [segment, List.mem_append] at member
    rcases member with (fromHigh | fromTie) | fromLow
    · exact high_valid high threshold above x fromHigh
    · exact tie_valid ties (allocate ties residual) threshold (allocate_bounded ties residual) x fromTie
    · exact low_valid low threshold below x fromLow

def highPremium (high : List Column) (threshold : Int) : Int :=
  (high.map fun x => (x.capacity : Int) * (x.coefficient - threshold)).sum

theorem high_premium (high : List Column) (threshold : Int)
    (above : ∀ x ∈ high, threshold < x.coefficient) :
    Pollenomics.AngularMassAffine.premium (high.map highSector) threshold = highPremium high threshold := by
  induction high with
  | nil => simp [Pollenomics.AngularMassAffine.premium, highPremium]
  | cons x xs ih =>
    have h := above x (by simp)
    have tail := ih (by intro y hy; exact above y (by simp [hy]))
    simp only [Pollenomics.AngularMassAffine.premium, highPremium, List.map_cons,
      List.sum_cons, List.map_map, highSector] at *
    simp only [if_pos h]
    rw [tail]

theorem low_premium (low : List Column) (threshold : Int)
    (below : ∀ x ∈ low, x.coefficient < threshold) :
    Pollenomics.AngularMassAffine.premium (low.map lowSector) threshold = 0 := by
  induction low with
  | nil => simp [Pollenomics.AngularMassAffine.premium]
  | cons x xs ih =>
    have h := below x (by simp)
    have tail := ih (by intro y hy; exact below y (by simp [hy]))
    simp only [Pollenomics.AngularMassAffine.premium, List.map_cons, List.sum_cons,
      List.map_map, lowSector] at *
    have notAbove : ¬ threshold < x.coefficient := by omega
    simp only [if_neg notAbove, Int.zero_add]
    exact tail

theorem tie_premium (caps selected : List Nat) (threshold : Int)
    (valid : Bounded caps selected) :
    Pollenomics.AngularMassAffine.premium (tieSectors threshold caps selected) threshold = 0 := by
  induction valid with
  | nil => simp [Pollenomics.AngularMassAffine.premium, tieSectors]
  | @cons cap amount caps amounts h rest ih =>
    simp only [Pollenomics.AngularMassAffine.premium, tieSectors, List.map_cons,
      List.sum_cons] at *
    simp only [Int.lt_irrefl, if_false, Int.zero_add]
    exact ih

/-- The constructed optimum has the explicit affine score for every positive
mass in this declared cutoff segment. -/
theorem checked_segment_formula (high : List Column) (ties : List Nat) (low : List Column)
    (threshold : Int) (residual : Nat)
    (above : ∀ x ∈ high, threshold < x.coefficient)
    (below : ∀ x ∈ low, x.coefficient < threshold)
    (fit : residual ≤ ties.sum)
    (positive : 0 < highMass high + residual) :
    Pollenomics.AngularMassAffine.score (segment high ties low threshold residual) =
      threshold * ((highMass high + residual : Nat) : Int) + highPremium high threshold := by
  have accepted := checked_segment_witness high ties low threshold residual above below fit positive
  have affine := Pollenomics.AngularMassAffine.checked_score_affine
    (segment high ties low threshold residual) ((highMass high + residual : Nat) : Int) threshold accepted
  have premiumEq : Pollenomics.AngularMassAffine.premium (segment high ties low threshold residual) threshold =
      highPremium high threshold := by
    simp only [Pollenomics.AngularMassAffine.premium, segment, List.map_append, int_sum_append]
    have h := high_premium high threshold above
    have t := tie_premium ties (allocate ties residual) threshold (allocate_bounded ties residual)
    have l := low_premium low threshold below
    simp only [Pollenomics.AngularMassAffine.premium] at h t l
    rw [h, t, l]
    simp
  rw [premiumEq] at affine
  exact affine

end Pollenomics.AngularMassSegment
