import Pollenomics.Statistics.AngularGroupedSegment
open Pollenomics.AngularPartition Pollenomics.AngularMassSegment Pollenomics.AngularGroupedSegment
example (low : List SectorPartition) (cutoff : SectorPartition) (high : List SectorPartition)
    (residual : Nat) (below : ∀ group ∈ low, group.coefficient < cutoff.coefficient)
    (above : ∀ group ∈ high, cutoff.coefficient < group.coefficient)
    (conserved : ∀ group ∈ low ++ cutoff :: high, group.children.sum = group.capacity)
    (fit : residual ≤ cutoff.capacity) (positive : 0 < highMass (low.map column) + residual) :
    ∃ plans, ChildPlans (cutoffGroups low cutoff high residual) plans ∧
      planMass plans = highMass (low.map column) + residual ∧
      ∀ other, ChildPlans (cutoffGroups low cutoff high residual) other →
        planMass other = highMass (low.map column) + residual →
        planScore (cutoffGroups low cutoff high residual) plans ≤
          planScore (cutoffGroups low cutoff high residual) other :=
  minimum_child_segment low cutoff high residual below above conserved fit positive
#print axioms Pollenomics.AngularGroupedSegment.minimum_child_segment

def lowExample : SectorPartition :=
  {capacity := 2, coefficient := -1, children := [1, 1], selected := 0}
def cutoffExample : SectorPartition :=
  {capacity := 3, coefficient := 2, children := [1, 2], selected := 0}

example : ∃ plans, ChildPlans (cutoffGroups [lowExample] cutoffExample [] 1) plans ∧
    planMass plans = highMass ([lowExample].map column) + 1 ∧
    ∀ other, ChildPlans (cutoffGroups [lowExample] cutoffExample [] 1) other →
      planMass other = highMass ([lowExample].map column) + 1 →
      planScore (cutoffGroups [lowExample] cutoffExample [] 1) plans ≤
        planScore (cutoffGroups [lowExample] cutoffExample [] 1) other := by
  apply minimum_child_segment [lowExample] cutoffExample [] 1
  · simp [lowExample, cutoffExample]
  · simp
  · intro group member
    simp at member
    rcases member with same | same <;> subst group <;> decide
  · decide
  · decide
