import Pollenomics.Time.SeadCoverageCredit
open Pollenomics.SeadPhaseSplit Pollenomics.SeadClaimWithdrawal Pollenomics.SeadCoverageCredit Pollenomics.SeadGapCardinality
namespace Pollenomics.SeadGroupedCredit
abbrev Interval := Nat × Nat
abbrev Group := Nat × Interval

def covers (tick : Nat) (interval : Interval) : Bool :=
  decide (interval.1 ≤ tick ∧ tick ≤ interval.2)

def expand (groups : List Group) : List Interval :=
  groups.flatMap fun (n, interval) => List.replicate n interval

def count (tick : Nat) (intervals : List Interval) : Nat :=
  (intervals.filter (covers tick)).length

def groupedCount (tick : Nat) (groups : List Group) : Nat :=
  (groups.map fun (n, interval) => if covers tick interval then n else 0).sum

theorem count_replicate (tick : Nat) (interval : Interval) (n : Nat) :
    count tick (List.replicate n interval) = if covers tick interval then n else 0 := by
  induction n with
  | zero => simp only [List.replicate_zero, count, List.filter_nil, List.length_nil, ite_self]
  | succ n ih =>
    by_cases h : covers tick interval = true
    · simp only [List.replicate_succ, count, List.filter_cons, h,
        ↓reduceIte, List.length_cons] at ih ⊢
      exact congrArg Nat.succ ih
    · have hfalse : covers tick interval = false := by cases v : covers tick interval <;> simp_all
      simp only [List.replicate_succ, count, List.filter_cons, hfalse, Bool.false_eq_true,
        ↓reduceIte] at ih ⊢
      exact ih

theorem expand_count (tick : Nat) (groups : List Group) :
    count tick (expand groups) = groupedCount tick groups := by
  induction groups with
  | nil => rfl
  | cons group rest ih =>
    obtain ⟨n, interval⟩ := group
    simp only [expand, List.flatMap_cons, count, List.filter_append, List.length_append,
      groupedCount, List.map_cons, List.sum_cons] at ih ⊢
    rw [ih]
    change count tick (List.replicate n interval) + groupedCount tick rest = _
    rw [count_replicate]
    rfl
theorem source_count (tick : Nat) (roster : List (Nat × Nat × Nat)) :
    count tick (sourceIntervals roster) = (supporterIds roster tick).length := by
  induction roster with
  | nil => rfl
  | cons claim rest ih =>
    obtain ⟨id, lo, hi⟩ := claim
    by_cases included : lo ≤ tick ∧ tick ≤ hi
    · simp [count, sourceIntervals, supporterIds, covers, included] at ih ⊢
      exact ih
    · simp [count, sourceIntervals, supporterIds, covers, included] at ih ⊢
      exact ih

theorem source_member (tick id lo hi : Nat) (roster : List (Nat × Nat × Nat))
    (distinct : (roster.map (fun c => c.1)).Nodup) (member : (id, lo, hi) ∈ roster) :
    id ∈ supporterIds roster tick ↔ covers tick (lo, hi) = true := by
  rw [supporter_membership]
  simp only [covers, decide_eq_true_eq]
  constructor
  · rintro ⟨claim, present, same, lower, upper⟩
    have eq := roster_unique roster distinct claim (id, lo, hi) present member same
    cases eq
    exact ⟨lower, upper⟩
  · rintro ⟨lower, upper⟩
    exact ⟨(id, lo, hi), member, rfl, lower, upper⟩

def expandedCredit (denom : Nat) (ticks : List Nat) (interval : Interval)
    (groups : List Group) : Nat :=
  (ticks.map fun tick => if covers tick interval then denom / count tick (expand groups) else 0).sum

def groupedCredit (denom : Nat) (ticks : List Nat) (interval : Interval)
    (groups : List Group) : Nat :=
  (ticks.map fun tick => if covers tick interval then denom / groupedCount tick groups else 0).sum

theorem source_claim_credit (id lo hi denom : Nat) (phases : List (Nat × Nat))
    (roster : List (Nat × Nat × Nat)) (groups : List Group)
    (distinct : (roster.map (fun c => c.1)).Nodup) (member : (id, lo, hi) ∈ roster)
    (same : expand groups = sourceIntervals roster) :
    claimCredit id (coverageRows roster phases denom) =
      expandedCredit denom (phaseTicks phases.reverse) (lo, hi) groups := by
  unfold claimCredit coverageRows expandedCredit
  simp only [List.map_map]
  apply congrArg List.sum
  apply List.map_congr_left
  intro tick _
  have equiv := source_member tick id lo hi roster distinct member
  have countEq : count tick (expand groups) = (supporterIds roster tick).length := by
    rw [same, source_count]
  rw [countEq]
  by_cases present : id ∈ supporterIds roster tick
  · have yes := equiv.mp present
    simp [present, yes]
  · have no : covers tick (lo, hi) = false := by
      cases h : covers tick (lo, hi) with
      | false => rfl
      | true => exact False.elim (present (equiv.mpr h))
    simp [present, no]

theorem credit_preserved (denom : Nat) (ticks : List Nat) (interval : Interval)
    (groups : List Group) :
    expandedCredit denom ticks interval groups = groupedCredit denom ticks interval groups := by
  simp only [expandedCredit, groupedCredit, expand_count]

theorem sum_replicate (n value : Nat) : (List.replicate n value).sum = n * value := by
  induction n with
  | zero => simp
  | succ n ih => simp only [List.replicate_succ, List.sum_cons, ih, Nat.succ_mul]; omega

theorem group_total_preserved (n denom : Nat) (ticks : List Nat) (interval : Interval)
    (groups : List Group) :
    (List.replicate n (expandedCredit denom ticks interval groups)).sum =
      n * groupedCredit denom ticks interval groups := by
  rw [sum_replicate, credit_preserved]
theorem source_grouped_claim_credit (id lo hi denom : Nat) (phases : List (Nat × Nat))
    (roster : List (Nat × Nat × Nat)) (groups : List Group)
    (distinct : (roster.map (fun c => c.1)).Nodup) (member : (id, lo, hi) ∈ roster)
    (same : expand groups = sourceIntervals roster) :
    claimCredit id (coverageRows roster phases denom) =
      groupedCredit denom (phaseTicks phases.reverse) (lo, hi) groups := by
  rw [source_claim_credit id lo hi denom phases roster groups distinct member same,
      credit_preserved]

theorem source_grouped_total (n id lo hi denom : Nat) (phases : List (Nat × Nat))
    (roster : List (Nat × Nat × Nat)) (groups : List Group)
    (distinct : (roster.map (fun c => c.1)).Nodup) (member : (id, lo, hi) ∈ roster)
    (same : expand groups = sourceIntervals roster) :
    (List.replicate n (claimCredit id (coverageRows roster phases denom))).sum =
      n * groupedCredit denom (phaseTicks phases.reverse) (lo, hi) groups := by
  rw [source_claim_credit id lo hi denom phases roster groups distinct member same,
      group_total_preserved]

/-- Sum actual same-bound source claims using the grouped per-claim credit. -/
theorem source_grouped_ids_total (ids : List Nat) (lo hi denom : Nat)
    (phases : List (Nat × Nat)) (roster : List (Nat × Nat × Nat)) (groups : List Group)
    (distinct : (roster.map (fun c => c.1)).Nodup)
    (members : ∀ id ∈ ids, (id, lo, hi) ∈ roster)
    (same : expand groups = sourceIntervals roster) :
    (ids.map (fun id => claimCredit id (coverageRows roster phases denom))).sum =
      ids.length * groupedCredit denom (phaseTicks phases.reverse) (lo, hi) groups := by
  induction ids with
  | nil => simp
  | cons id rest ih =>
    have first : (id, lo, hi) ∈ roster := members id (by simp)
    have remaining : ∀ x ∈ rest, (x, lo, hi) ∈ roster := by
      intro x hx
      exact members x (by simp [hx])
    simp only [List.map_cons, List.sum_cons, List.length_cons, Nat.succ_mul]
    rw [source_grouped_claim_credit id lo hi denom phases roster groups distinct first same,
      ih remaining]
    omega

def groupedCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported totals : List Nat) (groups : List Group) : Bool :=
  sourceCreditCheck roster phases denom reported &&
    decide (expand groups = sourceIntervals roster) &&
    groups.all (fun g => decide (0 < g.1 ∧ g.2.1 ≤ g.2.2)) &&
    decide (totals = groups.map (fun g => g.1 * groupedCredit denom (phaseTicks phases.reverse) g.2 groups))

theorem groupedCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported totals : List Nat) (groups : List Group)
    (accepted : groupedCheck roster phases denom reported totals groups = true) :
    expand groups = sourceIntervals roster ∧
    totals = groups.map (fun g => g.1 * groupedCredit denom (phaseTicks phases.reverse) g.2 groups) ∧
    (∀ id lo hi, (id, lo, hi) ∈ roster →
      claimCredit id (coverageRows roster phases denom) =
        groupedCredit denom (phaseTicks phases.reverse) (lo, hi) groups) := by
  simp only [groupedCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have same := accepted.1.1.2
  have source := accepted.1.1.1
  simp only [sourceCreditCheck, Bool.and_eq_true] at source
  have distinct := (creditCheck_sound (roster.map (fun c => c.1))
    (coverageRows roster phases denom) denom reported source.2).1
  refine ⟨same, accepted.2, ?_⟩
  intro id lo hi member
  exact source_grouped_claim_credit id lo hi denom phases roster groups distinct member same

end Pollenomics.SeadGroupedCredit
