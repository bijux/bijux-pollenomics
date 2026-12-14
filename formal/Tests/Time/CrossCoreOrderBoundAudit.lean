import Pollenomics.Time.CrossCoreOrder

open Pollenomics

example (roster kept : List Int) (pairs : List (Int × Int))
    (distinct : kept.Nodup) (owned : ∀ x, x ∈ kept → x ∈ roster)
    (vertices : (crossOrderVertices pairs).Nodup)
    (pairsOwned : ∀ pair, pair ∈ pairs → pair.1 ∈ roster ∧ pair.2 ∈ roster)
    (incompatible : ∀ pair, pair ∈ pairs → ¬ (pair.1 ∈ kept ∧ pair.2 ∈ kept)) :
    kept.length + pairs.length ≤ roster.length :=
  crossOrder_exclusion_bound roster kept pairs distinct owned vertices pairsOwned incompatible

#print axioms Pollenomics.crossOrder_exclusion_bound
