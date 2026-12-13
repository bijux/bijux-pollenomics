import Pollenomics.Time.DepthOrder

open Pollenomics

example (bands : List ChronBand) (ticks : List Int)
    (separated : bands.Pairwise ChronSeparate)
    (hitting : ∀ b, b ∈ bands → ∃ t, t ∈ ticks ∧ ChronHit b t) :
    bands.length ≤ ticks.length :=
  separated_chain_hitting_bound bands ticks separated hitting

#print axioms Pollenomics.separated_chain_hitting_bound
