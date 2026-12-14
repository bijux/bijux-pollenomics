import Pollenomics.Time.SeadIntervals

namespace Pollenomics.SeadPhaseUniqueness

open Pollenomics.SeadIntervals

def ascending : List (Nat × Nat) → Prop
  | [] => True
  | [(lo, hi)] => lo ≤ hi
  | (lo, hi) :: (nextLo, nextHi) :: rest =>
      lo ≤ hi ∧ hi + 1 < nextLo ∧ ascending ((nextLo, nextHi) :: rest)

theorem head_valid (lo hi : Nat) (tail : List (Nat × Nat))
    (ordered : ascending ((lo, hi) :: tail)) : lo ≤ hi := by
  cases tail with
  | nil => exact ordered
  | cons next rest =>
    rcases next with ⟨a, b⟩
    exact ordered.1

theorem tail_valid (head : Nat × Nat) (tail : List (Nat × Nat))
    (ordered : ascending (head :: tail)) : ascending tail := by
  rcases head with ⟨lo, hi⟩
  cases tail with
  | nil => trivial
  | cons next rest =>
    rcases next with ⟨a, b⟩
    exact ordered.2.2

theorem support_lower (lo hi : Nat) (tail : List (Nat × Nat)) (tick : Nat)
    (ordered : ascending ((lo, hi) :: tail))
    (present : support ((lo, hi) :: tail) tick) : lo ≤ tick := by
  induction tail generalizing lo hi with
  | nil =>
    simp only [support, or_false] at present
    exact present.1
  | cons next rest ih =>
    rcases next with ⟨a, b⟩
    simp only [support] at present
    rcases present with first | later
    · exact first.1
    · have nextLower := ih a b ordered.2.2 later
      have firstLe : lo ≤ hi := ordered.1
      have gap := ordered.2.1
      omega

theorem gap_absent (lo hi : Nat) (tail : List (Nat × Nat))
    (ordered : ascending ((lo, hi) :: tail)) :
    ¬ support ((lo, hi) :: tail) (hi + 1) := by
  intro present
  simp only [support] at present
  rcases present with first | later
  · have h := first.2
    omega
  · cases tail with
    | nil => exact later
    | cons next rest =>
      rcases next with ⟨a, b⟩
      have lower := support_lower a b rest (hi + 1) ordered.2.2 later
      have gap := ordered.2.1
      omega

theorem head_start_equal (lo hi otherLo otherHi : Nat)
    (tail otherTail : List (Nat × Nat))
    (ordered : ascending ((lo, hi) :: tail))
    (otherOrdered : ascending ((otherLo, otherHi) :: otherTail))
    (equal : ∀ tick, support ((lo, hi) :: tail) tick ↔ support ((otherLo, otherHi) :: otherTail) tick) :
    lo = otherLo := by
  have one : support ((lo, hi) :: tail) lo := Or.inl ⟨Nat.le_refl lo, head_valid lo hi tail ordered⟩
  have two : support ((otherLo, otherHi) :: otherTail) otherLo :=
    Or.inl ⟨Nat.le_refl otherLo, head_valid otherLo otherHi otherTail otherOrdered⟩
  have a := support_lower lo hi tail otherLo ordered ((equal otherLo).mpr two)
  have b := support_lower otherLo otherHi otherTail lo otherOrdered ((equal lo).mp one)
  exact Nat.le_antisymm a b

theorem head_end_le (lo hi otherHi : Nat) (tail otherTail : List (Nat × Nat))
    (_ordered : ascending ((lo, hi) :: tail))
    (otherOrdered : ascending ((lo, otherHi) :: otherTail))
    (equal : ∀ tick, support ((lo, hi) :: tail) tick ↔ support ((lo, otherHi) :: otherTail) tick) :
    hi ≤ otherHi := by
  by_cases bound : hi ≤ otherHi
  · exact bound
  · have later : otherHi + 1 ≤ hi := Nat.succ_le_of_lt (Nat.lt_of_not_ge bound)
    have lower : lo ≤ otherHi + 1 := Nat.le_trans (head_valid lo otherHi otherTail otherOrdered) (Nat.le_succ otherHi)
    have first : support ((lo, hi) :: tail) (otherHi + 1) := Or.inl ⟨lower, later⟩
    exact False.elim (gap_absent lo otherHi otherTail otherOrdered ((equal (otherHi + 1)).mp first))

theorem tail_after (lo hi tick : Nat) (tail : List (Nat × Nat))
    (ordered : ascending ((lo, hi) :: tail)) (present : support tail tick) : hi + 1 < tick := by
  cases tail with
  | nil => exact False.elim present
  | cons next rest =>
    rcases next with ⟨a, b⟩
    exact Nat.lt_of_lt_of_le ordered.2.1 (support_lower a b rest tick ordered.2.2 present)

theorem tails_equal_support (lo hi : Nat) (tail otherTail : List (Nat × Nat))
    (ordered : ascending ((lo, hi) :: tail))
    (otherOrdered : ascending ((lo, hi) :: otherTail))
    (equal : ∀ tick, support ((lo, hi) :: tail) tick ↔ support ((lo, hi) :: otherTail) tick) :
    ∀ tick, support tail tick ↔ support otherTail tick := by
  intro tick
  by_cases before : tick ≤ hi
  · constructor
    · intro present
      have after := tail_after lo hi tick tail ordered present
      exact False.elim ((Nat.not_le_of_gt (Nat.lt_trans (Nat.lt_succ_self hi) after)) before)
    · intro present
      have after := tail_after lo hi tick otherTail otherOrdered present
      exact False.elim ((Nat.not_le_of_gt (Nat.lt_trans (Nat.lt_succ_self hi) after)) before)
  · constructor
    · intro present
      have full := (equal tick).mp (Or.inr present)
      rcases full with first | rest
      · exact False.elim (before first.2)
      · exact rest
    · intro present
      have full := (equal tick).mpr (Or.inr present)
      rcases full with first | rest
      · exact False.elim (before first.2)
      · exact rest

theorem ascending_support_unique (phases alternatives : List (Nat × Nat))
    (ordered : ascending phases) (otherOrdered : ascending alternatives)
    (equal : ∀ tick, support phases tick ↔ support alternatives tick) :
    phases = alternatives := by
  induction phases generalizing alternatives with
  | nil =>
    cases alternatives with
    | nil => rfl
    | cons head rest =>
      rcases head with ⟨lo, hi⟩
      have present : support ((lo, hi) :: rest) lo :=
        Or.inl ⟨Nat.le_refl lo, head_valid lo hi rest otherOrdered⟩
      exact False.elim ((equal lo).mpr present)
  | cons head tail ih =>
    rcases head with ⟨lo, hi⟩
    cases alternatives with
    | nil =>
      have present : support ((lo, hi) :: tail) lo :=
        Or.inl ⟨Nat.le_refl lo, head_valid lo hi tail ordered⟩
      exact False.elim ((equal lo).mp present)
    | cons other otherTail =>
      rcases other with ⟨otherLo, otherHi⟩
      have start := head_start_equal lo hi otherLo otherHi tail otherTail ordered otherOrdered equal
      subst otherLo
      have upper := head_end_le lo hi otherHi tail otherTail ordered otherOrdered equal
      have lower := head_end_le lo otherHi hi otherTail tail otherOrdered ordered
        (fun tick => (equal tick).symm)
      have endEqual := Nat.le_antisymm upper lower
      subst otherHi
      have tails := tails_equal_support lo hi tail otherTail ordered otherOrdered equal
      have same := ih otherTail (tail_valid (lo, hi) tail ordered)
        (tail_valid (lo, hi) otherTail otherOrdered) tails
      rw [same]

def ascendingCheck : List (Nat × Nat) → Bool
  | [] => true
  | [(lo, hi)] => decide (lo ≤ hi)
  | (lo, hi) :: (nextLo, nextHi) :: rest =>
      decide (lo ≤ hi ∧ hi + 1 < nextLo) && ascendingCheck ((nextLo, nextHi) :: rest)

theorem ascendingCheck_sound (phases : List (Nat × Nat))
    (accepted : ascendingCheck phases = true) : ascending phases := by
  induction phases with
  | nil => trivial
  | cons first rest ih =>
    rcases first with ⟨lo, hi⟩
    cases rest with
    | nil => simpa [ascendingCheck, ascending] using accepted
    | cons second tail =>
      rcases second with ⟨nextLo, nextHi⟩
      simp only [ascendingCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
      exact ⟨accepted.1.1, accepted.1.2, ih accepted.2⟩

def uniqueCheck (items phases : List (Nat × Nat)) : Bool :=
  phasesCheck items phases && ascendingCheck phases

theorem uniqueCheck_sound (items phases : List (Nat × Nat))
    (accepted : uniqueCheck items phases = true) :
    ascending phases ∧ (∀ tick, support phases tick ↔ support items tick) ∧
    (∀ alternatives, ascending alternatives →
      (∀ tick, support alternatives tick ↔ support items tick) → alternatives = phases) := by
  simp only [uniqueCheck, Bool.and_eq_true] at accepted
  have ordered := ascendingCheck_sound phases accepted.2
  have matching := phasesCheck_pointwise items phases accepted.1
  refine ⟨ordered, matching, ?_⟩
  intro alternatives otherOrdered otherMatching
  apply ascending_support_unique alternatives phases otherOrdered ordered
  intro tick
  exact (otherMatching tick).trans (matching tick).symm

end Pollenomics.SeadPhaseUniqueness
