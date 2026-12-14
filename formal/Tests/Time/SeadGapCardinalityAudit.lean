import Pollenomics.Time.SeadGapCardinality

open Pollenomics.SeadGapCardinality
open Pollenomics.SeadIntervals

example (phases reportedGaps : List (Nat × Nat)) (covered gaps hull : Nat)
    (accepted : countsCheck phases reportedGaps covered gaps hull = true) :
    (phaseTicks phases.reverse).Nodup ∧
    (phaseTicks (gapIntervals phases.reverse)).Nodup ∧
    (∀ tick, tick ∈ phaseTicks phases.reverse ↔ support phases tick) ∧
    (∀ tick, tick ∈ phaseTicks (gapIntervals phases.reverse) ↔ support reportedGaps tick) ∧
    (phaseTicks phases.reverse).length = covered ∧
    (phaseTicks (gapIntervals phases.reverse)).length = gaps ∧ covered + gaps = hull :=
  countsCheck_sound phases reportedGaps covered gaps hull accepted

example : countsCheck [(82, 83), (105, 107)] [(84, 104)] 5 21 26 = true := by decide
example : countsCheck [(82, 83), (105, 107)] [] 26 0 26 = false := by decide
example : countsCheck [(82, 83), (105, 107)] [(85, 105)] 5 21 26 = false := by decide
example : countsCheck [] [] 0 0 0 = true := by decide

#print axioms Pollenomics.SeadGapCardinality.countsCheck_sound
