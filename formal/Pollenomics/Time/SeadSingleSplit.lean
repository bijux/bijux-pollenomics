import Pollenomics.Time.SeadPhaseSplit

namespace Pollenomics.SeadSingleSplit

open Pollenomics.SeadPhaseSplit
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadIntervals

def singleSplit (support : Nat → List Nat) (lo hi claim : Nat) : Bool :=
  (List.range (hi + 1)).any (fun t =>
    decide (lo < t ∧ t < hi) && !(survives (support t) [claim]) &&
    (List.range (hi + 1)).any (fun a => decide (lo ≤ a ∧ a < t) && survives (support a) [claim]) &&
    (List.range (hi + 1)).any (fun b => decide (t < b ∧ b ≤ hi) && survives (support b) [claim]))

theorem singleSplit_sound (support : Nat → List Nat) (lo hi claim : Nat)
    (accepted : singleSplit support lo hi claim = true) : splits support lo hi [claim] := by
  obtain ⟨t, _, item⟩ := List.any_eq_true.mp accepted
  simp only [Bool.and_eq_true, decide_eq_true_eq, Bool.not_eq_true'] at item
  obtain ⟨a, _, left⟩ := List.any_eq_true.mp item.1.2
  obtain ⟨b, _, right⟩ := List.any_eq_true.mp item.2
  simp only [Bool.and_eq_true, decide_eq_true_eq] at left right
  exact ⟨a, t, b, left.1.1, left.1.2, right.1.1, right.1.2, left.2, item.1.1.2, right.2⟩

theorem singleSplit_complete (support : Nat → List Nat) (lo hi claim : Nat)
    (actual : splits support lo hi [claim]) : singleSplit support lo hi claim = true := by
  obtain ⟨a, t, b, la, abefore, tb, bh, left, missing, right⟩ := actual
  apply List.any_eq_true.mpr
  refine ⟨t, List.mem_range.mpr (by omega), ?_⟩
  simp only [Bool.and_eq_true, decide_eq_true_eq, Bool.not_eq_true']
  refine ⟨⟨⟨⟨Nat.lt_of_le_of_lt la abefore, Nat.lt_of_lt_of_le tb bh⟩, missing⟩, ?_⟩, ?_⟩
  · apply List.any_eq_true.mpr
    refine ⟨a, List.mem_range.mpr (by omega), ?_⟩
    simp [la, abefore, left]
  · apply List.any_eq_true.mpr
    refine ⟨b, List.mem_range.mpr (by omega), ?_⟩
    simp [tb, bh, right]

def singleRosterCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi : Nat) (selected : List Nat) : Bool :=
  phasesCheck (sourceIntervals roster) phases && decide ((lo, hi) ∈ phases) &&
  decide selected.Nodup &&
  roster.all (fun claim => decide (claim.1 ∈ selected) == singleSplit (supporterIds roster) lo hi claim.1) &&
  selected.all (fun id => roster.any (fun claim => decide (claim.1 = id))) &&
  distinctCheck (supporterIds roster) hi

theorem singleRosterCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi windowLo windowHi : Nat) (selected : List Nat)
    (accepted : singleRosterCheck roster phases lo hi selected = true) :
    (lo, hi) ∈ phases ∧ separated phases.reverse ∧
    ((∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support phases tick) ↔
     (∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support (sourceIntervals roster) tick)) ∧
    selected.Nodup ∧
    (∀ id ∈ selected, ∃ claim ∈ roster, claim.1 = id) ∧
    (∀ claim ∈ roster, claim.1 ∈ selected ↔ splits (supporterIds roster) lo hi [claim.1]) := by
  simp only [singleRosterCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have checks := accepted.1
  have phase := phasesCheck_sound (sourceIntervals roster) phases windowLo windowHi checks.1.1.1.1
  refine ⟨checks.1.1.1.2, phase.1, phase.2, checks.1.1.2, ?_, ?_⟩
  · intro id member
    have found := (List.all_eq_true.mp checks.2) id member
    obtain ⟨claim, source, equal⟩ := List.any_eq_true.mp found
    exact ⟨claim, source, of_decide_eq_true equal⟩
  · intro claim member
    have row := (List.all_eq_true.mp checks.1.2) claim member
    have equal : decide (claim.1 ∈ selected) = singleSplit (supporterIds roster) lo hi claim.1 := by
      simpa using row
    constructor
    · intro selectedMember
      apply singleSplit_sound
      rw [← equal]
      exact decide_eq_true selectedMember
    · intro split
      apply of_decide_eq_true
      rw [equal]
      exact singleSplit_complete (supporterIds roster) lo hi claim.1 split

theorem sole_supporter (supporters : List Nat) (claim : Nat)
    (distinct : supporters.Nodup) (nonempty : supporters ≠ [])
    (missing : survives supporters [claim] = false) : supporters = [claim] := by
  have all : ∀ id ∈ supporters, id = claim := by
    intro id member
    have no := (List.any_eq_false.mp missing) id member
    simpa [survives] using no
  cases supporters with
  | nil => contradiction
  | cons head tail =>
    have same : head = claim := all head (by simp)
    subst head
    have absent := (List.nodup_cons.mp distinct).1
    cases tail with
    | nil => rfl
    | cons next rest =>
      have same : next = claim := all next (by simp)
      subst next
      exact False.elim (absent (by simp))

theorem split_sole_iff (support : Nat → List Nat) (lo hi claim : Nat)
    (distinct : ∀ t, lo ≤ t → t ≤ hi → (support t).Nodup)
    (nonempty : ∀ t, lo ≤ t → t ≤ hi → support t ≠ []) :
    splits support lo hi [claim] ↔
    ∃ a t b, lo ≤ a ∧ a < t ∧ t < b ∧ b ≤ hi ∧
      survives (support a) [claim] = true ∧ support t = [claim] ∧
      survives (support b) [claim] = true := by
  constructor
  · intro actual
    obtain ⟨a, t, b, la, abefore, tb, bh, left, missing, right⟩ := actual
    have lowerT : lo ≤ t := Nat.le_trans la (Nat.le_of_lt abefore)
    have upperT : t ≤ hi := Nat.le_trans (Nat.le_of_lt tb) bh
    exact ⟨a, t, b, la, abefore, tb, bh, left,
      sole_supporter (support t) claim (distinct t lowerT upperT) (nonempty t lowerT upperT) missing, right⟩
  · intro actual
    obtain ⟨a, t, b, la, abefore, tb, bh, left, single, right⟩ := actual
    refine ⟨a, t, b, la, abefore, tb, bh, left, ?_, right⟩
    simp [single, survives]

theorem source_support_iff_nonempty (roster : List (Nat × Nat × Nat)) (tick : Nat) :
    support (sourceIntervals roster) tick ↔ supporterIds roster tick ≠ [] := by
  induction roster with
  | nil => simp [sourceIntervals, support, supporterIds]
  | cons claim rest ih =>
    rcases claim with ⟨id, lo, hi⟩
    simp only [sourceIntervals, List.map_cons, support, supporterIds, List.filterMap_cons]
    change support (List.map (fun claim => (claim.2.1, claim.2.2)) rest) tick ↔
      List.filterMap (fun claim => if claim.2.1 ≤ tick ∧ tick ≤ claim.2.2 then some claim.1 else none) rest ≠ [] at ih
    by_cases covered : lo ≤ tick ∧ tick ≤ hi
    · rw [if_pos covered]
      constructor
      · intro _
        exact List.cons_ne_nil _ _
      · intro _
        exact Or.inl covered
    · rw [if_neg covered]
      constructor
      · intro present
        rcases present with left | right
        · exact False.elim (covered left)
        · exact ih.mp right
      · intro present
        exact Or.inr (ih.mpr present)

theorem singleRosterCheck_sole (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi : Nat) (selected : List Nat) (accepted : singleRosterCheck roster phases lo hi selected = true) :
    ∀ claim ∈ roster, claim.1 ∈ selected ↔
      ∃ a t b, lo ≤ a ∧ a < t ∧ t < b ∧ b ≤ hi ∧
        survives (supporterIds roster a) [claim.1] = true ∧
        supporterIds roster t = [claim.1] ∧
        survives (supporterIds roster b) [claim.1] = true := by
  have base := singleRosterCheck_sound roster phases lo hi lo hi selected accepted
  have validated := accepted
  simp only [singleRosterCheck, Bool.and_eq_true, decide_eq_true_eq] at validated
  have distinct : ∀ t, lo ≤ t → t ≤ hi → (supporterIds roster t).Nodup := by
    intro t _ upper
    have row := (List.all_eq_true.mp validated.2) t (List.mem_range.mpr (Nat.lt_succ_of_le upper))
    exact of_decide_eq_true row
  have nonempty : ∀ t, lo ≤ t → t ≤ hi → supporterIds roster t ≠ [] := by
    intro t lower upper
    have inPhase : support phases t := (support_iff_member phases t).mpr
      ⟨(lo, hi), base.1, lower, upper⟩
    have inSource := (Pollenomics.SeadClaimCover.checked_support (sourceIntervals roster) phases
      validated.1.1.1.1.1 t).mp inPhase
    exact (source_support_iff_nonempty roster t).mp inSource
  intro claim member
  exact (base.2.2.2.2.2 claim member).trans
    (split_sole_iff (supporterIds roster) lo hi claim.1 distinct nonempty)

end Pollenomics.SeadSingleSplit
