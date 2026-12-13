import Pollenomics.Time.DepthOrder

open Pollenomics

example (bands : List ChronBand) (indices : List Nat) (ticks : List Int)
    (accepted : chronOrderCheck bands indices ticks = true) :
    ChronOrderCertificate bands indices ticks ∧
    (selectedBands bands indices).Pairwise ChronSeparate ∧
    (∀ b, b ∈ selectedBands bands indices → b ∈ bands) ∧
    (∀ chain : List ChronBand, chain.Pairwise ChronSeparate →
      (∀ b, b ∈ chain → b ∈ bands) → chain.length ≤ indices.length) :=
  chronOrderCheck_sound bands indices ticks accepted

#print axioms Pollenomics.chronOrderCheck_sound
