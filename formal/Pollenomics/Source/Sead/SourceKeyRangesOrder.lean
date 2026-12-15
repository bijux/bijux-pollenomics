import Pollenomics.Source.Sead.SourceKeyRanges
namespace Pollenomics.SeadRanges

theorem ascending_range (start length : Nat) :
    (List.range' start length).Pairwise (· < ·) := by
  induction length generalizing start with
  | zero => simp
  | succ n ih =>
    simp only [List.range'_succ, List.pairwise_cons]
    constructor
    · intro x member
      have lower := (List.mem_range'_1.mp member).1
      exact Nat.lt_of_lt_of_le (Nat.lt_succ_self start) lower
    · simpa using ih (start + 1)

theorem sorted_decode_of_order (ranges : List Range)
    (valid : ∀ r ∈ ranges, r.1 ≤ r.2)
    (order : ranges.Pairwise (fun a b => a.2 < b.1)) :
    (decode ranges).Pairwise (· < ·) := by
  rw [decode, List.pairwise_flatMap]
  constructor
  · intro r member
    exact ascending_range r.1 (r.2 + 1 - r.1)
  · apply List.Pairwise.imp_of_mem _ order
    intro a b ha hb h x hx y hy
    have xa : x ≤ a.2 := (mem_expand a (valid a ha) x).mp hx |>.2
    have by' : b.1 ≤ y := (mem_expand b (valid b hb) y).mp hy |>.1
    exact Nat.lt_of_le_of_lt xa (Nat.lt_of_lt_of_le h by')

theorem canonical_order (ranges : List Range) (accepted : canonical ranges = true) :
    ranges.Pairwise (fun a b => a.2 < b.1) := by
  induction ranges with
  | nil => exact .nil
  | cons a rest ih =>
    cases rest with
    | nil => exact .cons (by simp) .nil
    | cons b tail =>
      simp [canonical, wellFormed, separated] at accepted
      have tailCan : canonical (b :: tail) = true := by
        simp [canonical, wellFormed, separated]
        exact ⟨⟨accepted.1.2.1, accepted.1.2.2⟩, accepted.2.2⟩
      have sortedTail := ih tailCan
      have ab : a.2 < b.1 := Nat.lt_trans (Nat.lt_succ_self _) accepted.2.1
      constructor
      · intro x hx
        rcases List.mem_cons.mp hx with equal | member
        · subst x
          exact ab
        · have bx : b.2 < x.1 := List.rel_of_pairwise_cons sortedTail member
          exact Nat.lt_trans (Nat.lt_of_lt_of_le ab accepted.1.2.1.2) bx
      · exact sortedTail

theorem checked_roster_nodup (c : Certificate) (accepted : check c = true) :
    c.roster.Nodup := by
  have parts : canonical c.ranges = true ∧ c.roster = decode c.ranges := by
    simpa only [check, Bool.and_eq_true, decide_eq_true_eq] using accepted
  have valid : ∀ r ∈ c.ranges, r.1 ≤ r.2 := by
    intro r member
    have allValid := parts.1
    simp only [canonical, Bool.and_eq_true] at allValid
    have h := List.all_eq_true.mp allValid.1 r member
    simp only [wellFormed, decide_eq_true_eq] at h
    exact h.2
  rw [parts.2]
  exact (sorted_decode_of_order c.ranges valid (canonical_order c.ranges parts.1)).imp Nat.ne_of_lt

/-- Accepted key rosters contain only positive, distinct represented keys. -/
theorem checked_roster_positive (c : Certificate) (accepted : check c = true) :
    ∀ key ∈ c.roster, 0 < key := by
  intro key member
  have proof := (checked_membership_and_length c accepted).1 key
  obtain ⟨r, rmem, lower, _⟩ := proof.mp member
  have parts := accepted
  simp only [check, canonical, Bool.and_eq_true, decide_eq_true_eq] at parts
  have well := List.all_eq_true.mp parts.1.1 r rmem
  simp only [wellFormed, decide_eq_true_eq] at well
  exact Nat.lt_of_lt_of_le well.1 lower
end Pollenomics.SeadRanges
