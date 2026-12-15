import Pollenomics.Time.SeadCoverageCredit
import Pollenomics.Time.SeadGapCardinality

namespace Pollenomics.JointWithdrawal

def boundedSubsets : Nat → List Nat → List (List Nat)
  | _, [] => [[]]
  | 0, _ :: _ => [[]]
  | k + 1, x :: xs => boundedSubsets (k + 1) xs ++ (boundedSubsets k xs).map (x :: ·)

theorem boundedSubsets_complete (chosen roster : List Nat) (sublist : chosen.Sublist roster)
    (budget : Nat) (within : chosen.length ≤ budget) : chosen ∈ boundedSubsets budget roster := by
  induction sublist generalizing budget with
  | slnil => cases budget <;> simp [boundedSubsets]
  | @cons chosen roster x sub ih =>
    cases budget with
    | zero =>
      have empty : chosen = [] := by cases chosen <;> simp_all
      simp [empty, boundedSubsets]
    | succ k =>
      simp only [boundedSubsets, List.mem_append]
      exact Or.inl (ih (k + 1) within)
  | @cons₂ chosen roster x sub ih =>
    cases budget with
    | zero => simp at within
    | succ k =>
      simp only [boundedSubsets, List.mem_append, List.mem_map]
      right
      have small : chosen.length ≤ k := by simp only [List.length_cons] at within; omega
      exact ⟨chosen, ih k small, rfl⟩

theorem boundedSubsets_sound (roster : List Nat) (budget : Nat) (chosen : List Nat)
    (member : chosen ∈ boundedSubsets budget roster) : chosen.Sublist roster ∧ chosen.length ≤ budget := by
  induction roster generalizing budget chosen with
  | nil =>
    simp [boundedSubsets] at member
    subst chosen
    exact ⟨.slnil, by simp⟩
  | cons x xs ih =>
    cases budget with
    | zero =>
      simp [boundedSubsets] at member
      subst chosen
      exact ⟨List.Sublist.cons x (List.nil_sublist xs), by simp⟩
    | succ k =>
      simp only [boundedSubsets, List.mem_append, List.mem_map] at member
      rcases member with without | ⟨rest, present, equal⟩
      · have result := ih (k + 1) chosen without
        exact ⟨List.Sublist.cons x result.1, result.2⟩
      · subst chosen
        have result := ih k rest present
        exact ⟨List.Sublist.cons₂ x result.1, by simp only [List.length_cons]; omega⟩

/-- Check one attaining selection and an upper bound over all bounded sublists. -/
def optimumCheck (roster witness : List Nat) (budget claimed : Nat)
    (score : List Nat → Nat) : Bool :=
  (boundedSubsets budget roster).contains witness &&
    decide (score witness = claimed) &&
    (boundedSubsets budget roster).all (fun selection => decide (score selection ≤ claimed))

theorem optimumCheck_sound (roster witness : List Nat) (budget claimed : Nat)
    (score : List Nat → Nat) (accepted : optimumCheck roster witness budget claimed score = true) :
    witness.Sublist roster ∧ witness.length ≤ budget ∧ score witness = claimed ∧
      (∀ selection, selection.Sublist roster → selection.length ≤ budget → score selection ≤ claimed) := by
  simp only [optimumCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have member : witness ∈ boundedSubsets budget roster := List.contains_iff_mem.mp accepted.1.1
  have witnessValid := boundedSubsets_sound roster budget witness member
  refine ⟨witnessValid.1, witnessValid.2, accepted.1.2, ?_⟩
  intro selection sub within
  have member := boundedSubsets_complete selection roster sub budget within
  exact of_decide_eq_true ((List.all_eq_true.mp accepted.2) selection member)

theorem canonical_filter_budget (roster withdrawn : List Nat) (distinct : roster.Nodup) :
    (roster.filter (fun id => withdrawn.contains id)).length ≤ withdrawn.length := by
  let filtered := roster.filter (fun id => withdrawn.contains id)
  have filteredDistinct : filtered.Nodup := List.Pairwise.filter _ distinct
  have complete : ∀ tick ∈ filtered, ∃ claim ∈ withdrawn, claim = tick := by
    intro tick member
    have found := (List.mem_filter.mp member).2
    exact ⟨tick, List.contains_iff_mem.mp found, rfl⟩
  have packing : ∀ claim ∈ withdrawn, ∀ a ∈ filtered, ∀ b ∈ filtered,
      claim = a → claim = b → a = b := by
    intros claim _ a _ b _ first second
    exact first.symm.trans second
  exact Pollenomics.SeadClaimCover.witness_lower_bound (fun claim tick => claim = tick)
    filtered withdrawn filteredDistinct complete packing

/-- Removing IDs outside the roster does not change any roster supporter's survival. -/
theorem canonical_survival (supporters roster withdrawn : List Nat)
    (subset : ∀ id ∈ supporters, id ∈ roster) :
    Pollenomics.SeadClaimWithdrawal.survives supporters (roster.filter (fun id => withdrawn.contains id)) =
      Pollenomics.SeadClaimWithdrawal.survives supporters withdrawn := by
  apply Bool.eq_iff_iff.mpr
  simp only [Pollenomics.SeadClaimWithdrawal.survives, List.any_eq_true]
  constructor
  · rintro ⟨id, present, outside⟩
    have no : (roster.filter (fun x => withdrawn.contains x)).contains id = false := by
      simpa only [Bool.not_eq_true'] using outside
    have notWithdrawn : id ∉ withdrawn := by
      intro member
      have canonicalMember : id ∈ roster.filter (fun x => withdrawn.contains x) :=
        List.mem_filter.mpr ⟨subset id present, List.contains_iff_mem.mpr member⟩
      have yes := List.contains_iff_mem.mpr canonicalMember
      rw [no] at yes
      contradiction
    refine ⟨id, present, ?_⟩
    cases found : withdrawn.contains id with
    | false => simp
    | true => exact False.elim (notWithdrawn (List.contains_iff_mem.mp found))
  · rintro ⟨id, present, outside⟩
    have no : withdrawn.contains id = false := by
      simpa only [Bool.not_eq_true'] using outside
    have notCanonical : id ∉ roster.filter (fun x => withdrawn.contains x) := by
      intro member
      have yes := (List.mem_filter.mp member).2
      rw [no] at yes
      contradiction
    refine ⟨id, present, ?_⟩
    cases found : (roster.filter (fun x => withdrawn.contains x)).contains id with
    | false => simp
    | true => exact False.elim (notCanonical (List.contains_iff_mem.mp found))

open Pollenomics.SeadClaimWithdrawal Pollenomics.SeadCoverageCredit

theorem supporters_sublist (roster : List (Nat × Nat × Nat)) (tick : Nat) :
    (supporterIds roster tick).Sublist (roster.map Prod.fst) := by
  induction roster with
  | nil => simp [supporterIds]
  | cons claim rest ih =>
    by_cases covered : claim.2.1 ≤ tick ∧ tick ≤ claim.2.2
    · simpa [supporterIds, covered] using List.Sublist.cons₂ claim.1 ih
    · simpa [supporterIds, covered] using List.Sublist.cons claim.1 ih


theorem pointwise_survival (roster : List (Nat × Nat × Nat)) (tick budget : Nat)
    (distinct : (roster.map Prod.fst).Nodup) :
    (∀ withdrawn : List Nat, withdrawn.length ≤ budget →
      survives (supporterIds roster tick) withdrawn = true) ↔
      budget < (supporterIds roster tick).length := by
  exact survival_iff (supporterIds roster tick) budget
    (List.Pairwise.sublist (supporters_sublist roster tick) distinct)


def lostYears (roster : List (Nat × Nat × Nat)) (ticks withdrawn : List Nat) : List Nat :=
  ticks.filter (fun tick => !(supporterIds roster tick).isEmpty &&
    !(survives (supporterIds roster tick) withdrawn))

def lossCount (roster : List (Nat × Nat × Nat)) (ticks withdrawn : List Nat) : Nat :=
  (lostYears roster ticks withdrawn).length

def pointwiseCount (roster : List (Nat × Nat × Nat)) (ticks : List Nat) (budget : Nat) : Nat :=
  (ticks.filter (fun tick => decide ((supporterIds roster tick).length ≤ budget))).length

theorem lossCount_filter (roster : List (Nat × Nat × Nat)) (ticks withdrawn : List Nat) :
    lossCount roster ticks ((roster.map Prod.fst).filter (fun id => withdrawn.contains id)) =
      lossCount roster ticks withdrawn := by
  unfold lossCount lostYears
  congr 1
  apply List.filter_congr
  intro tick _
  have subset : ∀ id ∈ supporterIds roster tick, id ∈ roster.map Prod.fst := by
    intro id member
    obtain ⟨claim, present, equal, _, _⟩ := (supporter_membership roster tick id).mp member
    exact List.mem_map.mpr ⟨claim, present, equal⟩
  rw [canonical_survival (supporterIds roster tick) (roster.map Prod.fst) withdrawn subset]

theorem arbitrary_withdrawal_bound (roster : List (Nat × Nat × Nat))
    (ticks witness withdrawn : List Nat) (budget claimed : Nat)
    (distinct : (roster.map Prod.fst).Nodup)
    (accepted : optimumCheck (roster.map Prod.fst) witness budget claimed (lossCount roster ticks) = true)
    (within : withdrawn.length ≤ budget) : lossCount roster ticks withdrawn ≤ claimed := by
  let canonical := (roster.map Prod.fst).filter (fun id => withdrawn.contains id)
  have sub : canonical.Sublist (roster.map Prod.fst) := List.filter_sublist
  have bound : canonical.length ≤ budget := by
    exact Nat.le_trans (canonical_filter_budget (roster.map Prod.fst) withdrawn distinct) within
  have upper := (optimumCheck_sound _ _ _ _ _ accepted).2.2.2 canonical sub bound
  rw [lossCount_filter] at upper
  exact upper

open Pollenomics.SeadIntervals Pollenomics.SeadGapCardinality

def candidateCount (n budget : Nat) : Nat :=
  if budget = 0 then 1 else if budget = 1 then n + 1 else 1 + n + n * (n - 1) / 2

def jointCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (budget claimed pointwise : Nat) (witness lost : List Nat) : Bool :=
  let ids := roster.map Prod.fst
  let intervals := roster.map Prod.snd
  decide ids.Nodup && decide (budget ≤ 2) && decide (ids.length ≤ 128) &&
    decide (coveredLength phases ≤ 10000) &&
    decide (ids.length * coveredLength phases * candidateCount ids.length budget ≤ 5000000) &&
    phasesCheck intervals phases &&
    optimumCheck ids witness budget claimed (lossCount roster (phaseTicks phases.reverse)) &&
    decide (lost = lostYears roster (phaseTicks phases.reverse) witness) &&
    decide (pointwise = pointwiseCount roster (phaseTicks phases.reverse) budget)

theorem jointCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (budget claimed pointwise : Nat) (witness lost : List Nat)
    (accepted : jointCheck roster phases budget claimed pointwise witness lost = true) :
    lost = lostYears roster (phaseTicks phases.reverse) witness ∧
    pointwise = pointwiseCount roster (phaseTicks phases.reverse) budget ∧
    witness.Sublist (roster.map Prod.fst) ∧ witness.length ≤ budget ∧
    lossCount roster (phaseTicks phases.reverse) witness = claimed ∧
    (∀ withdrawn, withdrawn.length ≤ budget → lossCount roster (phaseTicks phases.reverse) withdrawn ≤ claimed) := by
  simp only [jointCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have distinct : (roster.map Prod.fst).Nodup := accepted.1.1.1.1.1.1.1.1
  have checked := accepted.1.1.2
  have optimal := optimumCheck_sound _ _ _ _ _ checked
  refine ⟨accepted.1.2, accepted.2, optimal.1, optimal.2.1, optimal.2.2.1, ?_⟩
  intro withdrawn within
  exact arbitrary_withdrawal_bound roster (phaseTicks phases.reverse) witness withdrawn budget claimed distinct checked within

theorem jointCheck_ticks_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (budget claimed pointwise : Nat) (witness lost : List Nat)
    (accepted : jointCheck roster phases budget claimed pointwise witness lost = true) :
    (phaseTicks phases.reverse).Nodup ∧
      (∀ tick, tick ∈ phaseTicks phases.reverse ↔ support (roster.map Prod.snd) tick) := by
  simp only [jointCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have phaseAccepted : phasesCheck (roster.map Prod.snd) phases = true := accepted.1.1.1.2
  have valid := (phasesCheck_sound (roster.map Prod.snd) phases 0 0 phaseAccepted).1
  refine ⟨phaseTicks_distinct _ valid, ?_⟩
  intro tick
  rw [phaseTicks_membership _ valid, reverse_support]
  exact phasesCheck_pointwise (roster.map Prod.snd) phases phaseAccepted tick







end Pollenomics.JointWithdrawal
