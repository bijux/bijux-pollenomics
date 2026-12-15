import Pollenomics.Time.SeadJointWithdrawal

namespace Pollenomics.JointWithdrawal
open Pollenomics.SeadClaimWithdrawal Pollenomics.SeadCoverageCredit

/-- Compute each represented year’s source supporters once. -/
def supportRows (roster : List (Nat × Nat × Nat)) (ticks : List Nat) : List (List Nat) :=
  ticks.map (supporterIds roster)

def rowLossCount (rows : List (List Nat)) (withdrawn : List Nat) : Nat :=
  (rows.filter (fun supporters => !supporters.isEmpty && !(survives supporters withdrawn))).length

theorem rowLossCount_eq (roster : List (Nat × Nat × Nat)) (ticks withdrawn : List Nat) :
    rowLossCount (supportRows roster ticks) withdrawn = lossCount roster ticks withdrawn := by
  induction ticks with
  | nil => rfl
  | cons tick rest ih =>
    simp only [supportRows, List.map_cons, rowLossCount, lossCount, lostYears, List.filter_cons]
    split <;> simp_all [rowLossCount, supportRows, lossCount, lostYears]

/-- A withdrawal within the budget cannot remove a year with more supporters. -/
def vulnerableRows (roster : List (Nat × Nat × Nat)) (ticks : List Nat) (budget : Nat) : List (List Nat) :=
  (supportRows roster ticks).filter (fun supporters => decide (supporters.length ≤ budget))

/-- Filtering robust years preserves the loss of every admissible withdrawal. -/
theorem vulnerableRows_loss (roster : List (Nat × Nat × Nat)) (ticks withdrawn : List Nat)
    (budget : Nat) (distinct : (roster.map Prod.fst).Nodup) (within : withdrawn.length ≤ budget) :
    rowLossCount (vulnerableRows roster ticks budget) withdrawn = lossCount roster ticks withdrawn := by
  rw [← rowLossCount_eq roster ticks withdrawn]
  induction ticks with
  | nil => rfl
  | cons tick rest ih =>
    by_cases small : (supporterIds roster tick).length ≤ budget
    · simp only [vulnerableRows, supportRows, List.map_cons, List.filter_cons,
        decide_eq_true_eq, if_pos small, rowLossCount] at *
      split <;> simp_all
    · have survival : survives (supporterIds roster tick) withdrawn = true :=
        (pointwise_survival roster tick budget distinct).mpr (by omega) withdrawn within
      simp [vulnerableRows, supportRows, rowLossCount, small, survival] at ih ⊢
      exact ih

theorem vulnerableOptimum_sound (roster : List (Nat × Nat × Nat)) (ticks witness : List Nat)
    (budget claimed : Nat) (distinct : (roster.map Prod.fst).Nodup)
    (accepted : optimumCheck (roster.map Prod.fst) witness budget claimed
      (rowLossCount (vulnerableRows roster ticks budget)) = true) :
    witness.Sublist (roster.map Prod.fst) ∧ witness.length ≤ budget ∧
      lossCount roster ticks witness = claimed ∧
      (∀ selection, selection.Sublist (roster.map Prod.fst) →
        selection.length ≤ budget → lossCount roster ticks selection ≤ claimed) := by
  have result := optimumCheck_sound _ _ _ _ _ accepted
  refine ⟨result.1, result.2.1, ?_, ?_⟩
  · rw [← vulnerableRows_loss roster ticks witness budget distinct result.2.1]
    exact result.2.2.1
  · intro selection sub within
    rw [← vulnerableRows_loss roster ticks selection budget distinct within]
    exact result.2.2.2 selection sub within

theorem arbitrary_vulnerable_bound (roster : List (Nat × Nat × Nat))
    (ticks witness withdrawn : List Nat) (budget claimed : Nat)
    (distinct : (roster.map Prod.fst).Nodup)
    (accepted : optimumCheck (roster.map Prod.fst) witness budget claimed
      (rowLossCount (vulnerableRows roster ticks budget)) = true)
    (within : withdrawn.length ≤ budget) : lossCount roster ticks withdrawn ≤ claimed := by
  let canonical := (roster.map Prod.fst).filter (fun id => withdrawn.contains id)
  have sub : canonical.Sublist (roster.map Prod.fst) := List.filter_sublist
  have bound : canonical.length ≤ budget :=
    Nat.le_trans (canonical_filter_budget (roster.map Prod.fst) withdrawn distinct) within
  have upper := (vulnerableOptimum_sound roster ticks witness budget claimed distinct accepted).2.2.2 canonical sub bound
  rw [lossCount_filter] at upper
  exact upper

open Pollenomics.SeadIntervals Pollenomics.SeadGapCardinality

def indexedJointCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (budget claimed pointwise : Nat) (witness lost : List Nat) : Bool :=
  let ids := roster.map Prod.fst
  decide ids.Nodup && decide (budget ≤ 2) && decide (ids.length ≤ 384) &&
    decide (coveredLength phases ≤ 10000) &&
    decide (ids.length * coveredLength phases ≤ 5000000) &&
    phasesCheck (roster.map Prod.snd) phases &&
    (let rows := vulnerableRows roster (phaseTicks phases.reverse) budget
     decide (candidateCount ids.length budget * rows.length * 4 ≤ 25000000) &&
       optimumCheck ids witness budget claimed (rowLossCount rows)) &&
    decide (lost = lostYears roster (phaseTicks phases.reverse) witness) &&
    decide (pointwise = pointwiseCount roster (phaseTicks phases.reverse) budget)

theorem indexedJointCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (budget claimed pointwise : Nat) (witness lost : List Nat)
    (accepted : indexedJointCheck roster phases budget claimed pointwise witness lost = true) :
    lost = lostYears roster (phaseTicks phases.reverse) witness ∧
    pointwise = pointwiseCount roster (phaseTicks phases.reverse) budget ∧
    witness.Sublist (roster.map Prod.fst) ∧ witness.length ≤ budget ∧
    lossCount roster (phaseTicks phases.reverse) witness = claimed ∧
    (∀ withdrawn, withdrawn.length ≤ budget → lossCount roster (phaseTicks phases.reverse) withdrawn ≤ claimed) := by
  simp only [indexedJointCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have distinct : (roster.map Prod.fst).Nodup := accepted.1.1.1.1.1.1.1.1
  have checked := accepted.1.1.2.2
  have optimal := vulnerableOptimum_sound roster (phaseTicks phases.reverse) witness budget claimed distinct checked
  refine ⟨accepted.1.2, accepted.2, optimal.1, optimal.2.1, optimal.2.2.1, ?_⟩
  intro withdrawn within
  exact arbitrary_vulnerable_bound roster (phaseTicks phases.reverse) witness withdrawn budget claimed distinct checked within

theorem indexedJointCheck_ticks_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (budget claimed pointwise : Nat) (witness lost : List Nat)
    (accepted : indexedJointCheck roster phases budget claimed pointwise witness lost = true) :
    (phaseTicks phases.reverse).Nodup ∧
      (∀ tick, tick ∈ phaseTicks phases.reverse ↔ support (roster.map Prod.snd) tick) := by
  simp only [indexedJointCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have phaseAccepted : phasesCheck (roster.map Prod.snd) phases = true := accepted.1.1.1.2
  have valid := (phasesCheck_sound (roster.map Prod.snd) phases 0 0 phaseAccepted).1
  refine ⟨phaseTicks_distinct _ valid, ?_⟩
  intro tick
  rw [phaseTicks_membership _ valid, reverse_support]
  exact phasesCheck_pointwise (roster.map Prod.snd) phases phaseAccepted tick

end Pollenomics.JointWithdrawal
