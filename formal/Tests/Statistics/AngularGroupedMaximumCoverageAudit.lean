import Pollenomics.Statistics.AngularGroupedCoverage
open Pollenomics.AngularPartition Pollenomics.AngularGroupedSegment Pollenomics.AngularGroupedCoverage
example (groups : List SectorPartition) (mass : Nat)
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
          planScore (cutoffGroups left cutoff right residual) plans :=
  maximum_child_coverage groups mass feasible positive conserved ordered
#print axioms Pollenomics.AngularGroupedCoverage.maximum_child_coverage

def descendingExample : List SectorPartition := [
  {capacity := 3, coefficient := 2, children := [1, 2], selected := 0},
  {capacity := 2, coefficient := -1, children := [1, 1], selected := 0}]

example : ∃ left cutoff right, descendingExample = left ++ cutoff :: right ∧
    groupMass left ≤ 4 ∧ 4 ≤ groupMass left + cutoff.capacity := by
  apply group_interval descendingExample 4
  · simp [descendingExample]
  · decide
