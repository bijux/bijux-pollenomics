import Pollenomics.Statistics.AngularGroupedSegment

namespace Pollenomics.AngularGroupedCoverage
open Pollenomics.AngularPartition Pollenomics.AngularMassSegment Pollenomics.AngularGroupedSegment

def groupMass (groups : List SectorPartition) : Nat := highMass (groups.map column)

/-- A positive feasible mass has a cutoff in the supplied group axis. -/
theorem group_interval (groups : List SectorPartition) (mass : Nat)
    (nonempty : groups ≠ []) (feasible : mass ≤ groupMass groups) :
    ∃ left cutoff right, groups = left ++ cutoff :: right ∧
      groupMass left ≤ mass ∧ mass ≤ groupMass left + cutoff.capacity := by
  induction groups generalizing mass with
  | nil => contradiction
  | cons group rest ih =>
    by_cases within : mass ≤ group.capacity
    · exact ⟨[], group, rest, by simp, by simp [groupMass, highMass], by simpa [groupMass, highMass] using within⟩
    · have hmass : group.capacity < mass := by omega
      have remaining : mass - group.capacity ≤ groupMass rest := by
        simp only [groupMass, highMass, List.map_cons, List.map_map, List.sum_cons, column] at feasible ⊢
        omega
      have restNonempty : rest ≠ [] := by
        intro empty
        subst rest
        simp [groupMass, highMass, column] at feasible
        omega
      obtain ⟨left, cutoff, right, split, lower, upper⟩ :=
        ih (mass - group.capacity) restNonempty remaining
      refine ⟨group :: left, cutoff, right, ?_, ?_, ?_⟩
      · simp only [List.cons_append]; rw [split]
      · simp only [groupMass, highMass, List.map_cons, List.map_map, List.sum_cons, column] at *; omega
      · simp only [groupMass, highMass, List.map_cons, List.map_map, List.sum_cons, column] at *; omega

/-- Every positive feasible mass of strictly descending groups has an attained
maximum on the supplied child axis, provided each group conserves capacity. -/
theorem maximum_child_coverage (groups : List SectorPartition) (mass : Nat)
    (feasible : mass ≤ groupMass groups) (positive : 0 < mass)
    (conserved : ∀ group ∈ groups, group.children.sum = group.capacity)
    (ordered : ∀ left cutoff right, groups = left ++ cutoff :: right →
      (∀ group ∈ left, cutoff.coefficient < group.coefficient) ∧
      (∀ group ∈ right, group.coefficient < cutoff.coefficient)) :
    ∃ left cutoff right residual plans,
      groups = left ++ cutoff :: right ∧ mass = groupMass left + residual ∧
      ChildPlans (cutoffGroups left cutoff right residual) plans ∧ planMass plans = mass ∧
      ∀ other, ChildPlans (cutoffGroups left cutoff right residual) other →
        planMass other = mass →
        planScore (cutoffGroups left cutoff right residual) other ≤
          planScore (cutoffGroups left cutoff right residual) plans := by
  have nonempty : groups ≠ [] := by
    intro empty
    subst groups
    simp [groupMass, highMass] at feasible
    omega
  obtain ⟨left, cutoff, right, split, lower, upper⟩ := group_interval groups mass nonempty feasible
  have h := ordered left cutoff right split
  have fit : mass - groupMass left ≤ cutoff.capacity := by omega
  have massEq : groupMass left + (mass - groupMass left) = mass := by omega
  have conservation : ∀ group ∈ left ++ cutoff :: right, group.children.sum = group.capacity := by
    rw [← split]
    exact conserved
  have witness := maximum_child_segment left cutoff right (mass - groupMass left)
    h.1 h.2 conservation fit (by change 0 < groupMass left + (mass - groupMass left); omega)
  obtain ⟨plans, valid, selected, optimum⟩ := witness
  refine ⟨left, cutoff, right, mass - groupMass left, plans, split, massEq.symm, valid, ?_, ?_⟩
  · change planMass plans = groupMass left + (mass - groupMass left) at selected
    omega
  · intro other otherValid otherMass
    apply optimum other otherValid
    change planMass other = groupMass left + (mass - groupMass left)
    omega

/-- Every positive feasible mass of strictly ascending groups has an attained
minimum on the supplied child axis, provided each group conserves capacity. -/
theorem minimum_child_coverage (groups : List SectorPartition) (mass : Nat)
    (feasible : mass ≤ groupMass groups) (positive : 0 < mass)
    (conserved : ∀ group ∈ groups, group.children.sum = group.capacity)
    (ordered : ∀ left cutoff right, groups = left ++ cutoff :: right →
      (∀ group ∈ left, group.coefficient < cutoff.coefficient) ∧
      (∀ group ∈ right, cutoff.coefficient < group.coefficient)) :
    ∃ left cutoff right residual plans,
      groups = left ++ cutoff :: right ∧ mass = groupMass left + residual ∧
      ChildPlans (cutoffGroups left cutoff right residual) plans ∧ planMass plans = mass ∧
      ∀ other, ChildPlans (cutoffGroups left cutoff right residual) other →
        planMass other = mass →
        planScore (cutoffGroups left cutoff right residual) plans ≤
          planScore (cutoffGroups left cutoff right residual) other := by
  have nonempty : groups ≠ [] := by
    intro empty
    subst groups
    simp [groupMass, highMass] at feasible
    omega
  obtain ⟨left, cutoff, right, split, lower, upper⟩ := group_interval groups mass nonempty feasible
  have h := ordered left cutoff right split
  have fit : mass - groupMass left ≤ cutoff.capacity := by omega
  have massEq : groupMass left + (mass - groupMass left) = mass := by omega
  have conservation : ∀ group ∈ left ++ cutoff :: right, group.children.sum = group.capacity := by
    rw [← split]
    exact conserved
  have witness := minimum_child_segment left cutoff right (mass - groupMass left)
    h.1 h.2 conservation fit (by change 0 < groupMass left + (mass - groupMass left); omega)
  obtain ⟨plans, valid, selected, optimum⟩ := witness
  refine ⟨left, cutoff, right, mass - groupMass left, plans, split, massEq.symm, valid, ?_, ?_⟩
  · change planMass plans = groupMass left + (mass - groupMass left) at selected
    omega
  · intro other otherValid otherMass
    apply optimum other otherValid
    change planMass other = groupMass left + (mass - groupMass left)
    omega

end Pollenomics.AngularGroupedCoverage
