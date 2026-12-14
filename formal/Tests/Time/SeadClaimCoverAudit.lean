import Pollenomics.Time.SeadClaimCover

open Pollenomics.SeadClaimCover
open Pollenomics.SeadIntervals

example (roster selected phases : List (Nat × Nat)) (witnesses : List Nat)
    (accepted : coverCheck roster selected phases witnesses = true) :
    (∀ claim ∈ selected, claim ∈ roster) ∧
    (∀ tick, support selected tick ↔ support roster tick) ∧
    (∀ candidate : List (Nat × Nat),
      (∀ claim ∈ candidate, claim ∈ roster) →
      (∀ tick, support roster tick → support candidate tick) →
      selected.length ≤ candidate.length) :=
  coverCheck_sound roster selected phases witnesses accepted

example : coverCheck [(1, 3), (2, 5), (5, 7)] [(1, 3), (2, 5), (5, 7)] [(1, 7)] [1, 4, 6] = true := by decide
example : coverCheck [(1, 3), (2, 5), (5, 7)] [(1, 3), (5, 7)] [(1, 7)] [1, 6] = false := by decide
example : coverCheck [(1, 3), (2, 5)] [(1, 3), (2, 5)] [(1, 5)] [1, 3] = false := by decide
example : coverCheck [] [] [] [] = true := by decide

#print axioms Pollenomics.SeadClaimCover.coverCheck_sound
