import Pollenomics.Statistics.AngularPartition
namespace Pollenomics.AngularSectorRange
open Pollenomics.AngularPartition

/-- Inclusive bounds for one sector when the rest share the same coefficient. -/
def lowerSelection (otherCaps : List Nat) (mass : Nat) : Nat := mass - otherCaps.sum
def upperSelection (capacity mass : Nat) : Nat := min capacity mass

theorem selection_necessary (capacity : Nat) (otherCaps otherMasses : List Nat)
    (mass chosen : Nat) (chosenBound : chosen ≤ capacity)
    (othersBound : Bounded otherCaps otherMasses)
    (massEqual : chosen + otherMasses.sum = mass) :
    lowerSelection otherCaps mass ≤ chosen ∧ chosen ≤ upperSelection capacity mass := by
  have otherBound := bounded_sum otherCaps otherMasses othersBound
  unfold lowerSelection upperSelection
  constructor <;> omega

theorem selection_attainable (capacity : Nat) (otherCaps : List Nat)
    (mass chosen : Nat) (lower : lowerSelection otherCaps mass ≤ chosen)
    (upper : chosen ≤ upperSelection capacity mass) :
    ∃ otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass := by
  have fit : mass-chosen ≤ otherCaps.sum := by unfold lowerSelection at lower; omega
  have chosenCap : chosen ≤ capacity := by unfold upperSelection at upper; omega
  have chosenMass : chosen ≤ mass := by unfold upperSelection at upper; omega
  refine ⟨allocate otherCaps (mass-chosen), chosenCap, allocate_bounded otherCaps (mass-chosen), ?_⟩
  rw [allocate_sum otherCaps (mass-chosen) fit]
  omega

theorem attainable_iff_range (capacity : Nat) (otherCaps : List Nat) (mass chosen : Nat) :
    (∃ otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass) ↔
    lowerSelection otherCaps mass ≤ chosen ∧ chosen ≤ upperSelection capacity mass := by
  constructor
  · rintro ⟨otherMasses, chosenBound, othersBound, massEqual⟩
    exact selection_necessary capacity otherCaps otherMasses mass chosen chosenBound othersBound massEqual
  · rintro ⟨lower, upper⟩
    exact selection_attainable capacity otherCaps mass chosen lower upper

theorem endpoint_attainment (capacity : Nat) (otherCaps : List Nat) (mass : Nat)
    (fit : mass ≤ capacity + otherCaps.sum) :
    (∃ others, lowerSelection otherCaps mass ≤ capacity ∧ Bounded otherCaps others ∧
      lowerSelection otherCaps mass + others.sum = mass) ∧
    (∃ others, upperSelection capacity mass ≤ capacity ∧ Bounded otherCaps others ∧
      upperSelection capacity mass + others.sum = mass) := by
  have ordered : lowerSelection otherCaps mass ≤ upperSelection capacity mass := by
    unfold lowerSelection upperSelection
    omega
  constructor
  · exact selection_attainable capacity otherCaps mass (lowerSelection otherCaps mass) (by omega) ordered
  · exact selection_attainable capacity otherCaps mass (upperSelection capacity mass) ordered (by omega)

/-- Every value in the sector range has a bounded allocation with the same
score when the grouped sectors share one coefficient. -/
theorem range_witness_preserves_score (capacity : Nat) (otherCaps : List Nat)
    (mass chosen : Nat) (coefficient : Int)
    (lower : lowerSelection otherCaps mass ≤ chosen)
    (upper : chosen ≤ upperSelection capacity mass) :
    ∃ otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass ∧
      score coefficient (chosen::otherMasses) = (mass : Int)*coefficient := by
  obtain ⟨otherMasses, bound, valid, total⟩ :=
    selection_attainable capacity otherCaps mass chosen lower upper
  refine ⟨otherMasses, bound, valid, total, ?_⟩
  rw [score_aggregate]
  simp only [List.sum_cons, total]

/-- A group cannot realize more mass than the sum of its capacities. -/
theorem over_capacity_refused (capacity : Nat) (otherCaps : List Nat) (mass : Nat)
    (excess : capacity + otherCaps.sum < mass) :
    ¬ ∃ chosen otherMasses, chosen ≤ capacity ∧ Bounded otherCaps otherMasses ∧
      chosen + otherMasses.sum = mass := by
  rintro ⟨chosen, others, chosenBound, otherBound, total⟩
  have bounded := bounded_sum otherCaps others otherBound
  omega
end Pollenomics.AngularSectorRange
