import Pollenomics.Statistics.AngularGroupedOptimum
open Pollenomics.AngularMask Pollenomics.AngularPartition Pollenomics.AngularGroupedOptimum
example (groups : List SectorPartition) (mass : Nat) (threshold : Int)
    (valid : ∀ group ∈ groups, ValidPartition group)
    (selectedMass : parentMass groups = mass)
    (accepted : check (groups.map parentSector) mass threshold = true) :
    ∃ plans, ChildPlans groups plans ∧ planMass plans = mass ∧
      ∀ other, ChildPlans groups other → planMass other = mass →
        planScore groups other ≤ planScore groups plans :=
  checked_maximum_child_witness groups mass threshold valid selectedMass accepted
#print axioms Pollenomics.AngularGroupedOptimum.checked_maximum_child_witness

def groupedExample : List SectorPartition := [
  { capacity := 3, coefficient := 2, children := [1, 2], selected := 3 },
  { capacity := 2, coefficient := -1, children := [1, 1], selected := 1 }]

example : ∃ plans, ChildPlans groupedExample plans ∧ planMass plans = 4 ∧
    ∀ other, ChildPlans groupedExample other → planMass other = 4 →
      planScore groupedExample other ≤ planScore groupedExample plans := by
  apply checked_maximum_child_witness groupedExample 4 (-1)
  · intro group member
    simp [groupedExample] at member
    rcases member with same | same <;> subst group <;> simp [ValidPartition]
  · decide
  · decide

example : ¬ ValidPartition {capacity := 3, coefficient := 2, children := [1, 1], selected := 2} := by simp [ValidPartition]
