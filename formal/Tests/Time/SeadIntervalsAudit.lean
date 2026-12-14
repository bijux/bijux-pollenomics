import Pollenomics.Time.SeadIntervals

open Pollenomics.SeadIntervals

example (items phases : List (Nat × Nat)) (lo hi : Nat)
    (accepted : phasesCheck items phases = true) :
    separated phases.reverse ∧
    ((∃ tick, lo ≤ tick ∧ tick ≤ hi ∧ support phases tick) ↔
     (∃ tick, lo ≤ tick ∧ tick ≤ hi ∧ support items tick)) :=
  phasesCheck_sound items phases lo hi accepted

example : phasesCheck [(82, 82), (83, 83), (105, 107)] [(82, 83), (105, 107)] = true := by decide
example : phasesCheck [(82, 82), (83, 83), (105, 107)] [(82, 107)] = false := by decide

#print axioms Pollenomics.SeadIntervals.phasesCheck_sound
