import Pollenomics.Time.SeadClaimCover

namespace Pollenomics.SeadCoverNecessity

open Pollenomics.SeadIntervals Pollenomics.SeadClaimCover

abbrev Claim := Nat × (Nat × Nat)

def remaining (roster : List Claim) (removed : Nat) : List Claim :=
  roster.filter (fun claim => claim.1 != removed)

theorem remaining_source (roster : List Claim) (removed : Nat) :
    ∀ interval ∈ (remaining roster removed).map Prod.snd,
      interval ∈ roster.map Prod.snd := by
  intro interval member
  obtain ⟨claim, present, equal⟩ := List.mem_map.mp member
  have source : claim ∈ roster := (List.mem_filter.mp present).1
  exact List.mem_map.mpr ⟨claim, source, equal⟩

theorem remaining_support (roster : List Claim) (removed tick : Nat)
    (covered : support ((remaining roster removed).map Prod.snd) tick) :
    support (roster.map Prod.snd) tick := by
  obtain ⟨interval, member, within⟩ := (support_iff_member _ _).mp covered
  exact (support_iff_member _ _).mpr ⟨interval, remaining_source roster removed interval member, within⟩

theorem necessary_of_strict_alternative (roster candidate : List Claim)
    (removed k : Nat) (selected phases : List (Nat × Nat)) (witnesses : List Nat)
    (certificate : coverCheck ((remaining roster removed).map Prod.snd) selected phases witnesses = true)
    (strict : k < selected.length)
    (source : ∀ claim ∈ candidate, claim ∈ roster)
    (complete : ∀ tick, support (roster.map Prod.snd) tick → support (candidate.map Prod.snd) tick)
    (size : candidate.length = k) :
    ∃ claim ∈ candidate, claim.1 = removed := by
  by_cases occurs : ∃ claim ∈ candidate, claim.1 = removed
  · exact occurs
  · have admitted : ∀ interval ∈ candidate.map Prod.snd,
        interval ∈ (remaining roster removed).map Prod.snd := by
      intro interval member
      obtain ⟨claim, present, equal⟩ := List.mem_map.mp member
      have different : claim.1 ≠ removed := by
        intro same
        exact occurs ⟨claim, present, same⟩
      have included : claim ∈ remaining roster removed := by
        apply List.mem_filter.mpr
        exact ⟨source claim present, by simpa using different⟩
      exact List.mem_map.mpr ⟨claim, included, equal⟩
    have survives : ∀ tick, support ((remaining roster removed).map Prod.snd) tick →
        support (candidate.map Prod.snd) tick := by
      intro tick covered
      exact complete tick (remaining_support roster removed tick covered)
    have lower := (coverCheck_sound _ _ _ _ certificate).2.2 (candidate.map Prod.snd) admitted survives
    simp only [List.length_map] at lower
    omega

theorem necessary_of_exclusive_tick (roster candidate : List Claim) (removed tick : Nat)
    (supported : support (roster.map Prod.snd) tick)
    (lost : ¬ support ((remaining roster removed).map Prod.snd) tick)
    (source : ∀ claim ∈ candidate, claim ∈ roster)
    (complete : ∀ t, support (roster.map Prod.snd) t → support (candidate.map Prod.snd) t) :
    ∃ claim ∈ candidate, claim.1 = removed := by
  by_cases occurs : ∃ claim ∈ candidate, claim.1 = removed
  · exact occurs
  · have candidateSupport := complete tick supported
    obtain ⟨interval, member, within⟩ := (support_iff_member _ _).mp candidateSupport
    obtain ⟨claim, present, equal⟩ := List.mem_map.mp member
    have different : claim.1 ≠ removed := by
      intro same
      exact occurs ⟨claim, present, same⟩
    have included : claim ∈ remaining roster removed := by
      apply List.mem_filter.mpr
      exact ⟨source claim present, by simpa using different⟩
    have intervalSource : interval ∈ (remaining roster removed).map Prod.snd :=
      List.mem_map.mpr ⟨claim, included, equal⟩
    exact False.elim (lost ((support_iff_member _ _).mpr ⟨interval, intervalSource, within⟩))

/-- A source cover and a strictly larger minimum after removing one claim. -/
def strictCheck (roster : List Claim) (removed : Nat)
    (baseSelected basePhases : List (Nat × Nat)) (baseWitnesses : List Nat)
    (altSelected altPhases : List (Nat × Nat)) (altWitnesses : List Nat) : Bool :=
  coverCheck (roster.map Prod.snd) baseSelected basePhases baseWitnesses &&
    coverCheck ((remaining roster removed).map Prod.snd) altSelected altPhases altWitnesses &&
    decide (baseSelected.length < altSelected.length)

theorem strictCheck_sound (roster candidate : List Claim) (removed : Nat)
    (baseSelected basePhases : List (Nat × Nat)) (baseWitnesses : List Nat)
    (altSelected altPhases : List (Nat × Nat)) (altWitnesses : List Nat)
    (accepted : strictCheck roster removed baseSelected basePhases baseWitnesses altSelected altPhases altWitnesses = true)
    (source : ∀ claim ∈ candidate, claim ∈ roster)
    (complete : ∀ tick, support (roster.map Prod.snd) tick → support (candidate.map Prod.snd) tick)
    (size : candidate.length = baseSelected.length) :
    ∃ claim ∈ candidate, claim.1 = removed := by
  simp only [strictCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact necessary_of_strict_alternative roster candidate removed baseSelected.length
    altSelected altPhases altWitnesses accepted.1.2 accepted.2 source complete size

def containsTick (roster : List Claim) (tick : Nat) : Bool :=
  roster.any (fun claim => claimCovers claim.2 tick)

theorem containsTick_sound (roster : List Claim) (tick : Nat) :
    containsTick roster tick = true ↔ support (roster.map Prod.snd) tick := by
  constructor
  · intro accepted
    obtain ⟨claim, member, covered⟩ := List.any_eq_true.mp accepted
    apply (support_iff_member _ _).mpr
    exact ⟨claim.2, List.mem_map.mpr ⟨claim, member, rfl⟩, by simpa [claimCovers, covers] using covered⟩
  · intro supported
    obtain ⟨interval, member, covered⟩ := (support_iff_member _ _).mp supported
    obtain ⟨claim, present, equal⟩ := List.mem_map.mp member
    apply List.any_eq_true.mpr
    exact ⟨claim, present, by simpa [claimCovers, covers, equal] using covered⟩

def exclusiveCheck (roster : List Claim) (removed tick : Nat) : Bool :=
  containsTick roster tick && !(containsTick (remaining roster removed) tick)

theorem exclusiveCheck_sound (roster candidate : List Claim) (removed tick : Nat)
    (accepted : exclusiveCheck roster removed tick = true)
    (source : ∀ claim ∈ candidate, claim ∈ roster)
    (complete : ∀ t, support (roster.map Prod.snd) t → support (candidate.map Prod.snd) t) :
    ∃ claim ∈ candidate, claim.1 = removed := by
  simp [exclusiveCheck] at accepted
  have supported := (containsTick_sound roster tick).mp accepted.1
  have lost : ¬ support ((remaining roster removed).map Prod.snd) tick := by
    intro covering
    have contradiction := (containsTick_sound (remaining roster removed) tick).mpr covering
    simp [accepted.2] at contradiction
  exact necessary_of_exclusive_tick roster candidate removed tick supported lost source complete

/-- An equally small source cover which omits the chosen claim. -/
def optionalCheck (roster chosen : List Claim) (removed : Nat)
    (baseSelected phases : List (Nat × Nat)) (baseWitnesses altWitnesses : List Nat) : Bool :=
  coverCheck (roster.map Prod.snd) baseSelected phases baseWitnesses &&
    coverCheck ((remaining roster removed).map Prod.snd) (chosen.map Prod.snd) phases altWitnesses &&
    chosen.all (fun claim => decide (claim ∈ remaining roster removed)) &&
    decide ((chosen.map Prod.fst).Nodup) && decide (chosen.length = baseSelected.length)

theorem optionalCheck_sound (roster chosen : List Claim) (removed : Nat)
    (baseSelected phases : List (Nat × Nat)) (baseWitnesses altWitnesses : List Nat)
    (accepted : optionalCheck roster chosen removed baseSelected phases baseWitnesses altWitnesses = true) :
    (∀ claim ∈ chosen, claim ∈ roster ∧ claim.1 ≠ removed) ∧
      chosen.length = baseSelected.length ∧
      (∀ tick, support (chosen.map Prod.snd) tick ↔ support (roster.map Prod.snd) tick) ∧
      (∀ candidate : List (Nat × Nat),
        (∀ claim ∈ candidate, claim ∈ roster.map Prod.snd) →
        (∀ tick, support (roster.map Prod.snd) tick → support candidate tick) →
        chosen.length ≤ candidate.length) := by
  simp only [optionalCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have base := accepted.1.1.1.1
  have alternate := accepted.1.1.1.2
  have member := accepted.1.1.2
  have basePhase : phasesCheck (roster.map Prod.snd) phases = true := by
    simp only [coverCheck, Bool.and_eq_true, decide_eq_true_eq] at base
    exact base.1.1.1.1
  have altPhase : phasesCheck ((remaining roster removed).map Prod.snd) phases = true := by
    simp only [coverCheck, Bool.and_eq_true, decide_eq_true_eq] at alternate
    exact alternate.1.1.1.1
  refine ⟨?_, accepted.2, ?_, ?_⟩
  · intro claim present
    have inRemaining := of_decide_eq_true ((List.all_eq_true.mp member) claim present)
    have filtered := List.mem_filter.mp inRemaining
    exact ⟨filtered.1, by simpa using filtered.2⟩
  · intro tick
    have chosenToRemaining := (coverCheck_sound _ _ _ _ accepted.1.1.1.2).2.1 tick
    have phaseToRemaining := checked_support _ _ altPhase tick
    have phaseToOriginal := checked_support _ _ basePhase tick
    exact chosenToRemaining.trans (phaseToRemaining.symm.trans phaseToOriginal)
  · intro candidate source complete
    rw [accepted.2]
    exact (coverCheck_sound _ _ _ _ accepted.1.1.1.1).2.2 candidate source complete


end Pollenomics.SeadCoverNecessity
