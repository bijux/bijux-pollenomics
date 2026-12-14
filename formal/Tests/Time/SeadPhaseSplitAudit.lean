import Pollenomics.Time.SeadPhaseSplit

open Pollenomics.SeadPhaseSplit
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadIntervals

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi best a t b windowLo windowHi : Nat)
    (accepted : sourceSplitCheck roster phases lo hi best a t b = true) :
    (lo, hi) ∈ phases ∧ separated phases.reverse ∧
    ((∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support phases tick) ↔
     (∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support (sourceIntervals roster) tick)) ∧
    (∃ withdrawn, withdrawn.length = best ∧ splits (supporterIds roster) lo hi withdrawn) ∧
    (∀ withdrawn, splits (supporterIds roster) lo hi withdrawn → best ≤ withdrawn.length) :=
  sourceSplitCheck_sound roster phases lo hi best a t b windowLo windowHi accepted

example : sourceSplitCheck [(0, 1, 2), (1, 2, 4), (2, 4, 5)] [(1, 5)] 1 5 1 1 3 5 = true := by decide
example : sourceSplitCheck [(0, 1, 2), (1, 2, 4), (2, 4, 5)] [(1, 5)] 1 5 0 1 3 5 = false := by decide

#print axioms Pollenomics.SeadPhaseSplit.sourceSplitCheck_sound
