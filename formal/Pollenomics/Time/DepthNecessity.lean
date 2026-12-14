import Pollenomics.Time.DepthOrder

namespace Pollenomics

theorem other_band_survives_erase (bands : List ChronBand) (x target : ChronBand)
    (different : x ≠ target) (member : x ∈ bands) : x ∈ bands.erase target := by
  induction bands with
  | nil => cases member
  | cons head rest ih =>
    by_cases same : head = target
    · subst head
      rw [List.erase_cons_head]
      rcases List.mem_cons.mp member with equal | later
      · exact False.elim (different equal)
      · exact later
    · have unequal : ¬ (head == target) := by simpa using same
      rw [List.erase_cons_tail unequal]
      rcases List.mem_cons.mp member with equal | later
      · exact List.mem_cons.mpr (Or.inl equal)
      · exact List.mem_cons.mpr (Or.inr (ih later))

/-- A strict upper bound after deleting a band makes it necessary in every maximum chain. -/
theorem indispensable_of_checked_deletion (bands : List ChronBand) (target : ChronBand)
    (indices : List Nat) (ticks : List Int) (maximum : Nat)
    (accepted : chronOrderCheck (bands.erase target) indices ticks = true)
    (smaller : indices.length < maximum)
    (chain : List ChronBand) (separated : chain.Pairwise ChronSeparate)
    (owned : ∀ b, b ∈ chain → b ∈ bands) (full : chain.length = maximum) :
    target ∈ chain := by
  by_cases present : target ∈ chain
  · exact present
  · have absent := present
    have inDeleted : ∀ b, b ∈ chain → b ∈ bands.erase target := by
      intro b member
      have different : b ≠ target := by
        intro equal
        subst b
        exact absent member
      exact other_band_survives_erase bands b target different (owned b member)
    have upper := (chronOrderCheck_sound (bands.erase target) indices ticks accepted).2.2.2
      chain separated inDeleted
    omega

/-- Removing one occurrence from a duplicate-free roster removes the value. -/
theorem no_band_after_erase (bands : List ChronBand) (target : ChronBand)
    (distinct : bands.Nodup) : target ∉ bands.erase target := by
  induction bands with
  | nil => simp
  | cons head rest ih =>
    have parts := List.nodup_cons.mp distinct
    by_cases same : head = target
    · subst head
      rw [List.erase_cons_head]
      exact parts.1
    · have unequal : ¬ (head == target) := by simpa using same
      rw [List.erase_cons_tail unequal]
      intro member
      rcases List.mem_cons.mp member with equal | later
      · exact same equal.symm
      · exact ih parts.2 later

/-- A checked maximum in the reduced roster witnesses a maximum without the band. -/
theorem absent_in_maximum_of_checked_deletion (bands : List ChronBand) (target : ChronBand)
    (indices : List Nat) (ticks : List Int) (maximum : Nat)
    (distinct : bands.Nodup)
    (accepted : chronOrderCheck (bands.erase target) indices ticks = true)
    (sameSize : indices.length = maximum) :
    ∃ chain : List ChronBand, chain.Pairwise ChronSeparate ∧
      (∀ b, b ∈ chain → b ∈ bands) ∧ target ∉ chain ∧ chain.length = maximum := by
  have sound := chronOrderCheck_sound (bands.erase target) indices ticks accepted
  refine ⟨selectedBands (bands.erase target) indices, sound.2.1, ?_, ?_, ?_⟩
  · intro b member
    exact List.erase_subset (sound.2.2.1 b member)
  · intro member
    exact no_band_after_erase bands target distinct (sound.2.2.1 target member)
  · simpa only [selectedBands, List.length_map] using sameSize


/-- Both certificates refer to one duplicate-free ordered band roster. -/
def BandNecessityCertificate (bands : List ChronBand) (targetIndex : Nat)
    (wholeIndices : List Nat) (wholeTicks : List Int)
    (reducedIndices : List Nat) (reducedTicks : List Int) (needed : Bool) : Prop :=
  let target := (bands[targetIndex]?).getD ⟨0, 0⟩
  bands.Nodup ∧ targetIndex < bands.length ∧
  chronOrderCheck bands wholeIndices wholeTicks = true ∧
  chronOrderCheck (bands.erase target) reducedIndices reducedTicks = true ∧
  reducedIndices.length ≤ wholeIndices.length ∧
  (needed = true ↔ reducedIndices.length < wholeIndices.length)

instance (bands : List ChronBand) (targetIndex : Nat)
    (wholeIndices : List Nat) (wholeTicks : List Int)
    (reducedIndices : List Nat) (reducedTicks : List Int) (needed : Bool) :
    Decidable (BandNecessityCertificate bands targetIndex wholeIndices wholeTicks
      reducedIndices reducedTicks needed) := by
  unfold BandNecessityCertificate
  infer_instance

def bandNecessityCheck (bands : List ChronBand) (targetIndex : Nat)
    (wholeIndices : List Nat) (wholeTicks : List Int)
    (reducedIndices : List Nat) (reducedTicks : List Int) (needed : Bool) : Bool :=
  decide (BandNecessityCertificate bands targetIndex wholeIndices wholeTicks
    reducedIndices reducedTicks needed)

/-- The reported flag separates bands in every maximum from those absent in one. -/
theorem bandNecessityCheck_sound (bands : List ChronBand) (targetIndex : Nat)
    (wholeIndices : List Nat) (wholeTicks : List Int)
    (reducedIndices : List Nat) (reducedTicks : List Int) (needed : Bool)
    (accepted : bandNecessityCheck bands targetIndex wholeIndices wholeTicks
      reducedIndices reducedTicks needed = true) :
    let target := (bands[targetIndex]?).getD ⟨0, 0⟩
    bands.Nodup ∧ targetIndex < bands.length ∧
    ChronOrderCertificate bands wholeIndices wholeTicks ∧
    ChronOrderCertificate (bands.erase target) reducedIndices reducedTicks ∧
    (∀ chain : List ChronBand, chain.Pairwise ChronSeparate →
      (∀ b, b ∈ chain → b ∈ bands) → chain.length ≤ wholeIndices.length) ∧
    (∃ chain : List ChronBand, chain.Pairwise ChronSeparate ∧
      (∀ b, b ∈ chain → b ∈ bands) ∧ chain.length = wholeIndices.length) ∧
    (needed = true → ∀ chain : List ChronBand,
      chain.Pairwise ChronSeparate → (∀ b, b ∈ chain → b ∈ bands) →
      chain.length = wholeIndices.length → target ∈ chain) ∧
    (needed = false → ∃ chain : List ChronBand, chain.Pairwise ChronSeparate ∧
      (∀ b, b ∈ chain → b ∈ bands) ∧ target ∉ chain ∧
      chain.length = wholeIndices.length) := by
  have cert : BandNecessityCertificate bands targetIndex wholeIndices wholeTicks
      reducedIndices reducedTicks needed := of_decide_eq_true accepted
  dsimp only [BandNecessityCertificate] at cert
  have original := chronOrderCheck_sound bands wholeIndices wholeTicks cert.2.2.1
  have reduced := chronOrderCheck_sound _ reducedIndices reducedTicks cert.2.2.2.1
  refine ⟨cert.1, cert.2.1, original.1, reduced.1, original.2.2.2, ?_, ?_, ?_⟩
  · refine ⟨selectedBands bands wholeIndices, original.2.1, original.2.2.1, ?_⟩
    simp only [selectedBands, List.length_map]
  · intro isNeeded chain separated owned size
    have smaller := cert.2.2.2.2.2.mp isNeeded
    exact indispensable_of_checked_deletion bands _ reducedIndices reducedTicks
      wholeIndices.length cert.2.2.2.1 smaller chain separated owned size
  · intro notNeeded
    have notSmaller : ¬ reducedIndices.length < wholeIndices.length := by
      intro smaller
      have isNeeded := cert.2.2.2.2.2.mpr smaller
      simp_all
    have sameSize : reducedIndices.length = wholeIndices.length := by
      have upper := cert.2.2.2.2.1
      omega
    exact absent_in_maximum_of_checked_deletion bands _ reducedIndices reducedTicks wholeIndices.length
      cert.1 cert.2.2.2.1 sameSize



end Pollenomics
