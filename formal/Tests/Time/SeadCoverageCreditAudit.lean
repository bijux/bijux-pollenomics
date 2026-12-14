import Pollenomics.Time.SeadCoverageCredit

open Pollenomics.SeadCoverageCredit
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadGapCardinality
open Pollenomics.SeadPhaseSplit
open Pollenomics.SeadIntervals

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat) (accepted : sourceCreditCheck roster phases denom reported = true) :
    0 < denom ∧
    reported = (roster.map (fun claim => claim.1)).map
      (fun id => claimCredit id (coverageRows roster phases denom)) ∧
    reported.sum = (phaseTicks phases.reverse).length * denom ∧
    (∀ tick ∈ phaseTicks phases.reverse,
      (supporterIds roster tick).Nodup ∧
      (∀ id ∈ supporterIds roster tick, id ∈ roster.map (fun claim => claim.1)) ∧
      (supporterIds roster tick).length * (denom / (supporterIds roster tick).length) = denom) ∧
    (phaseTicks phases.reverse).Nodup ∧
    (∀ tick, tick ∈ phaseTicks phases.reverse ↔ support (sourceIntervals roster) tick) :=
  sourceCreditCheck_sound roster phases denom reported accepted

example : sourceCreditCheck [(0, 1, 2), (1, 1, 2)] [(1, 2)] 2 [2, 2] = true := by decide
example : sourceCreditCheck [(0, 1, 2), (1, 1, 2)] [(1, 2)] 2 [1, 3] = false := by decide
example : sourceCreditCheck [] [] 1 [] = true := by decide

#print axioms Pollenomics.SeadCoverageCredit.sourceCreditCheck_sound
