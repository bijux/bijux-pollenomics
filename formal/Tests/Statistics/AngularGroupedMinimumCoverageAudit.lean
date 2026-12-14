import Pollenomics.Statistics.AngularGroupedCoverage
open Pollenomics.AngularPartition Pollenomics.AngularGroupedSegment Pollenomics.AngularGroupedCoverage
example (groups : List SectorPartition) (mass : Nat)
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
          planScore (cutoffGroups left cutoff right residual) other :=
  minimum_child_coverage groups mass feasible positive conserved ordered
#print axioms Pollenomics.AngularGroupedCoverage.minimum_child_coverage

def ascendingExample : List SectorPartition := [
  {capacity := 2, coefficient := -1, children := [1, 1], selected := 0},
  {capacity := 3, coefficient := 2, children := [1, 2], selected := 0}]

example : ∃ left cutoff right, ascendingExample = left ++ cutoff :: right ∧
    groupMass left ≤ 5 ∧ 5 ≤ groupMass left + cutoff.capacity := by
  apply group_interval ascendingExample 5
  · simp [ascendingExample]
  · decide
