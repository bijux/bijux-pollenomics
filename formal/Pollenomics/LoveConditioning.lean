import Lean

namespace Pollenomics

/-- Clamp a signed component to the nonnegative half-line. -/
def clampCover (value : Int) : Int := if 0 < value then value else 0

/-- Check ordered clipped numerators and their positive shared denominator. -/
def conditionedCheck (raw clipped : List Int) (total : Int) : Bool :=
  decide (clipped = raw.map clampCover ∧ total = clipped.sum ∧ 0 < total ∧
    ∀ value ∈ clipped, value ≤ total)

/-- Accepted vectors retain the source axis and close over a positive total. -/
theorem conditionedCheck_sound (raw clipped : List Int) (total : Int)
    (accepted : conditionedCheck raw clipped total = true) :
    clipped = raw.map clampCover ∧ total = clipped.sum ∧ 0 < total ∧
      (∀ value ∈ clipped, value ≤ total) ∧ clipped.length = raw.length := by
  change decide (clipped = raw.map clampCover ∧ total = clipped.sum ∧ 0 < total ∧
    ∀ value ∈ clipped, value ≤ total) = true at accepted
  obtain ⟨axis, sum, positive, bounds⟩ := of_decide_eq_true accepted
  refine ⟨axis, sum, positive, bounds, ?_⟩
  rw [axis]
  simp

/-- The clamp preserves exactly the strictly positive components. -/
theorem clampCover_support (value : Int) : 0 < clampCover value ↔ 0 < value := by
  by_cases positive : 0 < value
  · simp [clampCover, positive]
  · simp [clampCover, positive]

/-- Clamping an already-clamped component changes nothing. -/
theorem clampCover_idempotent (value : Int) : clampCover (clampCover value) = clampCover value := by
  unfold clampCover
  split <;> simp_all

/-- A list of clamped numerators is unchanged by another clamp. -/
theorem clampCover_list_idempotent : ∀ raw : List Int,
    (raw.map clampCover).map clampCover = raw.map clampCover
  | [] => rfl
  | head :: tail => by
      simp only [List.map_cons, clampCover_idempotent, clampCover_list_idempotent]

/-- Rechecking accepted numerators leaves their shared denominator unchanged. -/
theorem conditionedCheck_idempotent (raw clipped : List Int) (total : Int)
    (accepted : conditionedCheck raw clipped total = true) :
    conditionedCheck clipped clipped total = true := by
  change decide (clipped = raw.map clampCover ∧ total = clipped.sum ∧ 0 < total ∧
    ∀ value ∈ clipped, value ≤ total) = true at accepted
  obtain ⟨axis, sum, positive, bounds⟩ := of_decide_eq_true accepted
  have stable : clipped.map clampCover = clipped := by
    rw [axis]
    exact clampCover_list_idempotent raw
  unfold conditionedCheck
  exact decide_eq_true ⟨stable.symm, sum, positive, bounds⟩

end Pollenomics
