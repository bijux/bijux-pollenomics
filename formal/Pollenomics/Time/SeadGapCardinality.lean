import Pollenomics.Time.SeadIntervals

namespace Pollenomics.SeadGapCardinality

open Pollenomics.SeadIntervals

def phaseLength (phase : Nat × Nat) : Nat := phase.2 - phase.1 + 1

def oldestStart : List (Nat × Nat) → Nat
  | [] => 0
  | [phase] => phase.1
  | _ :: next :: rest => oldestStart (next :: rest)

def representedLength : List (Nat × Nat) → Nat
  | [] => 0
  | [phase] => phaseLength phase
  | phase :: next :: rest =>
    phaseLength phase + (phase.1 - next.2 - 1) + representedLength (next :: rest)

theorem oldest_bound (phases : List (Nat × Nat)) (head : Nat × Nat)
    (valid : separated (head :: phases)) : oldestStart (head :: phases) ≤ head.2 := by
  induction phases generalizing head with
  | nil =>
    rcases head with ⟨lo, hi⟩
    simpa [oldestStart, separated] using valid
  | cons next rest ih =>
    rcases head with ⟨lo, hi⟩
    rcases next with ⟨olderLo, olderHi⟩
    simp only [separated] at valid
    simp only [oldestStart]
    have bound := ih (olderLo, olderHi) valid.2.2
    omega

theorem represented_hull (phases : List (Nat × Nat)) (head : Nat × Nat)
    (valid : separated (head :: phases)) :
    representedLength (head :: phases) = head.2 - oldestStart (head :: phases) + 1 := by
  induction phases generalizing head with
  | nil =>
    rcases head with ⟨lo, hi⟩
    simp [representedLength, phaseLength, oldestStart]
  | cons next rest ih =>
    rcases head with ⟨lo, hi⟩
    rcases next with ⟨olderLo, olderHi⟩
    simp only [separated] at valid
    simp only [representedLength, phaseLength, oldestStart]
    have bound := oldest_bound rest (olderLo, olderHi) valid.2.2
    have result := ih (olderLo, olderHi) valid.2.2
    omega

def coveredLength : List (Nat × Nat) → Nat
  | [] => 0
  | phase :: rest => phaseLength phase + coveredLength rest

def gapLength : List (Nat × Nat) → Nat
  | [] => 0
  | [_] => 0
  | phase :: next :: rest => (phase.1 - next.2 - 1) + gapLength (next :: rest)

theorem represented_decomposes (phases : List (Nat × Nat)) :
    representedLength phases = coveredLength phases + gapLength phases := by
  induction phases with
  | nil => simp [representedLength, coveredLength, gapLength]
  | cons head tail ih =>
    cases tail with
    | nil => simp [representedLength, coveredLength, gapLength]
    | cons next rest =>
      simp only [representedLength, coveredLength, gapLength] at ih ⊢
      omega

theorem covered_and_gaps_equal_hull (phases : List (Nat × Nat)) (head : Nat × Nat)
    (valid : separated (head :: phases)) :
    coveredLength (head :: phases) + gapLength (head :: phases) =
      head.2 - oldestStart (head :: phases) + 1 := by
  rw [← represented_decomposes]
  exact represented_hull phases head valid

/-- Enumerate a valid closed interval as distinct integer BP labels. -/
def intervalTicks (lo hi : Nat) : List Nat :=
  (List.range (hi - lo + 1)).map (fun offset => lo + offset)

theorem intervalTicks_membership (lo hi tick : Nat) (valid : lo ≤ hi) :
    tick ∈ intervalTicks lo hi ↔ lo ≤ tick ∧ tick ≤ hi := by
  simp only [intervalTicks, List.mem_map, List.mem_range]
  constructor
  · rintro ⟨offset, bound, equal⟩
    subst tick
    refine ⟨Nat.le_add_right lo offset, ?_⟩
    calc
      lo + offset ≤ lo + (hi - lo) := Nat.add_le_add_left (Nat.le_of_lt_succ bound) lo
      _ = hi := Nat.add_sub_of_le valid
  · rintro ⟨lower, upper⟩
    exact ⟨tick - lo, Nat.lt_succ_of_le (Nat.sub_le_sub_right upper lo),
      Nat.add_sub_of_le lower⟩

theorem intervalTicks_length (lo hi : Nat) :
    (intervalTicks lo hi).length = hi - lo + 1 := by
  simp [intervalTicks]

theorem range_distinct (n : Nat) : (List.range n).Nodup := by
  induction n with
  | zero => simp [List.Nodup]
  | succ n ih =>
    rw [List.range_succ]
    apply List.pairwise_append.mpr
    refine ⟨ih, List.pairwise_singleton _ _, ?_⟩
    intro a membership b singleton
    simp only [List.mem_singleton] at singleton
    subst b
    exact Nat.ne_of_lt (List.mem_range.mp membership)

theorem intervalTicks_distinct (lo hi : Nat) : (intervalTicks lo hi).Nodup := by
  change List.Pairwise (fun a b => a ≠ b) (intervalTicks lo hi)
  rw [intervalTicks, List.pairwise_map]
  apply List.Pairwise.imp (R := fun a b : Nat => a ≠ b)
    (fun unequal equal => unequal (Nat.add_left_cancel equal))
  exact range_distinct _

theorem separated_head_valid (head : Nat × Nat) (tail : List (Nat × Nat))
    (valid : separated (head :: tail)) : head.1 ≤ head.2 := by
  rcases head with ⟨lo, hi⟩
  cases tail with
  | nil => simpa [separated] using valid
  | cons next rest =>
    rcases next with ⟨olderLo, olderHi⟩
    exact (show lo ≤ hi ∧ olderHi + 1 < lo ∧ separated ((olderLo, olderHi) :: rest) from valid).1

theorem separated_tail (head : Nat × Nat) (tail : List (Nat × Nat))
    (valid : separated (head :: tail)) : separated tail := by
  rcases head with ⟨lo, hi⟩
  cases tail with
  | nil => simp [separated]
  | cons next rest =>
    rcases next with ⟨olderLo, olderHi⟩
    exact (show lo ≤ hi ∧ olderHi + 1 < lo ∧ separated ((olderLo, olderHi) :: rest) from valid).2.2

theorem separated_step (head next : Nat × Nat) (tail : List (Nat × Nat))
    (valid : separated (head :: next :: tail)) : next.2 + 1 < head.1 := by
  rcases head with ⟨lo, hi⟩
  rcases next with ⟨olderLo, olderHi⟩
  exact (show lo ≤ hi ∧ olderHi + 1 < lo ∧ separated ((olderLo, olderHi) :: tail) from valid).2.1

theorem separated_member_valid (phases : List (Nat × Nat))
    (valid : separated phases) (item : Nat × Nat) (member : item ∈ phases) :
    item.1 ≤ item.2 := by
  induction phases with
  | nil => simp at member
  | cons head tail ih =>
    simp only [List.mem_cons] at member
    rcases member with equal | rest
    · subst item
      exact separated_head_valid head tail valid
    · exact ih (separated_tail head tail valid) rest

theorem separated_pairwise (phases : List (Nat × Nat)) (valid : separated phases) :
    phases.Pairwise (fun newer older => older.2 + 1 < newer.1) := by
  induction phases with
  | nil => simp
  | cons head tail ih =>
    have tailValid := separated_tail head tail valid
    have tailOrdered := ih tailValid
    apply List.pairwise_cons.mpr
    constructor
    · intro older member
      cases tail with
      | nil => simp at member
      | cons next rest =>
        simp only [List.mem_cons] at member
        rcases member with equal | inRest
        · subst older
          exact separated_step head next rest valid
        · have tailRelation := (List.pairwise_cons.mp tailOrdered).1 older inRest
          have nextValid := separated_head_valid next rest tailValid
          have firstGap := separated_step head next rest valid
          omega
    · exact tailOrdered

def phaseTicks (phases : List (Nat × Nat)) : List Nat :=
  phases.flatMap (fun phase => intervalTicks phase.1 phase.2)

theorem phaseTicks_membership (phases : List (Nat × Nat)) (valid : separated phases)
    (tick : Nat) : tick ∈ phaseTicks phases ↔ support phases tick := by
  rw [phaseTicks, List.mem_flatMap, support_iff_member]
  constructor
  · rintro ⟨phase, member, included⟩
    exact ⟨phase, member,
      (intervalTicks_membership phase.1 phase.2 tick
        (separated_member_valid phases valid phase member)).mp included⟩
  · rintro ⟨phase, member, included⟩
    exact ⟨phase, member,
      (intervalTicks_membership phase.1 phase.2 tick
        (separated_member_valid phases valid phase member)).mpr included⟩

theorem phaseTicks_distinct (phases : List (Nat × Nat)) (valid : separated phases) :
    (phaseTicks phases).Nodup := by
  change List.Pairwise (fun a b => a ≠ b) (phaseTicks phases)
  rw [phaseTicks, List.pairwise_flatMap]
  constructor
  · intro phase _
    exact intervalTicks_distinct phase.1 phase.2
  · apply List.Pairwise.imp_of_mem ?_ (separated_pairwise phases valid)
    intro newer older newerMember olderMember gap x xMember y yMember equal
    have newerBounds := (intervalTicks_membership newer.1 newer.2 x
      (separated_member_valid phases valid newer newerMember)).mp xMember
    have olderBounds := (intervalTicks_membership older.1 older.2 y
      (separated_member_valid phases valid older olderMember)).mp yMember
    omega

theorem phaseTicks_length (phases : List (Nat × Nat)) :
    (phaseTicks phases).length = coveredLength phases := by
  induction phases with
  | nil => simp [phaseTicks, coveredLength]
  | cons head tail ih =>
    simp only [phaseTicks, List.flatMap_cons, List.length_append, intervalTicks_length,
      coveredLength] at ih ⊢
    rw [← ih]
    rfl

/-- Construct the nonempty gaps between phases in reverse order. -/
def gapIntervals : List (Nat × Nat) → List (Nat × Nat)
  | [] => []
  | [_] => []
  | newer :: older :: rest =>
    (older.2 + 1, newer.1 - 1) :: gapIntervals (older :: rest)

theorem gapIntervals_separated (phases : List (Nat × Nat)) (valid : separated phases) :
    separated (gapIntervals phases) := by
  induction phases with
  | nil => simp [gapIntervals, separated]
  | cons head tail ih =>
    cases tail with
    | nil => simp [gapIntervals, separated]
    | cons older rest =>
      have gap := separated_step head older rest valid
      have olderValid := separated_head_valid older rest (separated_tail head (older :: rest) valid)
      cases rest with
      | nil =>
        simp only [gapIntervals, separated]
        omega
      | cons oldest remaining =>
        have tailValid := separated_tail head (older :: oldest :: remaining) valid
        have more := ih tailValid
        have priorGap := separated_step older oldest remaining tailValid
        simp only [gapIntervals, separated] at more ⊢
        refine ⟨?_, ?_, more⟩ <;> omega

theorem gapIntervals_length (phases : List (Nat × Nat)) (valid : separated phases) :
    coveredLength (gapIntervals phases) = gapLength phases := by
  induction phases with
  | nil => simp [gapIntervals, coveredLength, gapLength]
  | cons head tail ih =>
    cases tail with
    | nil => simp [gapIntervals, coveredLength, gapLength]
    | cons older rest =>
      have gap := separated_step head older rest valid
      have tailValid := separated_tail head (older :: rest) valid
      have restLength := ih tailValid
      simp only [gapIntervals, coveredLength, phaseLength, gapLength] at restLength ⊢
      omega

theorem covered_gap_cardinality (phases : List (Nat × Nat)) (head : Nat × Nat)
    (valid : separated (head :: phases)) :
    (phaseTicks (head :: phases)).Nodup ∧
    (phaseTicks (gapIntervals (head :: phases))).Nodup ∧
    (∀ tick, tick ∈ phaseTicks (head :: phases) ↔ support (head :: phases) tick) ∧
    (∀ tick, tick ∈ phaseTicks (gapIntervals (head :: phases)) ↔
      support (gapIntervals (head :: phases)) tick) ∧
    (phaseTicks (head :: phases)).length +
      (phaseTicks (gapIntervals (head :: phases))).length =
      head.2 - oldestStart (head :: phases) + 1 := by
  have gapsValid := gapIntervals_separated (head :: phases) valid
  refine ⟨phaseTicks_distinct _ valid, phaseTicks_distinct _ gapsValid,
    fun tick => phaseTicks_membership _ valid tick,
    fun tick => phaseTicks_membership _ gapsValid tick, ?_⟩
  rw [phaseTicks_length, phaseTicks_length, gapIntervals_length _ valid]
  exact covered_and_gaps_equal_hull phases head valid

def separatedCheck : List (Nat × Nat) → Bool
  | [] => true
  | [(lo, hi)] => decide (lo ≤ hi)
  | (lo, hi) :: (olderLo, olderHi) :: rest =>
    decide (lo ≤ hi ∧ olderHi + 1 < lo) && separatedCheck ((olderLo, olderHi) :: rest)

theorem separatedCheck_sound (phases : List (Nat × Nat))
    (accepted : separatedCheck phases = true) : separated phases := by
  induction phases with
  | nil => simp [separated]
  | cons head tail ih =>
    rcases head with ⟨lo, hi⟩
    cases tail with
    | nil => simpa [separatedCheck, separated] using accepted
    | cons older rest =>
      rcases older with ⟨olderLo, olderHi⟩
      simp only [separatedCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
      exact ⟨accepted.1.1, accepted.1.2, ih accepted.2⟩

def hullLength : List (Nat × Nat) → Nat
  | [] => 0
  | head :: tail => head.2 - oldestStart (head :: tail) + 1

theorem lengths_equal_hull (phases : List (Nat × Nat)) (valid : separated phases) :
    coveredLength phases + gapLength phases = hullLength phases := by
  cases phases with
  | nil => simp [coveredLength, gapLength, hullLength]
  | cons head tail => exact covered_and_gaps_equal_hull tail head valid

def countsCheck (phases reportedGaps : List (Nat × Nat)) (covered gaps hull : Nat) : Bool :=
  separatedCheck phases.reverse &&
    decide (reportedGaps = (gapIntervals phases.reverse).reverse ∧
      covered = coveredLength phases.reverse ∧ gaps = gapLength phases.reverse ∧
      hull = hullLength phases.reverse)

/-- Accepted counts enumerate distinct support and gap labels and sum to the span. -/
theorem countsCheck_sound (phases reportedGaps : List (Nat × Nat))
    (covered gaps hull : Nat) (accepted : countsCheck phases reportedGaps covered gaps hull = true) :
    (phaseTicks phases.reverse).Nodup ∧
    (phaseTicks (gapIntervals phases.reverse)).Nodup ∧
    (∀ tick, tick ∈ phaseTicks phases.reverse ↔ support phases tick) ∧
    (∀ tick, tick ∈ phaseTicks (gapIntervals phases.reverse) ↔ support reportedGaps tick) ∧
    (phaseTicks phases.reverse).length = covered ∧
    (phaseTicks (gapIntervals phases.reverse)).length = gaps ∧ covered + gaps = hull := by
  simp only [countsCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have valid := separatedCheck_sound phases.reverse accepted.1
  have gapsValid := gapIntervals_separated phases.reverse valid
  rcases accepted.2 with ⟨gapIdentity, coveredIdentity, gapCount, hullIdentity⟩
  refine ⟨phaseTicks_distinct _ valid, phaseTicks_distinct _ gapsValid, ?_, ?_, ?_, ?_, ?_⟩
  · intro tick
    rw [phaseTicks_membership _ valid, reverse_support]
  · intro tick
    rw [phaseTicks_membership _ gapsValid, gapIdentity, reverse_support]
  · rw [phaseTicks_length, coveredIdentity]
  · rw [phaseTicks_length, gapIntervals_length _ valid, gapCount]
  · rw [coveredIdentity, gapCount, hullIdentity]
    exact lengths_equal_hull phases.reverse valid

end Pollenomics.SeadGapCardinality
