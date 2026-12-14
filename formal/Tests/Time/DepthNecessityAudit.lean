import Pollenomics.Time.DepthNecessity

open Pollenomics

example (bands : List ChronBand) (targetIndex : Nat)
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
      chain.length = wholeIndices.length) :=
  bandNecessityCheck_sound bands targetIndex wholeIndices wholeTicks
    reducedIndices reducedTicks needed accepted

example : bandNecessityCheck [⟨1, 1⟩, ⟨2, 3⟩, ⟨3, 4⟩, ⟨5, 5⟩]
    0 [0, 1, 3] [1, 3, 5] [0, 2] [3, 5] true = true := by decide

example : bandNecessityCheck [⟨1, 1⟩, ⟨2, 3⟩, ⟨3, 4⟩, ⟨5, 5⟩]
    1 [0, 1, 3] [1, 3, 5] [0, 1, 2] [1, 4, 5] false = true := by decide

example : bandNecessityCheck [⟨1, 1⟩, ⟨2, 3⟩, ⟨3, 4⟩, ⟨5, 5⟩]
    0 [0, 1, 3] [1, 3, 5] [0, 2] [3, 5] false = false := by decide

#print axioms Pollenomics.bandNecessityCheck_sound
