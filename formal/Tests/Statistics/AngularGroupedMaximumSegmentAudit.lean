import Pollenomics.Statistics.AngularGroupedSegment
open Pollenomics.AngularPartition Pollenomics.AngularMassSegment Pollenomics.AngularGroupedSegment
example (high : List SectorPartition) (cutoff : SectorPartition) (low : List SectorPartition)
    (residual : Nat) (above : ∀ group ∈ high, cutoff.coefficient < group.coefficient)
    (below : ∀ group ∈ low, group.coefficient < cutoff.coefficient)
    (conserved : ∀ group ∈ high ++ cutoff :: low, group.children.sum = group.capacity)
    (fit : residual ≤ cutoff.capacity) (positive : 0 < highMass (high.map column) + residual) :
    ∃ plans, ChildPlans (cutoffGroups high cutoff low residual) plans ∧
      planMass plans = highMass (high.map column) + residual ∧
      ∀ other, ChildPlans (cutoffGroups high cutoff low residual) other →
        planMass other = highMass (high.map column) + residual →
        planScore (cutoffGroups high cutoff low residual) other ≤
          planScore (cutoffGroups high cutoff low residual) plans :=
  maximum_child_segment high cutoff low residual above below conserved fit positive
#print axioms Pollenomics.AngularGroupedSegment.maximum_child_segment

def highExample : SectorPartition :=
  {capacity := 3, coefficient := 2, children := [1, 2], selected := 0}
def cutoffExample : SectorPartition :=
  {capacity := 2, coefficient := -1, children := [1, 1], selected := 0}

example : ∃ plans, ChildPlans (cutoffGroups [highExample] cutoffExample [] 1) plans ∧
    planMass plans = highMass ([highExample].map column) + 1 ∧
    ∀ other, ChildPlans (cutoffGroups [highExample] cutoffExample [] 1) other →
      planMass other = highMass ([highExample].map column) + 1 →
      planScore (cutoffGroups [highExample] cutoffExample [] 1) other ≤
        planScore (cutoffGroups [highExample] cutoffExample [] 1) plans := by
  apply maximum_child_segment [highExample] cutoffExample [] 1
  · simp [highExample, cutoffExample]
  · simp
  · intro group member
    simp at member
    rcases member with same | same <;> subst group <;> decide
  · decide
  · decide
