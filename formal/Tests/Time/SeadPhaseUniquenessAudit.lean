import Pollenomics.Time.SeadPhaseUniqueness

open Pollenomics.SeadPhaseUniqueness
open Pollenomics.SeadIntervals

example (items phases : List (Nat × Nat)) (accepted : uniqueCheck items phases = true) :
    ascending phases ∧ (∀ tick, support phases tick ↔ support items tick) ∧
    (∀ alternatives, ascending alternatives →
      (∀ tick, support alternatives tick ↔ support items tick) → alternatives = phases) :=
  uniqueCheck_sound items phases accepted

example : uniqueCheck [] [] = true := by decide
example : uniqueCheck [(1, 1), (2, 2)] [(1, 2)] = true := by decide
example : uniqueCheck [(1, 1), (3, 3)] [(1, 3)] = false := by decide
example : uniqueCheck [(1, 1), (2, 2)] [(1, 1), (2, 2)] = false := by decide

#print axioms Pollenomics.SeadPhaseUniqueness.uniqueCheck_sound
