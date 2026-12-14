import Pollenomics.Time.SeadSingleSplit

open Pollenomics.SeadSingleSplit
open Pollenomics.SeadPhaseSplit
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadIntervals

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi windowLo windowHi : Nat) (selected : List Nat)
    (accepted : singleRosterCheck roster phases lo hi selected = true) :
    (lo, hi) ∈ phases ∧ separated phases.reverse ∧
    ((∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support phases tick) ↔
     (∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support (sourceIntervals roster) tick)) ∧
    selected.Nodup ∧
    (∀ id ∈ selected, ∃ claim ∈ roster, claim.1 = id) ∧
    (∀ claim ∈ roster, claim.1 ∈ selected ↔ splits (supporterIds roster) lo hi [claim.1]) :=
  singleRosterCheck_sound roster phases lo hi windowLo windowHi selected accepted

#print axioms Pollenomics.SeadSingleSplit.singleRosterCheck_sound
