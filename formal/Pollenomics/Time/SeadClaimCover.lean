import Pollenomics.Time.SeadIntervals

namespace Pollenomics.SeadClaimCover

open Pollenomics.SeadIntervals

theorem erase_length {α : Type} [DecidableEq α] (chosen : α) (claims : List α) (member : chosen ∈ claims) :
    (claims.erase chosen).length + 1 = claims.length := by
  induction claims with
  | nil => simp at member
  | cons head tail ih =>
    by_cases equal : head = chosen
    · subst head
      simp
    · have inTail : chosen ∈ tail := by
        simp only [List.mem_cons] at member
        rcases member with eq | rest
        · exact False.elim (equal eq.symm)
        · exact rest
      have notEqual : ¬(head == chosen) = true := by simpa using equal
      rw [List.erase_cons_tail notEqual]
      simp only [List.length_cons]
      have smaller := ih inTail
      omega

theorem erase_other {α : Type} [DecidableEq α] (chosen other : α) (claims : List α)
    (different : other ≠ chosen) (member : other ∈ claims) : other ∈ claims.erase chosen := by
  induction claims with
  | nil => simp at member
  | cons head tail ih =>
    by_cases equal : head = chosen
    · subst head
      simp only [List.erase_cons_head]
      simp only [List.mem_cons] at member
      rcases member with eq | rest
      · exact False.elim (different eq)
      · exact rest
    · have notEqual : ¬(head == chosen) = true := by simpa using equal
      rw [List.erase_cons_tail notEqual]
      simp only [List.mem_cons] at member ⊢
      rcases member with eq | rest
      · exact Or.inl eq
      · exact Or.inr (ih rest)

theorem witness_lower_bound {α : Type} [DecidableEq α] (covers : α → Nat → Prop)
    (witnesses : List Nat) (claims : List α) (distinct : witnesses.Nodup)
    (complete : ∀ tick ∈ witnesses, ∃ claim ∈ claims, covers claim tick)
    (packing : ∀ claim ∈ claims, ∀ a ∈ witnesses, ∀ b ∈ witnesses,
      covers claim a → covers claim b → a = b) :
    witnesses.length ≤ claims.length := by
  induction witnesses generalizing claims with
  | nil => simp
  | cons tick rest ih =>
    have distinctParts := List.nodup_cons.mp distinct
    obtain ⟨chosen, chosenMem, chosenCovers⟩ := complete tick (by simp)
    have remainingComplete : ∀ other ∈ rest, ∃ claim ∈ claims.erase chosen, covers claim other := by
      intro other otherMem
      obtain ⟨claim, claimMem, claimCovers⟩ := complete other (by simp [otherMem])
      have different : claim ≠ chosen := by
        intro equal
        subst claim
        have same := packing chosen chosenMem tick (by simp) other (by simp [otherMem])
          chosenCovers claimCovers
        subst other
        exact distinctParts.1 otherMem
      exact ⟨claim, erase_other chosen claim claims different claimMem, claimCovers⟩
    have remainingPacking : ∀ claim ∈ claims.erase chosen, ∀ a ∈ rest, ∀ b ∈ rest,
        covers claim a → covers claim b → a = b := by
      intro claim member a am b bm ca cb
      exact packing claim (List.mem_of_mem_erase member) a (by simp [am]) b (by simp [bm]) ca cb
    have bound := ih (claims.erase chosen) distinctParts.2 remainingComplete remainingPacking
    have erased := erase_length chosen claims chosenMem
    simp only [List.length_cons]
    omega

def claimCovers (claim : Nat × Nat) (tick : Nat) : Bool :=
  decide (claim.1 ≤ tick ∧ tick ≤ claim.2)

def packingCheck (claim : Nat × Nat) (witnesses : List Nat) : Bool :=
  witnesses.all (fun a => witnesses.all (fun b =>
    if claimCovers claim a && claimCovers claim b then decide (a = b) else true))

def witnessCheck (roster : List (Nat × Nat)) (witnesses : List Nat) : Bool :=
  decide witnesses.Nodup &&
    (witnesses.all (fun tick => roster.any (fun claim => claimCovers claim tick)) &&
      roster.all (fun claim => packingCheck claim witnesses))

theorem witnessCheck_sound (roster : List (Nat × Nat)) (witnesses : List Nat)
    (accepted : witnessCheck roster witnesses = true) :
    witnesses.Nodup ∧ (∀ tick ∈ witnesses, support roster tick) ∧
    (∀ claim ∈ roster, ∀ a ∈ witnesses, ∀ b ∈ witnesses,
      covers claim.1 claim.2 a → covers claim.1 claim.2 b → a = b) := by
  simp only [witnessCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  refine ⟨accepted.1, ?_, ?_⟩
  · intro tick member
    have seen := (List.all_eq_true.mp accepted.2.1) tick member
    obtain ⟨claim, source, covered⟩ := List.any_eq_true.mp seen
    apply (support_iff_member roster tick).mpr
    exact ⟨claim, source, by simpa [claimCovers, covers] using covered⟩
  · intro claim source a aMember b bMember aCovered bCovered
    have packed := (List.all_eq_true.mp accepted.2.2) claim source
    have row := (List.all_eq_true.mp packed) a aMember
    have pair := (List.all_eq_true.mp row) b bMember
    have ac : claimCovers claim a = true := by simpa [claimCovers, covers] using aCovered
    have bc : claimCovers claim b = true := by simpa [claimCovers, covers] using bCovered
    simpa [ac, bc] using pair

theorem cover_minimality (roster selected candidate : List (Nat × Nat))
    (witnesses : List Nat) (accepted : witnessCheck roster witnesses = true)
    (selectedCount : selected.length = witnesses.length)
    (candidateSource : ∀ claim ∈ candidate, claim ∈ roster)
    (candidateComplete : ∀ tick, support roster tick → support candidate tick) :
    selected.length ≤ candidate.length := by
  obtain ⟨distinct, supported, packing⟩ := witnessCheck_sound roster witnesses accepted
  have complete : ∀ tick ∈ witnesses, ∃ claim ∈ candidate, covers claim.1 claim.2 tick := by
    intro tick member
    exact (support_iff_member candidate tick).mp (candidateComplete tick (supported tick member))
  have packed : ∀ claim ∈ candidate, ∀ a ∈ witnesses, ∀ b ∈ witnesses,
      covers claim.1 claim.2 a → covers claim.1 claim.2 b → a = b := by
    intro claim member
    exact packing claim (candidateSource claim member)
  rw [selectedCount]
  exact witness_lower_bound (fun claim tick => covers claim.1 claim.2 tick)
    witnesses candidate distinct complete packed

def coverCheck (roster selected phases : List (Nat × Nat)) (witnesses : List Nat) : Bool :=
  phasesCheck roster phases && phasesCheck selected phases &&
    selected.all (fun claim => decide (claim ∈ roster)) &&
    witnessCheck roster witnesses && decide (selected.length = witnesses.length)

theorem checked_support (items phases : List (Nat × Nat))
    (accepted : phasesCheck items phases = true) (tick : Nat) :
    support phases tick ↔ support items tick := by
  simp only [phasesCheck, Bool.and_eq_true, candidateCheck, decide_eq_true_eq] at accepted
  rw [accepted.2.2]
  exact coalesced_support items tick (orderedCheck_sound items 0 accepted.2.1)

theorem coverCheck_sound (roster selected phases : List (Nat × Nat))
    (witnesses : List Nat) (accepted : coverCheck roster selected phases witnesses = true) :
    (∀ claim ∈ selected, claim ∈ roster) ∧
    (∀ tick, support selected tick ↔ support roster tick) ∧
    (∀ candidate : List (Nat × Nat),
      (∀ claim ∈ candidate, claim ∈ roster) →
      (∀ tick, support roster tick → support candidate tick) →
      selected.length ≤ candidate.length) := by
  simp only [coverCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have rr := accepted.1.1.1.1
  have ss := accepted.1.1.1.2
  have subset := accepted.1.1.2
  have witness := accepted.1.2
  have count := accepted.2
  refine ⟨?_, ?_, ?_⟩
  · intro claim member
    exact of_decide_eq_true ((List.all_eq_true.mp subset) claim member)
  · intro tick
    exact (checked_support selected phases ss tick).symm.trans (checked_support roster phases rr tick)
  · intro candidate source complete
    exact cover_minimality roster selected candidate witnesses witness count source complete

end Pollenomics.SeadClaimCover
