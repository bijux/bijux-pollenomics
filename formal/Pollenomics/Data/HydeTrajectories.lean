import Lean

namespace Pollenomics.HydeTrajectories
/-- A strict-fall score and its scenario trace, ordered newest first. -/
structure Candidate where
  score : Nat
  trace : List Nat
  deriving DecidableEq, Lean.ToJson

/-- Choose a highest-scoring candidate, retaining one attaining trace. -/
def best (current : Candidate) : List Candidate → Candidate
  | [] => current
  | x :: xs => best (if current.score ≥ x.score then current else x) xs

theorem best_sound (xs : List Candidate) (current : Candidate) :
    best current xs ∈ current :: xs ∧ ∀ x ∈ current :: xs, x.score ≤ (best current xs).score := by
  induction xs generalizing current with
  | nil => simp [best]
  | cons a xs ih =>
    by_cases h : current.score ≥ a.score
    · simp only [best, if_pos h]
      have hi := ih current
      constructor
      · simp only [List.mem_cons] at *
        rcases hi.1 with heq | heq
        · exact Or.inl heq
        · exact Or.inr (Or.inr heq)
      · intro x hx
        simp only [List.mem_cons] at hx
        rcases hx with rfl | rfl | hx
        · exact hi.2 x (by simp)
        · exact Nat.le_trans h (hi.2 current (by simp))
        · exact hi.2 x (by simp [hx])
    · simp only [best, if_neg h]
      have hi := ih a
      constructor
      · simp only [List.mem_cons] at *
        rcases hi.1 with heq | heq
        · exact Or.inr (Or.inl heq)
        · exact Or.inr (Or.inr heq)
      · intro x hx
        simp only [List.mem_cons] at hx
        rcases hx with rfl | rfl | hx
        · have := hi.2 a (by simp); omega
        · exact hi.2 x (by simp)
        · exact hi.2 x (by simp [hx])
structure Row (α : Type) where
  values : List α
  deriving Lean.FromJson

variable {α : Type} [Inhabited α] [LT α] [DecidableRel (fun a b : α => a < b)]

/-- Lookup is total; callers must admit only rows with the declared scenario axis. -/
def value (row : Row α) (scenario : Nat) : α :=
  row.values[scenario]?.getD default

def extend (previous : Candidate) (previousValue currentValue : α) (scenario : Nat) : Candidate :=
  ⟨previous.score + if previousValue > currentValue then 1 else 0, scenario :: previous.trace⟩

/-- The finite-scenario recurrence with at most the supplied switch budget. -/
def solve (choices : List Nat) (rows : List (Row α)) (scenario budget : Nat) : Candidate :=
  match rows with
  | [] => ⟨0, []⟩
  | [_] => ⟨0, [scenario]⟩
  | current :: prior :: rest =>
    let same := extend (solve choices (prior :: rest) scenario budget)
      (value prior scenario) (value current scenario) scenario
    let alternatives := if budget = 0 then [] else
      (choices.filter (· != scenario)).map fun earlier =>
        extend (solve choices (prior :: rest) earlier (budget - 1))
          (value prior earlier) (value current scenario) scenario
    best same alternatives
termination_by structural rows


/-- Exhaustive histories for the same terminal scenario and switch budget. -/
def histories (choices : List Nat) (rows : List (Row α)) (scenario budget : Nat) : List Candidate :=
  match rows with
  | [] => [⟨0, []⟩]
  | [_] => [⟨0, [scenario]⟩]
  | current :: prior :: rest =>
    let same := (histories choices (prior :: rest) scenario budget).map fun candidate =>
      extend candidate (value prior scenario) (value current scenario) scenario
    let alternatives := if budget = 0 then [] else
      (choices.filter (· != scenario)).flatMap fun earlier =>
        (histories choices (prior :: rest) earlier (budget - 1)).map fun candidate =>
          extend candidate (value prior earlier) (value current scenario) scenario
    same ++ alternatives
termination_by structural rows


theorem solve_member (choices : List Nat) (rows : List (Row α)) (scenario budget : Nat) :
    solve choices rows scenario budget ∈ histories choices rows scenario budget := by
  induction rows, scenario, budget using (solve.induct (α := α) choices) with
  | case1 => simp [solve, histories]
  | case2 => simp [solve, histories]
  | case3 s k current prior rest ihSame ihOther =>
    rw [solve.eq_3, histories.eq_3]
    have h := (best_sound
      (if k = 0 then [] else
        (List.filter (fun x => x != s) choices).map fun earlier =>
          extend (solve choices (prior :: rest) earlier (k - 1)) (value prior earlier) (value current s) s)
      (extend (solve choices (prior :: rest) s k) (value prior s) (value current s) s)).1
    simp only [List.mem_cons] at h
    rcases h with same | alternate
    · apply List.mem_append_left
      apply List.mem_map.mpr
      exact ⟨solve choices (prior :: rest) s k, ihSame, same.symm⟩
    · apply List.mem_append_right
      by_cases hk : k = 0
      · simp [hk] at alternate
      · simp only [hk, ↓reduceIte] at alternate ⊢
        obtain ⟨earlier, hearlier, heq⟩ := List.mem_map.mp alternate
        apply List.mem_flatMap.mpr
        refine ⟨earlier, hearlier, ?_⟩
        apply List.mem_map.mpr
        exact ⟨solve choices (prior :: rest) earlier (k - 1), ihOther earlier, heq⟩

theorem solve_optimal (choices : List Nat) (rows : List (Row α)) (scenario budget : Nat) :
    ∀ candidate ∈ histories choices rows scenario budget, candidate.score ≤ (solve choices rows scenario budget).score := by
  induction rows, scenario, budget using (solve.induct (α := α) choices) with
  | case1 => simp [solve, histories]
  | case2 => simp [solve, histories]
  | case3 s k current prior rest ihSame ihOther =>
    intro candidate hc
    rw [histories.eq_3] at hc
    rw [solve.eq_3]
    have hbest := (best_sound
      (if k = 0 then [] else
        (List.filter (fun x => x != s) choices).map fun earlier =>
          extend (solve choices (prior :: rest) earlier (k - 1)) (value prior earlier) (value current s) s)
      (extend (solve choices (prior :: rest) s k) (value prior s) (value current s) s)).2
    rcases List.mem_append.mp hc with same | alternate
    · obtain ⟨earlier, hearlier, rfl⟩ := List.mem_map.mp same
      have hprev := ihSame earlier hearlier
      have hnext := hbest
        (extend (solve choices (prior :: rest) s k) (value prior s) (value current s) s)
        (by simp)
      simp only [extend] at *
      omega
    · by_cases hk : k = 0
      · simp [hk] at alternate
      · simp only [hk, ↓reduceIte] at alternate
        obtain ⟨earlier, hearlier, hmem⟩ := List.mem_flatMap.mp alternate
        obtain ⟨path, hpath, rfl⟩ := List.mem_map.mp hmem
        have hprev := ihOther earlier path hpath
        have hnext := hbest
          (extend (solve choices (prior :: rest) earlier (k - 1)) (value prior earlier) (value current s) s)
          (by simp only [List.mem_cons, hk, ↓reduceIte]; right; exact List.mem_map.mpr ⟨earlier, hearlier, rfl⟩)
        simp only [extend] at *
        omega

def traceFalls (rows : List (Row α)) (trace : List Nat) : Nat :=
  match rows, trace with
  | current :: prior :: rest, s :: earlier :: tail =>
      (if value prior earlier > value current s then 1 else 0) +
        traceFalls (prior :: rest) (earlier :: tail)
  | _, _ => 0
termination_by structural rows

def traceSwitches : List Nat → Nat
  | s :: earlier :: tail => (if s = earlier then 0 else 1) + traceSwitches (earlier :: tail)
  | _ => 0


theorem histories_head (choices : List Nat) (rows : List (Row α)) (s k : Nat)
    (nonempty : rows ≠ []) (c : Candidate) (h : c ∈ histories choices rows s k) :
    ∃ tail, c.trace = s :: tail := by
  cases rows with
  | nil => contradiction
  | cons current rest =>
    cases rest with
    | nil =>
      simp [histories] at h
      subst c
      exact ⟨[], rfl⟩
    | cons prior rest =>
      rw [histories.eq_3] at h
      rcases List.mem_append.mp h with same | different
      · obtain ⟨prev, _, rfl⟩ := List.mem_map.mp same
        exact ⟨prev.trace, rfl⟩
      · by_cases hk : k = 0
        · simp [hk] at different
        · simp only [hk, ↓reduceIte] at different
          obtain ⟨earlier, _, hm⟩ := List.mem_flatMap.mp different
          obtain ⟨prev, _, rfl⟩ := List.mem_map.mp hm
          exact ⟨prev.trace, rfl⟩

theorem histories_sound (choices : List Nat) (rows : List (Row α)) (s k : Nat) :
    ∀ c ∈ histories choices rows s k,
      c.score = traceFalls rows c.trace ∧ c.trace.length = rows.length ∧ traceSwitches c.trace ≤ k := by
  induction rows, s, k using (histories.induct (α := α) choices) with
  | case1 => simp [histories, traceFalls, traceSwitches]
  | case2 => simp [histories, traceFalls, traceSwitches]
  | case3 s k current prior rest ihSame ihOther =>
    intro c hc
    rw [histories.eq_3] at hc
    rcases List.mem_append.mp hc with same | different
    · obtain ⟨prev, hp, rfl⟩ := List.mem_map.mp same
      have h := ihSame prev hp
      obtain ⟨tail, ht⟩ := histories_head choices (prior :: rest) s k (by simp) prev hp
      simp [extend, ht, traceFalls, traceSwitches] at h ⊢
      constructor
      · omega
      · constructor <;> omega
    · by_cases hk : k = 0
      · simp [hk] at different
      · simp only [hk, ↓reduceIte] at different
        obtain ⟨earlier, hearlier, hm⟩ := List.mem_flatMap.mp different
        obtain ⟨prev, hp, rfl⟩ := List.mem_map.mp hm
        have h := ihOther earlier prev hp
        obtain ⟨tail, ht⟩ := histories_head choices (prior :: rest) earlier (k-1) (by simp) prev hp
        have hne : earlier ≠ s := by
          have := (List.mem_filter.mp hearlier).2
          simpa using this
        simp [extend, ht, traceFalls, traceSwitches, Ne.symm hne] at h ⊢
        constructor
        · omega
        · constructor <;> omega

attribute [-simp] Nat.add_eq_right Nat.right_eq_add in
theorem histories_complete (choices : List Nat) (rows : List (Row α)) (s k : Nat)
    (trace : List Nat) (nonempty : rows ≠ [])
    (lengths : trace.length = rows.length) (first : trace.head? = some s)
    (members : ∀ x ∈ trace, x ∈ choices) (budget : traceSwitches trace ≤ k) :
    (⟨traceFalls rows trace, trace⟩ : Candidate) ∈ histories choices rows s k := by
  induction rows, s, k using (histories.induct (α := α) choices) generalizing trace with
  | case1 => contradiction
  | case2 s k row =>
    cases trace with
    | nil => simp at lengths
    | cons x tail =>
      simp only [List.head?_cons, Option.some.injEq] at first
      subst x
      cases tail with
      | nil => simp [histories, traceFalls]
      | cons y tail => simp at lengths
  | case3 s k current prior rest ihSame ihOther =>
    cases trace with
    | nil => simp at lengths
    | cons x tail =>
      simp only [List.head?_cons, Option.some.injEq] at first
      subst x
      cases tail with
      | nil => simp at lengths
      | cons earlier tail =>
        have tailLength : (earlier :: tail).length = (prior :: rest).length := by simp at lengths ⊢; omega
        have tailMembers : ∀ x ∈ earlier :: tail, x ∈ choices := by
          intro x hx
          apply members x
          simp [hx]
        by_cases heq : earlier = s
        · subst earlier
          have tailBudget : traceSwitches (s :: tail) ≤ k := by simpa [traceSwitches] using budget
          have hprev := ihSame (s :: tail) (by simp) tailLength rfl tailMembers tailBudget
          rw [histories.eq_3]
          apply List.mem_append_left
          apply List.mem_map.mpr
          refine ⟨⟨traceFalls (prior :: rest) (s :: tail), s :: tail⟩, hprev, ?_⟩
          simp [extend, traceFalls, Nat.add_comm]
        · have hk : k ≠ 0 := by
            simp [traceSwitches, Ne.symm heq] at budget
            omega
          have tailBudget : traceSwitches (earlier :: tail) ≤ k - 1 := by
            simp [traceSwitches, Ne.symm heq] at budget
            omega
          have hprev := ihOther earlier (earlier :: tail) (by simp) tailLength rfl tailMembers tailBudget
          rw [histories.eq_3]
          apply List.mem_append_right
          simp only [hk, ↓reduceIte]
          apply List.mem_flatMap.mpr
          refine ⟨earlier, ?_, ?_⟩
          · apply List.mem_filter.mpr
            exact ⟨members earlier (by simp), by simpa using heq⟩
          · apply List.mem_map.mpr
            refine ⟨⟨traceFalls (prior :: rest) (earlier :: tail), earlier :: tail⟩, hprev, ?_⟩
            simp [extend, traceFalls, Nat.add_comm]

theorem histories_choices (choices : List Nat) (rows : List (Row α)) (s k : Nat)
    (selected : s ∈ choices) :
    ∀ c ∈ histories choices rows s k, ∀ x ∈ c.trace, x ∈ choices := by
  induction rows, s, k using (histories.induct (α := α) choices) with
  | case1 => simp [histories]
  | case2 => simp [histories, selected]
  | case3 s k current prior rest ihSame ihOther =>
    intro c hc x hx
    rw [histories.eq_3] at hc
    rcases List.mem_append.mp hc with same | different
    · obtain ⟨prev, hp, rfl⟩ := List.mem_map.mp same
      simp only [extend, List.mem_cons] at hx
      rcases hx with heq | hx
      · exact heq ▸ selected
      · exact ihSame selected prev hp x hx
    · by_cases hk : k = 0
      · simp [hk] at different
      · simp only [hk, ↓reduceIte] at different
        obtain ⟨earlier, hearlier, hm⟩ := List.mem_flatMap.mp different
        obtain ⟨prev, hp, rfl⟩ := List.mem_map.mp hm
        simp only [extend, List.mem_cons] at hx
        rcases hx with heq | hx
        · exact heq ▸ selected
        · exact ihOther earlier (List.mem_filter.mp hearlier).1 prev hp x hx


/-- For nonempty tables and a selected final scenario, recurrence traceback attains the best feasible strict-fall count. Rows and trace are newest first. -/
theorem solve_correct (choices : List Nat) (rows : List (Row α)) (s k : Nat)
    (nonempty : rows ≠ []) (selected : s ∈ choices) :
    let winner := solve choices rows s k
    winner.score = traceFalls rows winner.trace ∧
    winner.trace.length = rows.length ∧
    traceSwitches winner.trace ≤ k ∧
    (∀ x ∈ winner.trace, x ∈ choices) ∧
    winner.trace.head? = some s ∧
    (∀ trace : List Nat, trace.length = rows.length → trace.head? = some s →
      (∀ x ∈ trace, x ∈ choices) → traceSwitches trace ≤ k →
      traceFalls rows trace ≤ winner.score) := by
  have member := solve_member choices rows s k
  have sound := histories_sound choices rows s k _ member
  have choice := histories_choices choices rows s k selected _ member
  obtain ⟨tail, head⟩ := histories_head choices rows s k nonempty _ member
  refine ⟨sound.1, sound.2.1, sound.2.2, choice, ?_, ?_⟩
  · simp [head]
  · intro trace hlength hfirst hmembers hbudget
    have h := histories_complete choices rows s k trace nonempty hlength hfirst hmembers hbudget
    exact solve_optimal choices rows s k _ h
end Pollenomics.HydeTrajectories
