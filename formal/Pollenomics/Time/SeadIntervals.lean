import Lean

namespace Pollenomics.SeadIntervals

/-- A closed integer BP interval represents support, not occupation. -/
def covers (lo hi x : Nat) : Prop := lo ≤ x ∧ x ≤ hi

def support : List (Nat × Nat) → Nat → Prop
  | [], _ => False
  | (lo, hi) :: rest, x => covers lo hi x ∨ support rest x

def push (interval : Nat × Nat) : List (Nat × Nat) → List (Nat × Nat)
  | [] => [interval]
  | (lo, hi) :: rest =>
    if interval.1 ≤ hi + 1 then (lo, max hi interval.2) :: rest
    else interval :: (lo, hi) :: rest

theorem adjacent_union (a b c d x : Nat)
    (ordered : a ≤ c) (connected : c ≤ b + 1) :
    covers a b x ∨ covers c d x ↔ covers a (max b d) x := by
  simp only [covers]
  constructor
  · rintro (⟨left, right⟩ | ⟨left, right⟩)
    · exact ⟨left, Nat.le_trans right (Nat.le_max_left b d)⟩
    · exact ⟨by omega, Nat.le_trans right (Nat.le_max_right b d)⟩
  · rintro ⟨lower, upper⟩
    by_cases within : x ≤ b
    · exact Or.inl ⟨lower, within⟩
    · right
      refine ⟨?_, ?_⟩
      · omega
      · by_cases order : b ≤ d
        · simpa [Nat.max_eq_right order] using upper
        · have reverse : d ≤ b := by omega
          have impossible : x ≤ b := by simpa [Nat.max_eq_left reverse] using upper
          exact False.elim (within impossible)

theorem push_sound (a b c d x : Nat) (rest : List (Nat × Nat)) (ordered : a ≤ c) :
    support (push (c, d) ((a, b) :: rest)) x ↔
      support ((a, b) :: rest) x ∨ covers c d x := by
  simp only [push, support]
  split
  · rename_i connected
    have h := adjacent_union a b c d x ordered connected
    simp only [support]
    constructor
    · intro result
      rcases result with merged | tail
      · rcases h.mpr merged with left | right
        · exact Or.inl (Or.inl left)
        · exact Or.inr right
      · exact Or.inl (Or.inr tail)
    · intro result
      rcases result with (left | tail) | right
      · exact Or.inl (h.mp (Or.inl left))
      · exact Or.inr tail
      · exact Or.inl (h.mp (Or.inr right))
  · simp only [support]
    constructor
    · intro result
      rcases result with right | left | tail
      · exact Or.inr right
      · exact Or.inl (Or.inl left)
      · exact Or.inl (Or.inr tail)
    · intro result
      rcases result with (left | tail) | right
      · exact Or.inr (Or.inl left)
      · exact Or.inr (Or.inr tail)
      · exact Or.inl right

def before (acc : List (Nat × Nat)) (next : Nat) : Prop :=
  match acc with
  | [] => True
  | (lo, _) :: _ => lo ≤ next

def orderedFrom (lower : Nat) : List (Nat × Nat) → Prop
  | [] => True
  | (lo, _) :: rest => lower ≤ lo ∧ orderedFrom lo rest

/-- The accumulator is reversed so the current phase stays at the head. -/
def coalesceFrom : List (Nat × Nat) → List (Nat × Nat) → List (Nat × Nat)
  | acc, [] => acc
  | acc, item :: rest => coalesceFrom (push item acc) rest

theorem push_preserves_support (acc : List (Nat × Nat)) (item : Nat × Nat)
    (x : Nat) (h : before acc item.1) :
    support (push item acc) x ↔ support acc x ∨ covers item.1 item.2 x := by
  cases acc with
  | nil => simp [push, support]
  | cons head tail =>
    rcases head with ⟨lo, hi⟩
    rcases item with ⟨start, stop⟩
    exact push_sound lo hi start stop x tail h

theorem push_before (acc : List (Nat × Nat)) (item : Nat × Nat)
    (h : before acc item.1) : before (push item acc) item.1 := by
  cases acc with
  | nil => simp [push, before]
  | cons head tail =>
    rcases head with ⟨lo, hi⟩
    rcases item with ⟨start, stop⟩
    simp only [before] at h
    simp only [push]
    split <;> simp_all [before]

theorem coalesceFrom_preserves (items : List (Nat × Nat)) (acc : List (Nat × Nat))
    (lower x : Nat) (order : orderedFrom lower items) (bound : before acc lower) :
    support (coalesceFrom acc items) x ↔ support acc x ∨ support items x := by
  induction items generalizing acc lower with
  | nil => simp [coalesceFrom, support]
  | cons item rest ih =>
    rcases item with ⟨start, stop⟩
    simp only [orderedFrom] at order
    have boundStart : before acc start := by
      cases acc with
      | nil => simp [before]
      | cons head tail =>
        rcases head with ⟨lo, hi⟩
        simp only [before] at bound ⊢
        omega
    have newBound := push_before acc (start, stop) boundStart
    have step := push_preserves_support acc (start, stop) x boundStart
    have next := ih (push (start, stop) acc) start order.2 newBound
    simp only [coalesceFrom, support]
    constructor
    · intro result
      rcases next.mp result with prev | tail
      · rcases step.mp prev with old | curr
        · exact Or.inl old
        · exact Or.inr (Or.inl curr)
      · exact Or.inr (Or.inr tail)
    · intro result
      apply next.mpr
      rcases result with old | curr | tail
      · exact Or.inl (step.mpr (Or.inl old))
      · exact Or.inl (step.mpr (Or.inr curr))
      · exact Or.inr tail

theorem coalesce_preserves (items : List (Nat × Nat)) (x : Nat)
    (order : orderedFrom 0 items) :
    support (coalesceFrom [] items) x ↔ support items x := by
  simpa [before, support] using coalesceFrom_preserves items [] 0 x order (by simp [before])

theorem support_iff_member (items : List (Nat × Nat)) (x : Nat) :
    support items x ↔ ∃ item ∈ items, covers item.1 item.2 x := by
  induction items with
  | nil => simp [support]
  | cons item rest ih =>
    rcases item with ⟨lo, hi⟩
    simp [support, ih]

theorem reverse_support (items : List (Nat × Nat)) (x : Nat) :
    support items.reverse x ↔ support items x := by
  simp only [support_iff_member, List.mem_reverse]

theorem coalesced_support (items : List (Nat × Nat)) (x : Nat)
    (order : orderedFrom 0 items) :
    support (coalesceFrom [] items).reverse x ↔ support items x := by
  rw [reverse_support]
  exact coalesce_preserves items x order

/-- In reverse order, each valid phase has a positive gap from its predecessor. -/
def separated : List (Nat × Nat) → Prop
  | [] => True
  | [(lo, hi)] => lo ≤ hi
  | (lo, hi) :: (olderLo, olderHi) :: rest =>
      lo ≤ hi ∧ olderHi + 1 < lo ∧ separated ((olderLo, olderHi) :: rest)

theorem push_separated (acc : List (Nat × Nat)) (start stop : Nat)
    (valid : start ≤ stop) (invariant : separated acc) :
    separated (push (start, stop) acc) := by
  cases acc with
  | nil => simpa [push, separated] using valid
  | cons head tail =>
    rcases head with ⟨lo, hi⟩
    cases tail with
    | nil =>
      simp only [separated] at invariant
      simp only [push]
      split
      · simp only [separated]
        exact Nat.le_trans invariant (Nat.le_max_left hi stop)
      · simp only [separated]
        exact ⟨valid, by omega, invariant⟩
    | cons next rest =>
      rcases next with ⟨olderLo, olderHi⟩
      simp only [separated] at invariant
      simp only [push]
      split
      · simp only [separated]
        exact ⟨Nat.le_trans invariant.1 (Nat.le_max_left hi stop),
          invariant.2.1, invariant.2.2⟩
      · simp only [separated]
        refine ⟨valid, ?_, invariant⟩
        omega

def validIntervals : List (Nat × Nat) → Prop
  | [] => True
  | (lo, hi) :: rest => lo ≤ hi ∧ validIntervals rest

theorem coalesceFrom_separated (items : List (Nat × Nat)) (acc : List (Nat × Nat))
    (valid : validIntervals items) (invariant : separated acc) :
    separated (coalesceFrom acc items) := by
  induction items generalizing acc with
  | nil => simpa [coalesceFrom] using invariant
  | cons item rest ih =>
    rcases item with ⟨start, stop⟩
    simp only [validIntervals] at valid
    simp only [coalesceFrom]
    exact ih (push (start, stop) acc) valid.2 (push_separated acc start stop valid.1 invariant)

theorem coalesced_separated (items : List (Nat × Nat)) (valid : validIntervals items) :
    separated (coalesceFrom [] items) := by
  exact coalesceFrom_separated items [] valid (by simp [separated])

theorem coalesced_window_support (items : List (Nat × Nat)) (lower upper : Nat)
    (order : orderedFrom 0 items) :
    (∃ tick, lower ≤ tick ∧ tick ≤ upper ∧ support (coalesceFrom [] items).reverse tick) ↔
    (∃ tick, lower ≤ tick ∧ tick ≤ upper ∧ support items tick) := by
  constructor <;> rintro ⟨tick, low, high, covered⟩
  · exact ⟨tick, low, high, (coalesced_support items tick order).mp covered⟩
  · exact ⟨tick, low, high, (coalesced_support items tick order).mpr covered⟩

def orderedCheck (lower : Nat) : List (Nat × Nat) → Bool
  | [] => true
  | (lo, _) :: rest => decide (lower ≤ lo) && orderedCheck lo rest

theorem orderedCheck_sound (items : List (Nat × Nat)) (lower : Nat)
    (accepted : orderedCheck lower items = true) : orderedFrom lower items := by
  induction items generalizing lower with
  | nil => simp [orderedFrom]
  | cons item rest ih =>
    rcases item with ⟨lo, hi⟩
    simp only [orderedCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
    exact ⟨accepted.1, ih lo accepted.2⟩

def candidateCheck (items phases : List (Nat × Nat)) : Bool :=
  orderedCheck 0 items && decide (phases = (coalesceFrom [] items).reverse)

theorem candidateCheck_window_sound (items phases : List (Nat × Nat))
    (lo hi : Nat) (accepted : candidateCheck items phases = true) :
    (∃ tick, lo ≤ tick ∧ tick ≤ hi ∧ support phases tick) ↔
    (∃ tick, lo ≤ tick ∧ tick ≤ hi ∧ support items tick) := by
  simp only [candidateCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  rw [accepted.2]
  exact coalesced_window_support items lo hi (orderedCheck_sound items 0 accepted.1)

def validCheck : List (Nat × Nat) → Bool
  | [] => true
  | (lo, hi) :: rest => decide (lo ≤ hi) && validCheck rest

theorem validCheck_sound (items : List (Nat × Nat))
    (accepted : validCheck items = true) : validIntervals items := by
  induction items with
  | nil => simp [validIntervals]
  | cons item rest ih =>
    rcases item with ⟨lo, hi⟩
    simp only [validCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
    exact ⟨accepted.1, ih accepted.2⟩

def phasesCheck (items phases : List (Nat × Nat)) : Bool :=
  validCheck items && candidateCheck items phases

/-- Accepted phases preserve every integer-window query and keep positive gaps. -/
theorem phasesCheck_sound (items phases : List (Nat × Nat)) (lo hi : Nat)
    (accepted : phasesCheck items phases = true) :
    separated phases.reverse ∧
    ((∃ tick, lo ≤ tick ∧ tick ≤ hi ∧ support phases tick) ↔
     (∃ tick, lo ≤ tick ∧ tick ≤ hi ∧ support items tick)) := by
  simp only [phasesCheck, Bool.and_eq_true] at accepted
  have candidate := accepted.2
  have window := candidateCheck_window_sound items phases lo hi candidate
  simp only [candidateCheck, Bool.and_eq_true, decide_eq_true_eq] at candidate
  constructor
  · rw [candidate.2, List.reverse_reverse]
    exact coalesced_separated items (validCheck_sound items accepted.1)
  · exact window

/-- Accepted coalesced phases preserve membership of every integer year. -/
theorem phasesCheck_pointwise (items phases : List (Nat × Nat))
    (accepted : phasesCheck items phases = true) (tick : Nat) :
    support phases tick ↔ support items tick := by
  simp only [phasesCheck, Bool.and_eq_true, candidateCheck, decide_eq_true_eq] at accepted
  rw [accepted.2.2]
  exact coalesced_support items tick (orderedCheck_sound items 0 accepted.2.1)

end Pollenomics.SeadIntervals
