import Pollenomics.Time.SeadCoverageCredit

namespace Pollenomics.SeadCoverageBounds

open Pollenomics.SeadCoverageCredit
open Pollenomics.SeadGapCardinality
open Pollenomics.SeadClaimWithdrawal

theorem weight_le_total (roster : List Nat) (weight : Nat → Nat) (id : Nat)
    (member : id ∈ roster) : weight id ≤ (roster.map weight).sum := by
  induction roster with
  | nil => simp at member
  | cons head tail ih =>
    simp only [List.mem_cons] at member
    simp only [List.map_cons, List.sum_cons]
    rcases member with equal | rest
    · subst head
      omega
    · have bound := ih rest
      omega

def singleAllocation (owner denom id : Nat) : Nat := if id = owner then denom else 0

theorem singleAllocation_conserves (roster : List Nat) (owner denom : Nat)
    (distinct : roster.Nodup) (member : owner ∈ roster) :
    (roster.map (singleAllocation owner denom)).sum = denom := by
  have subset : ∀ id ∈ [owner], id ∈ roster := by
    intro id idMember
    simp only [List.mem_singleton] at idMember
    subst id
    exact member
  have result := rowCredit_conserves roster [owner] denom denom distinct (by simp) subset (by simp)
  simpa [rowCredit, singleAllocation] using result

theorem allocation_point_upper (roster supporters : List Nat) (weight : Nat → Nat)
    (id denom : Nat) (member : id ∈ roster)
    (offSupport : ∀ claim ∈ roster, claim ∉ supporters → weight claim = 0)
    (conserved : (roster.map weight).sum = denom) :
    weight id ≤ if id ∈ supporters then denom else 0 := by
  by_cases covered : id ∈ supporters
  · simp only [if_pos covered]
    rw [← conserved]
    exact weight_le_total roster weight id member
  · simp only [if_neg covered]
    rw [offSupport id member covered]
    exact Nat.le_refl 0

theorem singleAllocation_off_support (roster supporters : List Nat) (owner denom : Nat)
    (ownerSupported : owner ∈ supporters) :
    ∀ id ∈ roster, id ∉ supporters → singleAllocation owner denom id = 0 := by
  intro id _ absent
  have different : id ≠ owner := by
    intro equal
    subst id
    exact absent ownerSupported
  simp [singleAllocation, different]

theorem upper_attained (roster supporters : List Nat) (id denom : Nat)
    (rosterDistinct : roster.Nodup) (subset : ∀ x ∈ supporters, x ∈ roster)
    (nonempty : supporters ≠ []) :
    ∃ weight : Nat → Nat,
      (∀ x ∈ roster, x ∉ supporters → weight x = 0) ∧
      (roster.map weight).sum = denom ∧
      weight id = (if id ∈ supporters then denom else 0) := by
  by_cases covered : id ∈ supporters
  · refine ⟨singleAllocation id denom, singleAllocation_off_support roster supporters id denom covered,
      singleAllocation_conserves roster id denom rosterDistinct (subset id covered), ?_⟩
    simp [singleAllocation, covered]
  · cases supporters with
    | nil => contradiction
    | cons owner rest =>
      have ownerSupported : owner ∈ owner :: rest := by simp
      have different : id ≠ owner := by
        intro equal
        subst id
        exact covered ownerSupported
      refine ⟨singleAllocation owner denom,
        singleAllocation_off_support roster (owner :: rest) owner denom ownerSupported,
        singleAllocation_conserves roster owner denom rosterDistinct (subset owner ownerSupported), ?_⟩
      simp [singleAllocation, covered, different]

theorem singleton_credit (roster : List Nat) (weight : Nat → Nat) (id denom : Nat)
    (rosterDistinct : roster.Nodup) (member : id ∈ roster)
    (offSupport : ∀ claim ∈ roster, claim ∉ [id] → weight claim = 0)
    (conserved : (roster.map weight).sum = denom) : weight id = denom := by
  have subset : ∀ claim ∈ [id], claim ∈ roster := by
    intro claim inSingleton
    simp only [List.mem_singleton] at inSingleton
    subst claim
    exact member
  have symmetric : ∀ a ∈ [id], ∀ b ∈ [id], weight a = weight b := by
    intro a ha b hb
    simp only [List.mem_singleton] at ha hb
    subst a
    subst b
    rfl
  exact equal_credit_unique roster [id] weight denom denom rosterDistinct (by simp)
    subset (by simp) offSupport symmetric conserved id (by simp)

theorem other_supporter (supporters : List Nat) (id : Nat)
    (distinct : supporters.Nodup) (nonempty : supporters ≠ []) (notSingleton : supporters ≠ [id]) :
    ∃ other ∈ supporters, other ≠ id := by
  cases supporters with
  | nil => contradiction
  | cons head tail =>
    by_cases same : head = id
    · subst head
      have absent := (List.nodup_cons.mp distinct).1
      cases tail with
      | nil => exact False.elim (notSingleton rfl)
      | cons next rest =>
        have different : next ≠ id := by
          intro equal
          subst next
          exact absent (by simp)
        exact ⟨next, by simp, different⟩
    · exact ⟨head, by simp, same⟩

theorem lower_attained (roster supporters : List Nat) (id denom : Nat)
    (rosterDistinct : roster.Nodup) (supportersDistinct : supporters.Nodup)
    (subset : ∀ x ∈ supporters, x ∈ roster) (nonempty : supporters ≠ []) :
    ∃ weight : Nat → Nat,
      (∀ x ∈ roster, x ∉ supporters → weight x = 0) ∧
      (roster.map weight).sum = denom ∧
      weight id = (if supporters = [id] then denom else 0) := by
  by_cases singleton : supporters = [id]
  · subst supporters
    have supported : id ∈ [id] := by simp
    refine ⟨singleAllocation id denom, singleAllocation_off_support roster [id] id denom supported,
      singleAllocation_conserves roster id denom rosterDistinct (subset id supported), ?_⟩
    simp [singleAllocation]
  · obtain ⟨other, supported, different⟩ := other_supporter supporters id supportersDistinct nonempty singleton
    refine ⟨singleAllocation other denom, singleAllocation_off_support roster supporters other denom supported,
      singleAllocation_conserves roster other denom rosterDistinct (subset other supported), ?_⟩
    simp [singleAllocation, singleton, Ne.symm different]

theorem allocation_point_lower (roster supporters : List Nat) (weight : Nat → Nat)
    (id denom : Nat) (rosterDistinct : roster.Nodup) (member : id ∈ roster)
    (offSupport : ∀ claim ∈ roster, claim ∉ supporters → weight claim = 0)
    (conserved : (roster.map weight).sum = denom) :
    (if supporters = [id] then denom else 0) ≤ weight id := by
  by_cases singleton : supporters = [id]
  · subst supporters
    have exactCredit := singleton_credit roster weight id denom rosterDistinct member offSupport conserved
    simp [exactCredit]
  · simp [singleton]

def assignmentsValid (roster : List Nat) (denom : Nat) :
    List (List Nat) → List (Nat → Nat) → Prop
  | [], [] => True
  | supporters :: rows, weight :: weights =>
      (∀ id ∈ roster, id ∉ supporters → weight id = 0) ∧
      (roster.map weight).sum = denom ∧ assignmentsValid roster denom rows weights
  | _, _ => False

def lowerTotal (id denom : Nat) (rows : List (List Nat)) : Nat :=
  (rows.map (fun supporters => if supporters = [id] then denom else 0)).sum

def upperTotal (id denom : Nat) (rows : List (List Nat)) : Nat :=
  (rows.map (fun supporters => if id ∈ supporters then denom else 0)).sum

def allocationTotal (id : Nat) (weights : List (Nat → Nat)) : Nat :=
  (weights.map (fun weight => weight id)).sum

theorem aggregate_bounds (roster : List Nat) (rows : List (List Nat))
    (weights : List (Nat → Nat)) (id denom : Nat)
    (distinct : roster.Nodup) (member : id ∈ roster)
    (valid : assignmentsValid roster denom rows weights) :
    lowerTotal id denom rows ≤ allocationTotal id weights ∧
    allocationTotal id weights ≤ upperTotal id denom rows := by
  induction rows generalizing weights with
  | nil =>
    cases weights with
    | nil => simp [lowerTotal, upperTotal, allocationTotal]
    | cons weight rest => exact False.elim valid
  | cons supporters rest ih =>
    cases weights with
    | nil => exact False.elim valid
    | cons weight weights =>
      have lower := allocation_point_lower roster supporters weight id denom distinct member valid.1 valid.2.1
      have upper := allocation_point_upper roster supporters weight id denom member valid.1 valid.2.1
      have next := ih weights valid.2.2
      simp only [lowerTotal, upperTotal, allocationTotal, List.map_cons, List.sum_cons]
      exact ⟨Nat.add_le_add lower next.1, Nat.add_le_add upper next.2⟩

theorem aggregate_lower_attained (roster : List Nat) (rows : List (List Nat)) (id denom : Nat)
    (distinct : roster.Nodup)
    (validRows : ∀ supporters ∈ rows, supporters.Nodup ∧ supporters ≠ [] ∧
      (∀ x ∈ supporters, x ∈ roster)) :
    ∃ weights, assignmentsValid roster denom rows weights ∧
      allocationTotal id weights = lowerTotal id denom rows := by
  induction rows with
  | nil => exact ⟨[], trivial, rfl⟩
  | cons supporters rest ih =>
    have current := validRows supporters (by simp)
    have tailValid : ∀ row ∈ rest, row.Nodup ∧ row ≠ [] ∧ (∀ x ∈ row, x ∈ roster) := by
      intro row member
      exact validRows row (by simp [member])
    obtain ⟨weight, off, total, value⟩ := lower_attained roster supporters id denom distinct
      current.1 current.2.2 current.2.1
    obtain ⟨weights, valid, equal⟩ := ih tailValid
    refine ⟨weight :: weights, ⟨off, total, valid⟩, ?_⟩
    simp only [allocationTotal, lowerTotal, List.map_cons, List.sum_cons] at *
    rw [value, equal]

theorem aggregate_upper_attained (roster : List Nat) (rows : List (List Nat)) (id denom : Nat)
    (distinct : roster.Nodup)
    (validRows : ∀ supporters ∈ rows, supporters ≠ [] ∧ (∀ x ∈ supporters, x ∈ roster)) :
    ∃ weights, assignmentsValid roster denom rows weights ∧
      allocationTotal id weights = upperTotal id denom rows := by
  induction rows with
  | nil => exact ⟨[], trivial, rfl⟩
  | cons supporters rest ih =>
    have current := validRows supporters (by simp)
    have tailValid : ∀ row ∈ rest, row ≠ [] ∧ (∀ x ∈ row, x ∈ roster) := by
      intro row member
      exact validRows row (by simp [member])
    obtain ⟨weight, off, total, value⟩ := upper_attained roster supporters id denom distinct
      current.2 current.1
    obtain ⟨weights, valid, equal⟩ := ih tailValid
    refine ⟨weight :: weights, ⟨off, total, valid⟩, ?_⟩
    simp only [allocationTotal, upperTotal, List.map_cons, List.sum_cons] at *
    rw [value, equal]

theorem indicator_total {α : Type} (items : List α) (predicate : α → Bool) (denom : Nat) :
    (items.map (fun item => if predicate item then denom else 0)).sum =
      (items.filter predicate).length * denom := by
  induction items with
  | nil => simp
  | cons head tail ih =>
    cases value : predicate head <;>
      simp [value, List.filter, ih, Nat.add_mul, Nat.add_comm]

def exclusiveCount (id : Nat) (rows : List (List Nat)) : Nat :=
  (rows.filter (fun supporters => decide (supporters = [id]))).length

def supportCount (id : Nat) (rows : List (List Nat)) : Nat :=
  (rows.filter (fun supporters => decide (id ∈ supporters))).length

theorem lowerTotal_count (id denom : Nat) (rows : List (List Nat)) :
    lowerTotal id denom rows = exclusiveCount id rows * denom := by
  simpa [lowerTotal, exclusiveCount] using
    indicator_total rows (fun supporters => decide (supporters = [id])) denom

theorem upperTotal_count (id denom : Nat) (rows : List (List Nat)) :
    upperTotal id denom rows = supportCount id rows * denom := by
  simpa [upperTotal, supportCount] using
    indicator_total rows (fun supporters => decide (id ∈ supporters)) denom

def supportRows (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat)) : List (List Nat) :=
  (phaseTicks phases.reverse).map (supporterIds roster)

def sourceBoundsCheck (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported lower upper : List Nat) : Bool :=
  sourceCreditCheck roster phases denom reported &&
  decide (lower = (roster.map (fun claim => claim.1)).map
    (fun id => exclusiveCount id (supportRows roster phases))) &&
  decide (upper = (roster.map (fun claim => claim.1)).map
    (fun id => supportCount id (supportRows roster phases)))

theorem sourceBoundsCheck_sound (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported lower upper : List Nat)
    (accepted : sourceBoundsCheck roster phases denom reported lower upper = true) :
    lower = (roster.map (fun claim => claim.1)).map (fun id => exclusiveCount id (supportRows roster phases)) ∧
    upper = (roster.map (fun claim => claim.1)).map (fun id => supportCount id (supportRows roster phases)) ∧
    ∀ id ∈ roster.map (fun claim => claim.1),
      (∀ weights, assignmentsValid (roster.map (fun claim => claim.1)) denom (supportRows roster phases) weights →
        exclusiveCount id (supportRows roster phases) * denom ≤ allocationTotal id weights ∧
        allocationTotal id weights ≤ supportCount id (supportRows roster phases) * denom) ∧
      (∃ weights, assignmentsValid (roster.map (fun claim => claim.1)) denom (supportRows roster phases) weights ∧
        allocationTotal id weights = exclusiveCount id (supportRows roster phases) * denom) ∧
      (∃ weights, assignmentsValid (roster.map (fun claim => claim.1)) denom (supportRows roster phases) weights ∧
        allocationTotal id weights = supportCount id (supportRows roster phases) * denom) := by
  simp only [sourceBoundsCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have source := sourceCreditCheck_sound roster phases denom reported accepted.1.1
  have checks := accepted.1.1
  simp only [sourceCreditCheck, Bool.and_eq_true] at checks
  have base := creditCheck_sound (roster.map (fun claim => claim.1))
    (coverageRows roster phases denom) denom reported checks.2
  have rowsValid : ∀ row ∈ supportRows roster phases, row.Nodup ∧ row ≠ [] ∧
      (∀ id ∈ row, id ∈ roster.map (fun claim => claim.1)) := by
    intro row member
    obtain ⟨tick, tickMember, equal⟩ := List.mem_map.mp member
    subst row
    have valid := source.2.2.2.1 tick tickMember
    refine ⟨valid.1, ?_, valid.2.1⟩
    intro empty
    have zero : denom = 0 := by simpa [empty] using valid.2.2.symm
    exact (Nat.ne_of_gt source.1) zero
  refine ⟨accepted.1.2, accepted.2, ?_⟩
  intro id member
  constructor
  · intro weights valid
    have bounds := aggregate_bounds (roster.map (fun claim => claim.1)) (supportRows roster phases)
      weights id denom base.1 member valid
    simpa [lowerTotal_count, upperTotal_count] using bounds
  constructor
  · obtain ⟨weights, valid, equal⟩ := aggregate_lower_attained
      (roster.map (fun claim => claim.1)) (supportRows roster phases) id denom base.1 rowsValid
    exact ⟨weights, valid, by simpa [lowerTotal_count] using equal⟩
  · have upperRows : ∀ row ∈ supportRows roster phases, row ≠ [] ∧
        (∀ x ∈ row, x ∈ roster.map (fun claim => claim.1)) := by
      intro row rowMember
      exact (rowsValid row rowMember).2
    obtain ⟨weights, valid, equal⟩ := aggregate_upper_attained
      (roster.map (fun claim => claim.1)) (supportRows roster phases) id denom base.1 upperRows
    exact ⟨weights, valid, by simpa [upperTotal_count] using equal⟩

end Pollenomics.SeadCoverageBounds
