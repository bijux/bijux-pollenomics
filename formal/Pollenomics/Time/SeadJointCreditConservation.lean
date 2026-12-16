import Pollenomics.Time.SeadJointCredit

namespace Pollenomics.SeadJointCreditConservation

open Pollenomics.SeadCoverageCredit
open Pollenomics.SeadCoverageBounds

theorem allocation_swap (roster : List Nat) (weights : List (Nat → Nat)) :
    (roster.map (fun id => allocationTotal id weights)).sum =
      (weights.map (fun weight => (roster.map weight).sum)).sum := by
  induction weights with
  | nil =>
    induction roster with
    | nil => rfl
    | cons head tail ih => simpa [allocationTotal] using ih
  | cons weight rest ih =>
    have step : ∀ id, allocationTotal id (weight :: rest) =
        weight id + allocationTotal id rest := by
      intro id
      simp [allocationTotal]
    simp only [List.map_cons, List.sum_cons, step, sum_map_add, ih]

theorem allocation_conserves (roster : List Nat) (rows : List (List Nat))
    (weights : List (Nat → Nat)) (denom : Nat)
    (valid : assignmentsValid roster denom rows weights) :
    (roster.map (fun id => allocationTotal id weights)).sum = rows.length * denom := by
  rw [allocation_swap]
  induction rows generalizing weights with
  | nil =>
    cases weights with
    | nil => simp
    | cons _ _ => exact False.elim valid
  | cons supporters rest ih =>
    cases weights with
    | nil => exact False.elim valid
    | cons weight weights =>
      simp only [assignmentsValid] at valid
      simp only [List.map_cons, List.sum_cons, List.length_cons, Nat.succ_mul]
      rw [valid.2.1, ih weights valid.2.2]
      omega

/-- Mismatched complete totals cannot come from one conserved allocation. -/
def impossibleCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (equalCredit totals : List Nat) : Bool :=
  sourceCreditCheck roster phases denom equalCredit &&
  decide (totals.length = roster.length) &&
  decide (totals.sum ≠ (supportRows roster phases).length * denom)

theorem impossibleCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (equalCredit totals : List Nat)
    (accepted : impossibleCheck roster phases denom equalCredit totals = true) :
    sourceCreditCheck roster phases denom equalCredit = true ∧
    ∀ weights, assignmentsValid (roster.map (fun c => c.1)) denom (supportRows roster phases) weights →
      (roster.map (fun c => allocationTotal c.1 weights)) ≠ totals := by
  simp only [impossibleCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  refine ⟨accepted.1.1, ?_⟩
  intro weights valid same
  have conservation := allocation_conserves (roster.map (fun c => c.1)) (supportRows roster phases) weights denom valid
  simp only [List.map_map, Function.comp_def] at conservation
  rw [same] at conservation
  exact accepted.2 conservation

end Pollenomics.SeadJointCreditConservation
