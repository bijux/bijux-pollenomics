import Pollenomics.Time.SeadPhaseSplit
import Pollenomics.Time.SeadGapCardinality

namespace Pollenomics.SeadCoverageCredit

open Pollenomics.SeadClaimCover
open Pollenomics.SeadIntervals
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadPhaseSplit
open Pollenomics.SeadGapCardinality

def rowCredit (roster supporters : List Nat) (share : Nat) : Nat :=
  (roster.map (fun id => if id ∈ supporters then share else 0)).sum

theorem rowCredit_filter (roster supporters : List Nat) (share : Nat) :
    rowCredit roster supporters share = (roster.filter (fun id => decide (id ∈ supporters))).length * share := by
  induction roster with
  | nil => simp [rowCredit]
  | cons head tail ih =>
    change (tail.map (fun id => if id ∈ supporters then share else 0)).sum =
      (tail.filter (fun id => decide (id ∈ supporters))).length * share at ih
    by_cases member : head ∈ supporters
    · simp [rowCredit, member, List.filter, ih, Nat.add_mul, Nat.add_comm]
    · simp [rowCredit, member, List.filter, ih]

theorem filter_roster_length (roster supporters : List Nat)
    (rosterDistinct : roster.Nodup) (supportersDistinct : supporters.Nodup)
    (subset : ∀ id ∈ supporters, id ∈ roster) :
    (roster.filter (fun id => decide (id ∈ supporters))).length = supporters.length := by
  let selected := roster.filter (fun id => decide (id ∈ supporters))
  have selectedSublist : selected.Sublist roster := List.filter_sublist
  have selectedDistinct : selected.Nodup := rosterDistinct.sublist selectedSublist
  have inSelected : ∀ id ∈ supporters, id ∈ selected := by
    intro id member
    exact List.mem_filter.mpr ⟨subset id member, by simpa using member⟩
  have inSupporters : ∀ id ∈ selected, id ∈ supporters := by
    intro id member
    exact of_decide_eq_true (List.mem_filter.mp member).2
  have one : supporters.length ≤ selected.length := by
    apply witness_lower_bound (fun claim tick => claim = tick) supporters selected supportersDistinct
    · intro id member
      exact ⟨id, inSelected id member, rfl⟩
    · intros claim _ a _ b _ ca cb
      exact ca.symm.trans cb
  have two : selected.length ≤ supporters.length := by
    apply witness_lower_bound (fun claim tick => claim = tick) selected supporters selectedDistinct
    · intro id member
      exact ⟨id, inSupporters id member, rfl⟩
    · intros claim _ a _ b _ ca cb
      exact ca.symm.trans cb
  exact Nat.le_antisymm two one

theorem rowCredit_conserves (roster supporters : List Nat) (share denom : Nat)
    (rosterDistinct : roster.Nodup) (supportersDistinct : supporters.Nodup)
    (subset : ∀ id ∈ supporters, id ∈ roster)
    (unit : supporters.length * share = denom) : rowCredit roster supporters share = denom := by
  rw [rowCredit_filter, filter_roster_length roster supporters rosterDistinct supportersDistinct subset]
  exact unit

def claimCredit (id : Nat) (rows : List (List Nat × Nat)) : Nat :=
  (rows.map (fun row => if id ∈ row.1 then row.2 else 0)).sum

theorem sum_map_add (ids : List Nat) (f g : Nat → Nat) :
    (ids.map (fun id => f id + g id)).sum = (ids.map f).sum + (ids.map g).sum := by
  induction ids with
  | nil => simp
  | cons head tail ih =>
    simp only [List.map_cons, List.sum_cons, ih]
    omega

theorem sum_credit_swap (roster : List Nat) (rows : List (List Nat × Nat)) :
    (roster.map (fun id => claimCredit id rows)).sum =
      (rows.map (fun row => rowCredit roster row.1 row.2)).sum := by
  induction rows with
  | nil =>
    induction roster with
    | nil => rfl
    | cons head tail ih => simpa [claimCredit] using ih
  | cons row rest ih =>
    have step : ∀ id, claimCredit id (row :: rest) =
        (if id ∈ row.1 then row.2 else 0) + claimCredit id rest := by
      intro id
      simp [claimCredit]
    simp only [List.map_cons, List.sum_cons, step, sum_map_add, ih, rowCredit]

theorem total_credit_conserves (roster : List Nat) (rows : List (List Nat × Nat)) (denom : Nat)
    (rosterDistinct : roster.Nodup)
    (valid : ∀ row ∈ rows, row.1.Nodup ∧ (∀ id ∈ row.1, id ∈ roster) ∧ row.1.length * row.2 = denom) :
    (roster.map (fun id => claimCredit id rows)).sum = rows.length * denom := by
  rw [sum_credit_swap]
  induction rows with
  | nil => simp
  | cons row rest ih =>
    have current := valid row (by simp)
    have following : ∀ item ∈ rest, item.1.Nodup ∧ (∀ id ∈ item.1, id ∈ roster) ∧
        item.1.length * item.2 = denom := by
      intro item member
      exact valid item (by simp [member])
    have rowEq := rowCredit_conserves roster row.1 row.2 denom rosterDistinct
      current.1 current.2.1 current.2.2
    simp only [List.map_cons, List.sum_cons, List.length_cons]
    rw [rowEq, ih following]
    simp [Nat.add_mul, Nat.add_comm]

def creditCheck (roster : List Nat) (rows : List (List Nat × Nat)) (denom : Nat)
    (reported : List Nat) : Bool :=
  decide roster.Nodup && decide (0 < denom) &&
  rows.all (fun row => decide row.1.Nodup &&
    row.1.all (fun id => decide (id ∈ roster)) && decide (row.1.length * row.2 = denom)) &&
  decide (reported = roster.map (fun id => claimCredit id rows))

theorem creditCheck_sound (roster : List Nat) (rows : List (List Nat × Nat)) (denom : Nat)
    (reported : List Nat) (accepted : creditCheck roster rows denom reported = true) :
    roster.Nodup ∧ 0 < denom ∧
    reported = roster.map (fun id => claimCredit id rows) ∧
    (∀ row ∈ rows, row.1.Nodup ∧ (∀ id ∈ row.1, id ∈ roster) ∧ row.1.length * row.2 = denom) ∧
    reported.sum = rows.length * denom := by
  simp only [creditCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have rosterDistinct := accepted.1.1.1
  have positive := accepted.1.1.2
  have rowChecks := accepted.1.2
  have valid : ∀ row ∈ rows, row.1.Nodup ∧ (∀ id ∈ row.1, id ∈ roster) ∧
      row.1.length * row.2 = denom := by
    intro row member
    have rowCheck := (List.all_eq_true.mp rowChecks) row member
    simp only [Bool.and_eq_true, decide_eq_true_eq] at rowCheck
    refine ⟨rowCheck.1.1, ?_, rowCheck.2⟩
    intro id idMember
    exact of_decide_eq_true ((List.all_eq_true.mp rowCheck.1.2) id idMember)
  refine ⟨rosterDistinct, positive, accepted.2, valid, ?_⟩
  rw [accepted.2]
  exact total_credit_conserves roster rows denom rosterDistinct valid

def coverageRows (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) : List (List Nat × Nat) :=
  (phaseTicks phases.reverse).map (fun tick =>
    let ids := supporterIds roster tick
    (ids, denom / ids.length))

def sourceCreditCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat) : Bool :=
  phasesCheck (sourceIntervals roster) phases &&
    creditCheck (roster.map (fun claim => claim.1)) (coverageRows roster phases denom) denom reported

theorem sourceCreditCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat) (accepted : sourceCreditCheck roster phases denom reported = true) :
    0 < denom ∧
    reported = (roster.map (fun claim => claim.1)).map
      (fun id => claimCredit id (coverageRows roster phases denom)) ∧
    reported.sum = (phaseTicks phases.reverse).length * denom ∧
    (∀ tick ∈ phaseTicks phases.reverse,
      (supporterIds roster tick).Nodup ∧
      (∀ id ∈ supporterIds roster tick, id ∈ roster.map (fun claim => claim.1)) ∧
      (supporterIds roster tick).length * (denom / (supporterIds roster tick).length) = denom) ∧
    (phaseTicks phases.reverse).Nodup ∧
    (∀ tick, tick ∈ phaseTicks phases.reverse ↔ support (sourceIntervals roster) tick) := by
  simp only [sourceCreditCheck, Bool.and_eq_true] at accepted
  have base := creditCheck_sound (roster.map (fun claim => claim.1))
    (coverageRows roster phases denom) denom reported accepted.2
  have phase := phasesCheck_sound (sourceIntervals roster) phases 0 0 accepted.1
  refine ⟨base.2.1, base.2.2.1, ?_, ?_, phaseTicks_distinct phases.reverse phase.1, ?_⟩
  · simpa [coverageRows] using base.2.2.2.2
  · intro tick member
    have rowMember : (supporterIds roster tick, denom / (supporterIds roster tick).length) ∈
        coverageRows roster phases denom := by
      apply List.mem_map.mpr
      exact ⟨tick, member, rfl⟩
    exact base.2.2.2.1 _ rowMember
  · intro tick
    have member := phaseTicks_membership phases.reverse phase.1 tick
    rw [reverse_support] at member
    exact member.trans (phasesCheck_pointwise (sourceIntervals roster) phases accepted.1 tick)

theorem equal_credit_unique (roster supporters : List Nat) (weight : Nat → Nat)
    (unit denom : Nat) (rosterDistinct : roster.Nodup) (supportersDistinct : supporters.Nodup)
    (subset : ∀ id ∈ supporters, id ∈ roster) (unitTotal : supporters.length * unit = denom)
    (offSupport : ∀ id ∈ roster, id ∉ supporters → weight id = 0)
    (symmetric : ∀ a ∈ supporters, ∀ b ∈ supporters, weight a = weight b)
    (conserved : (roster.map weight).sum = denom) :
    ∀ id ∈ supporters, weight id = unit := by
  intro id member
  have nonempty : supporters ≠ [] := by
    intro empty
    subst supporters
    simp at member
  have positive : 0 < supporters.length := List.length_pos_iff.mpr nonempty
  have mapEqual : roster.map weight =
      roster.map (fun other => if other ∈ supporters then weight id else 0) := by
    apply List.map_congr_left
    intro other inRoster
    by_cases supported : other ∈ supporters
    · simpa [supported] using symmetric other supported id member
    · simpa [supported] using offSupport other inRoster supported
  have rowEq : rowCredit roster supporters (weight id) = denom := by
    unfold rowCredit
    rw [← mapEqual]
    exact conserved
  rw [rowCredit_filter, filter_roster_length roster supporters rosterDistinct supportersDistinct subset] at rowEq
  exact Nat.eq_of_mul_eq_mul_left positive (rowEq.trans unitTotal.symm)

theorem sourceCreditCheck_unique (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat) (accepted : sourceCreditCheck roster phases denom reported = true) :
    ∀ tick ∈ phaseTicks phases.reverse, ∀ weight : Nat → Nat,
      (∀ id ∈ roster.map (fun claim => claim.1), id ∉ supporterIds roster tick → weight id = 0) →
      (∀ a ∈ supporterIds roster tick, ∀ b ∈ supporterIds roster tick, weight a = weight b) →
      ((roster.map (fun claim => claim.1)).map weight).sum = denom →
      ∀ id ∈ supporterIds roster tick, weight id = denom / (supporterIds roster tick).length := by
  have source := sourceCreditCheck_sound roster phases denom reported accepted
  have checks := accepted
  simp only [sourceCreditCheck, Bool.and_eq_true] at checks
  have base := creditCheck_sound (roster.map (fun claim => claim.1))
    (coverageRows roster phases denom) denom reported checks.2
  intro tick member weight off symmetric conserved
  have row := source.2.2.2.1 tick member
  exact equal_credit_unique (roster.map (fun claim => claim.1)) (supporterIds roster tick)
    weight (denom / (supporterIds roster tick).length) denom base.1 row.1 row.2.1 row.2.2
    off symmetric conserved

theorem credit_membership_equiv (a b : Nat) (rows : List (List Nat × Nat))
    (same : ∀ row ∈ rows, a ∈ row.1 ↔ b ∈ row.1) :
    claimCredit a rows = claimCredit b rows := by
  unfold claimCredit
  apply congrArg List.sum
  apply List.map_congr_left
  intro row member
  by_cases ha : a ∈ row.1
  · have hb := (same row member).mp ha
    simp [ha, hb]
  · have hb : b ∉ row.1 := fun h => ha ((same row member).mpr h)
    simp [ha, hb]

theorem supporter_membership (roster : List (Nat × Nat × Nat)) (tick id : Nat) :
    id ∈ supporterIds roster tick ↔ ∃ c ∈ roster, c.1 = id ∧ c.2.1 ≤ tick ∧ tick ≤ c.2.2 := by
  simp only [supporterIds, List.mem_filterMap]
  constructor
  · rintro ⟨c, hc, h⟩
    by_cases bounds : c.2.1 ≤ tick ∧ tick ≤ c.2.2
    · simp [bounds] at h
      exact ⟨c, hc, h, bounds.1, bounds.2⟩
    · simp [bounds] at h
  · rintro ⟨c, hc, eq, lo, hi⟩
    exact ⟨c, hc, by simp [lo, hi, eq]⟩


theorem roster_unique (roster : List (Nat × Nat × Nat))
    (distinct : (roster.map (fun c => c.1)).Nodup)
    (a b : Nat × Nat × Nat) (ha : a ∈ roster) (hb : b ∈ roster)
    (same : a.1 = b.1) : a = b := by
  induction roster with
  | nil => simp at ha
  | cons head tail ih =>
    simp only [List.map_cons, List.nodup_cons] at distinct
    simp only [List.mem_cons] at ha hb
    rcases ha with rfl | ha
    · rcases hb with rfl | hb
      · rfl
      · have h : a.1 ∈ tail.map (fun c => c.1) := by
          apply List.mem_map.mpr
          exact ⟨b, hb, same.symm⟩
        exact False.elim (distinct.1 h)
    · rcases hb with rfl | hb
      · have h : b.1 ∈ tail.map (fun c => c.1) := by
          apply List.mem_map.mpr
          exact ⟨a, ha, same⟩
        exact False.elim (distinct.1 h)
      · exact ih distinct.2 ha hb


theorem coextensive_support (roster : List (Nat × Nat × Nat))
    (distinct : (roster.map (fun c => c.1)).Nodup)
    (a b : Nat × Nat × Nat) (ha : a ∈ roster) (hb : b ∈ roster)
    (same : a.2 = b.2) (tick : Nat) :
    a.1 ∈ supporterIds roster tick ↔ b.1 ∈ supporterIds roster tick := by
  rw [supporter_membership, supporter_membership]
  constructor
  · rintro ⟨c, hc, key, lo, hi⟩
    have eq : c = a := roster_unique roster distinct c a hc ha key
    subst c
    refine ⟨b, hb, rfl, ?_, ?_⟩
    · simpa [same] using lo
    · simpa [same] using hi
  · rintro ⟨c, hc, key, lo, hi⟩
    have eq : c = b := roster_unique roster distinct c b hc hb key
    subst c
    refine ⟨a, ha, rfl, ?_, ?_⟩
    · simpa [same] using lo
    · simpa [same] using hi

theorem coextensive_credit (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (distinct : (roster.map (fun c => c.1)).Nodup)
    (a b : Nat × Nat × Nat) (ha : a ∈ roster) (hb : b ∈ roster)
    (same : a.2 = b.2) :
    claimCredit a.1 (coverageRows roster phases denom) =
    claimCredit b.1 (coverageRows roster phases denom) := by
  apply credit_membership_equiv
  intro row member
  simp only [coverageRows, List.mem_map] at member
  obtain ⟨tick, _, rfl⟩ := member
  exact coextensive_support roster distinct a b ha hb same tick


theorem sourceCreditCheck_coextensive (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat)
    (accepted : sourceCreditCheck roster phases denom reported = true)
    (a b : Nat × Nat × Nat) (ha : a ∈ roster) (hb : b ∈ roster)
    (same : a.2 = b.2) :
    claimCredit a.1 (coverageRows roster phases denom) =
    claimCredit b.1 (coverageRows roster phases denom) := by
  have creditAccepted : creditCheck (roster.map (fun c => c.1))
      (coverageRows roster phases denom) denom reported = true := by
    simp only [sourceCreditCheck, Bool.and_eq_true] at accepted
    exact accepted.2
  have distinct := (creditCheck_sound _ _ _ _ creditAccepted).1
  exact coextensive_credit roster phases denom distinct a b ha hb same

end Pollenomics.SeadCoverageCredit
