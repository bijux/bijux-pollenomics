import Pollenomics.Statistics.AngularGroupedOptimum
open Pollenomics.AngularMask Pollenomics.AngularPartition Pollenomics.AngularGroupedOptimum
example (groups : List SectorPartition) (mass : Nat) (threshold : Int)
    (valid : ∀ group ∈ groups, ValidPartition group)
    (selectedMass : parentMass groups = mass)
    (accepted : check ((groups.map parentSector).map reverseSector) mass threshold = true) :
    ∃ plans, ChildPlans groups plans ∧ planMass plans = mass ∧
      ∀ other, ChildPlans groups other → planMass other = mass →
        planScore groups plans ≤ planScore groups other :=
  checked_minimum_child_witness groups mass threshold valid selectedMass accepted
#print axioms Pollenomics.AngularGroupedOptimum.checked_minimum_child_witness

def groupedMinimumExample : List SectorPartition := [
  { capacity := 3, coefficient := 2, children := [1, 2], selected := 2 },
  { capacity := 2, coefficient := -1, children := [1, 1], selected := 2 }]

example : ∃ plans, ChildPlans groupedMinimumExample plans ∧ planMass plans = 4 ∧
    ∀ other, ChildPlans groupedMinimumExample other → planMass other = 4 →
      planScore groupedMinimumExample plans ≤ planScore groupedMinimumExample other := by
  apply checked_minimum_child_witness groupedMinimumExample 4 (-2)
  · intro group member
    simp [groupedMinimumExample] at member
    rcases member with same | same <;> subst group <;> simp [ValidPartition]
  · decide
  · decide
