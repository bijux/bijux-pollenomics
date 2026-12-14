import Pollenomics.Statistics.AngularMassMinimumSegment
import Pollenomics.Statistics.AngularGroupedOptimum

namespace Pollenomics.AngularGroupedSegment
open Pollenomics.AngularMask Pollenomics.AngularPartition Pollenomics.AngularMassSegment
open Pollenomics.AngularGroupedOptimum

def column (group : SectorPartition) : Column :=
  { capacity := group.capacity, coefficient := group.coefficient }

def filled (group : SectorPartition) : SectorPartition := { group with selected := group.capacity }
def empty (group : SectorPartition) : SectorPartition := { group with selected := 0 }
def selectCutoff (group : SectorPartition) (mass : Nat) : SectorPartition := { group with selected := mass }

def cutoffGroups (high : List SectorPartition) (cutoff : SectorPartition)
    (low : List SectorPartition) (residual : Nat) : List SectorPartition :=
  high.map filled ++ [selectCutoff cutoff residual] ++ low.map empty

theorem filled_axis (groups : List SectorPartition) :
    (groups.map filled).map parentSector = (groups.map column).map highSector := by
  induction groups with
  | nil => rfl
  | cons group groups ih => simp only [List.map_cons, ih, filled, parentSector, column, highSector]

theorem empty_axis (groups : List SectorPartition) :
    (groups.map empty).map parentSector = (groups.map column).map lowSector := by
  induction groups with
  | nil => rfl
  | cons group groups ih => simp only [List.map_cons, ih, empty, parentSector, column, lowSector, Int.natCast_zero]

theorem maximum_axis (high : List SectorPartition) (cutoff : SectorPartition)
    (low : List SectorPartition) (residual : Nat) (fit : residual ≤ cutoff.capacity) :
    (cutoffGroups high cutoff low residual).map parentSector =
      segment (high.map column) [cutoff.capacity] (low.map column) cutoff.coefficient residual := by
  simp only [cutoffGroups, segment, List.map_append, filled_axis, empty_axis,
    List.map_cons, List.map_nil, selectCutoff, parentSector, tieSectors, allocate]
  rw [Nat.min_eq_right fit]

theorem cutoff_valid (high : List SectorPartition) (cutoff : SectorPartition)
    (low : List SectorPartition) (residual : Nat) (fit : residual ≤ cutoff.capacity)
    (conserved : ∀ group ∈ high ++ cutoff :: low, group.children.sum = group.capacity) :
    ∀ group ∈ cutoffGroups high cutoff low residual, ValidPartition group := by
  intro group member
  simp only [cutoffGroups, List.mem_append, List.mem_map, List.mem_cons, List.not_mem_nil,
    or_false] at member
  rcases member with (⟨item, present, rfl⟩ | same) | ⟨item, present, rfl⟩
  · have h := conserved item (by simp [present])
    exact ⟨h, Nat.le_refl _⟩
  · subst group
    exact ⟨conserved cutoff (by simp), fit⟩
  · have h := conserved item (by simp [present])
    exact ⟨h, Nat.zero_le _⟩

theorem cutoff_mass (high : List SectorPartition) (cutoff : SectorPartition)
    (low : List SectorPartition) (residual : Nat) :
    parentMass (cutoffGroups high cutoff low residual) = highMass (high.map column) + residual := by
  induction high with
  | nil =>
    induction low with
    | nil => simp [parentMass, cutoffGroups, selectCutoff, highMass]
    | cons item rest ih =>
      simp only [parentMass, cutoffGroups, List.map_nil, List.nil_append, List.cons_append,
        List.map_cons, List.sum_cons, selectCutoff, empty, Nat.zero_add, highMass] at ih ⊢
      exact ih
  | cons item rest ih =>
    simp only [parentMass, cutoffGroups, List.map_cons, List.cons_append, List.sum_cons,
      filled, highMass, List.map_map, column] at ih ⊢
    omega

/-- A declared maximum cutoff segment expands to an attained child optimum. -/
theorem maximum_child_segment (high : List SectorPartition) (cutoff : SectorPartition)
    (low : List SectorPartition) (residual : Nat)
    (above : ∀ group ∈ high, cutoff.coefficient < group.coefficient)
    (below : ∀ group ∈ low, group.coefficient < cutoff.coefficient)
    (conserved : ∀ group ∈ high ++ cutoff :: low, group.children.sum = group.capacity)
    (fit : residual ≤ cutoff.capacity)
    (positive : 0 < highMass (high.map column) + residual) :
    ∃ plans, ChildPlans (cutoffGroups high cutoff low residual) plans ∧
      planMass plans = highMass (high.map column) + residual ∧
      ∀ other, ChildPlans (cutoffGroups high cutoff low residual) other →
        planMass other = highMass (high.map column) + residual →
        planScore (cutoffGroups high cutoff low residual) other ≤
          planScore (cutoffGroups high cutoff low residual) plans := by
  have aboveColumns : ∀ x ∈ high.map column, cutoff.coefficient < x.coefficient := by
    intro x member
    obtain ⟨item, present, rfl⟩ := List.mem_map.mp member
    exact above item present
  have belowColumns : ∀ x ∈ low.map column, x.coefficient < cutoff.coefficient := by
    intro x member
    obtain ⟨item, present, rfl⟩ := List.mem_map.mp member
    exact below item present
  have witness := checked_segment_witness (high.map column) [cutoff.capacity] (low.map column)
    cutoff.coefficient residual aboveColumns belowColumns (by simpa using fit) positive
  have accepted : check ((cutoffGroups high cutoff low residual).map parentSector)
      (highMass (high.map column) + residual : Nat) cutoff.coefficient = true := by
    rw [maximum_axis high cutoff low residual fit]
    exact witness
  exact checked_maximum_child_witness (cutoffGroups high cutoff low residual)
    (highMass (high.map column) + residual) cutoff.coefficient
    (cutoff_valid high cutoff low residual fit conserved)
    (cutoff_mass high cutoff low residual) accepted

theorem minimum_axis (low : List SectorPartition) (cutoff : SectorPartition)
    (high : List SectorPartition) (residual : Nat) (fit : residual ≤ cutoff.capacity) :
    (cutoffGroups low cutoff high residual).map parentSector =
      Pollenomics.AngularMassMinimumSegment.minimumSegment (low.map column) [cutoff.capacity]
        (high.map column) cutoff.coefficient residual := by
  rw [maximum_axis low cutoff high residual fit]
  unfold Pollenomics.AngularMassMinimumSegment.minimumSegment
  simp [segment, List.map_append, List.map_map, Function.comp_def, Pollenomics.AngularMassMinimumSegment.reverseColumn,
    highSector, lowSector, reverseSector, tieSectors, allocate, Nat.min_eq_right fit]

/-- A declared minimum cutoff segment expands to an attained child optimum. -/
theorem minimum_child_segment (low : List SectorPartition) (cutoff : SectorPartition)
    (high : List SectorPartition) (residual : Nat)
    (below : ∀ group ∈ low, group.coefficient < cutoff.coefficient)
    (above : ∀ group ∈ high, cutoff.coefficient < group.coefficient)
    (conserved : ∀ group ∈ low ++ cutoff :: high, group.children.sum = group.capacity)
    (fit : residual ≤ cutoff.capacity)
    (positive : 0 < highMass (low.map column) + residual) :
    ∃ plans, ChildPlans (cutoffGroups low cutoff high residual) plans ∧
      planMass plans = highMass (low.map column) + residual ∧
      ∀ other, ChildPlans (cutoffGroups low cutoff high residual) other →
        planMass other = highMass (low.map column) + residual →
        planScore (cutoffGroups low cutoff high residual) plans ≤
          planScore (cutoffGroups low cutoff high residual) other := by
  have belowColumns : ∀ x ∈ low.map column, x.coefficient < cutoff.coefficient := by
    intro x member
    obtain ⟨item, present, rfl⟩ := List.mem_map.mp member
    exact below item present
  have aboveColumns : ∀ x ∈ high.map column, cutoff.coefficient < x.coefficient := by
    intro x member
    obtain ⟨item, present, rfl⟩ := List.mem_map.mp member
    exact above item present
  have witness := Pollenomics.AngularMassMinimumSegment.checked_minimum_segment_witness
    (low.map column) [cutoff.capacity] (high.map column) cutoff.coefficient residual
    belowColumns aboveColumns (by simpa using fit) positive
  have accepted : check (((cutoffGroups low cutoff high residual).map parentSector).map reverseSector)
      (highMass (low.map column) + residual : Nat) (-cutoff.coefficient) = true := by
    rw [minimum_axis low cutoff high residual fit]
    exact witness
  exact checked_minimum_child_witness (cutoffGroups low cutoff high residual)
    (highMass (low.map column) + residual) (-cutoff.coefficient)
    (cutoff_valid low cutoff high residual fit conserved)
    (cutoff_mass low cutoff high residual) accepted

end Pollenomics.AngularGroupedSegment
