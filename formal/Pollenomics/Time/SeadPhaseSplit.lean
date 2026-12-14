import Pollenomics.Time.SeadClaimWithdrawal

namespace Pollenomics.SeadPhaseSplit

open Pollenomics.SeadClaimCover
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadIntervals

theorem unsupported_cost (supporters withdrawn : List Nat) (distinct : supporters.Nodup)
    (missing : survives supporters withdrawn = false) : supporters.length ≤ withdrawn.length := by
  have complete : ∀ tick ∈ supporters, ∃ claim ∈ withdrawn, claim = tick := by
    intro tick member
    have no := (List.any_eq_false.mp missing) tick member
    have present : tick ∈ withdrawn := by simpa [survives] using no
    exact ⟨tick, present, rfl⟩
  have packed : ∀ claim ∈ withdrawn, ∀ a ∈ supporters, ∀ b ∈ supporters,
      claim = a → claim = b → a = b := by
    intros claim _ a _ b _ ha hb
    exact ha.symm.trans hb
  exact witness_lower_bound (fun claim tick => claim = tick)
    supporters withdrawn distinct complete packed

theorem survival_under_subwithdrawal (supporters smaller larger : List Nat)
    (subset : ∀ id ∈ smaller, id ∈ larger)
    (survivesLarger : survives supporters larger = true) :
    survives supporters smaller = true := by
  obtain ⟨id, member, uncovered⟩ := List.any_eq_true.mp survivesLarger
  have absentLarge : id ∉ larger := by simpa [survives] using uncovered
  have absentSmall : id ∉ smaller := by
    intro present
    exact absentLarge (subset id present)
  apply List.any_eq_true.mpr
  exact ⟨id, member, by simpa [survives] using absentSmall⟩

def splits (support : Nat → List Nat) (lo hi : Nat) (withdrawn : List Nat) : Prop :=
  ∃ a t b, lo ≤ a ∧ a < t ∧ t < b ∧ b ≤ hi ∧
    survives (support a) withdrawn = true ∧ survives (support t) withdrawn = false ∧
    survives (support b) withdrawn = true

theorem split_minimum (support : Nat → List Nat) (lo hi best : Nat)
    (distinct : ∀ t, lo ≤ t → t ≤ hi → (support t).Nodup)
    (attained : ∃ a t b, lo ≤ a ∧ a < t ∧ t < b ∧ b ≤ hi ∧
      survives (support a) (support t) = true ∧ survives (support b) (support t) = true ∧
      (support t).length = best)
    (lower : ∀ a t b, lo ≤ a → a < t → t < b → b ≤ hi →
      survives (support a) (support t) = true → survives (support b) (support t) = true →
      best ≤ (support t).length) :
    (∃ withdrawn, withdrawn.length = best ∧ splits support lo hi withdrawn) ∧
    (∀ withdrawn, splits support lo hi withdrawn → best ≤ withdrawn.length) := by
  constructor
  · obtain ⟨a, t, b, la, abefore, tb, bh, left, right, count⟩ := attained
    refine ⟨support t, count, a, t, b, la, abefore, tb, bh, left, ?_, right⟩
    simp [survives, List.any_eq_false]
  · intro withdrawn actual
    obtain ⟨a, t, b, la, abefore, tb, bh, left, missing, right⟩ := actual
    have subset : ∀ id ∈ support t, id ∈ withdrawn := by
      intro id member
      have no := (List.any_eq_false.mp missing) id member
      simpa [survives] using no
    have left' := survival_under_subwithdrawal (support a) (support t) withdrawn subset left
    have right' := survival_under_subwithdrawal (support b) (support t) withdrawn subset right
    have lowerT : lo ≤ t := Nat.le_trans la (Nat.le_of_lt abefore)
    have upperT : t ≤ hi := Nat.le_trans (Nat.le_of_lt tb) bh
    exact Nat.le_trans (lower a t b la abefore tb bh left' right')
      (unsupported_cost (support t) withdrawn (distinct t lowerT upperT) missing)

theorem split_impossible (support : Nat → List Nat) (lo hi : Nat)
    (noCandidate : ∀ a t b, lo ≤ a → a < t → t < b → b ≤ hi →
      survives (support a) (support t) = true → survives (support b) (support t) = true → False) :
    ¬ ∃ withdrawn, splits support lo hi withdrawn := by
  intro possible
  obtain ⟨withdrawn, a, t, b, la, abefore, tb, bh, left, missing, right⟩ := possible
  have subset : ∀ id ∈ support t, id ∈ withdrawn := by
    intro id member
    have no := (List.any_eq_false.mp missing) id member
    simpa [survives] using no
  exact noCandidate a t b la abefore tb bh
    (survival_under_subwithdrawal (support a) (support t) withdrawn subset left)
    (survival_under_subwithdrawal (support b) (support t) withdrawn subset right)

def viable (support : Nat → List Nat) (lo hi t : Nat) : Bool :=
  decide (lo < t ∧ t < hi) &&
  (List.range (hi + 1)).any (fun a => decide (lo ≤ a ∧ a < t) && survives (support a) (support t)) &&
  (List.range (hi + 1)).any (fun b => decide (t < b ∧ b ≤ hi) && survives (support b) (support t))

def lowerCheck (support : Nat → List Nat) (lo hi best : Nat) : Bool :=
  (List.range (hi + 1)).all (fun t =>
    if viable support lo hi t then decide (best ≤ (support t).length) else true)

theorem viable_of_witnesses (support : Nat → List Nat) (lo hi a t b : Nat)
    (la : lo ≤ a) (abefore : a < t) (tb : t < b) (bh : b ≤ hi)
    (left : survives (support a) (support t) = true)
    (right : survives (support b) (support t) = true) : viable support lo hi t = true := by
  simp only [viable, Bool.and_eq_true, decide_eq_true_eq]
  refine ⟨⟨⟨Nat.lt_of_le_of_lt la abefore, Nat.lt_of_lt_of_le tb bh⟩, ?_⟩, ?_⟩
  · apply List.any_eq_true.mpr
    refine ⟨a, List.mem_range.mpr (by omega), ?_⟩
    simp [la, abefore, left]
  · apply List.any_eq_true.mpr
    refine ⟨b, List.mem_range.mpr (by omega), ?_⟩
    simp [tb, bh, right]

theorem lowerCheck_sound (support : Nat → List Nat) (lo hi best : Nat)
    (accepted : lowerCheck support lo hi best = true) :
    ∀ a t b, lo ≤ a → a < t → t < b → b ≤ hi →
      survives (support a) (support t) = true → survives (support b) (support t) = true →
      best ≤ (support t).length := by
  intro a t b la abefore tb bh left right
  have valid := viable_of_witnesses support lo hi a t b la abefore tb bh left right
  have row := (List.all_eq_true.mp accepted) t (List.mem_range.mpr (by omega))
  simpa [valid] using row

def distinctCheck (support : Nat → List Nat) (hi : Nat) : Bool :=
  (List.range (hi + 1)).all (fun t => decide (support t).Nodup)

def splitCheck (support : Nat → List Nat) (lo hi best a t b : Nat) : Bool :=
  decide (lo ≤ a ∧ a < t ∧ t < b ∧ b ≤ hi) &&
  survives (support a) (support t) && survives (support b) (support t) &&
  decide ((support t).length = best) && distinctCheck support hi && lowerCheck support lo hi best

theorem splitCheck_sound (support : Nat → List Nat) (lo hi best a t b : Nat)
    (accepted : splitCheck support lo hi best a t b = true) :
    (∃ withdrawn, withdrawn.length = best ∧ splits support lo hi withdrawn) ∧
    (∀ withdrawn, splits support lo hi withdrawn → best ≤ withdrawn.length) := by
  simp only [splitCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have bounds := accepted.1.1.1.1.1
  have left := accepted.1.1.1.1.2
  have right := accepted.1.1.1.2
  have count := accepted.1.1.2
  have distinct := accepted.1.2
  have lower := accepted.2
  apply split_minimum support lo hi best
  · intro year _ upper
    have row := (List.all_eq_true.mp distinct) year (List.mem_range.mpr (by omega))
    simpa using row
  · exact ⟨a, t, b, bounds.1, bounds.2.1, bounds.2.2.1, bounds.2.2.2, left, right, count⟩
  · exact lowerCheck_sound support lo hi best lower

def noSplitCheck (support : Nat → List Nat) (lo hi : Nat) : Bool :=
  (List.range (hi + 1)).all (fun t => !(viable support lo hi t))

theorem noSplitCheck_sound (support : Nat → List Nat) (lo hi : Nat)
    (accepted : noSplitCheck support lo hi = true) : ¬ ∃ withdrawn, splits support lo hi withdrawn := by
  apply split_impossible support lo hi
  intro a t b la abefore tb bh left right
  have valid := viable_of_witnesses support lo hi a t b la abefore tb bh left right
  have row := (List.all_eq_true.mp accepted) t (List.mem_range.mpr (by omega))
  simp [valid] at row

def sourceIntervals (roster : List (Nat × Nat × Nat)) : List (Nat × Nat) :=
  roster.map (fun claim => (claim.2.1, claim.2.2))

def sourceSplitCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi best a t b : Nat) : Bool :=
  phasesCheck (sourceIntervals roster) phases && decide ((lo, hi) ∈ phases) &&
    splitCheck (supporterIds roster) lo hi best a t b

theorem sourceSplitCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi best a t b windowLo windowHi : Nat)
    (accepted : sourceSplitCheck roster phases lo hi best a t b = true) :
    (lo, hi) ∈ phases ∧ separated phases.reverse ∧
    ((∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support phases tick) ↔
     (∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support (sourceIntervals roster) tick)) ∧
    (∃ withdrawn, withdrawn.length = best ∧ splits (supporterIds roster) lo hi withdrawn) ∧
    (∀ withdrawn, splits (supporterIds roster) lo hi withdrawn → best ≤ withdrawn.length) := by
  simp only [sourceSplitCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have phase := phasesCheck_sound (sourceIntervals roster) phases windowLo windowHi accepted.1.1
  have split := splitCheck_sound (supporterIds roster) lo hi best a t b accepted.2
  exact ⟨accepted.1.2, phase.1, phase.2, split.1, split.2⟩

def sourceNoSplitCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi : Nat) : Bool :=
  phasesCheck (sourceIntervals roster) phases && decide ((lo, hi) ∈ phases) &&
    noSplitCheck (supporterIds roster) lo hi

theorem sourceNoSplitCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi windowLo windowHi : Nat)
    (accepted : sourceNoSplitCheck roster phases lo hi = true) :
    (lo, hi) ∈ phases ∧ separated phases.reverse ∧
    ((∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support phases tick) ↔
     (∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support (sourceIntervals roster) tick)) ∧
    ¬ ∃ withdrawn, splits (supporterIds roster) lo hi withdrawn := by
  simp only [sourceNoSplitCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have phase := phasesCheck_sound (sourceIntervals roster) phases windowLo windowHi accepted.1.1
  exact ⟨accepted.1.2, phase.1, phase.2,
    noSplitCheck_sound (supporterIds roster) lo hi accepted.2⟩

end Pollenomics.SeadPhaseSplit
