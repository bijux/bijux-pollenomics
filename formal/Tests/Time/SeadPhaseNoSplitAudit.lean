import Pollenomics.Time.SeadPhaseSplit

open Pollenomics.SeadPhaseSplit
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadIntervals

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi windowLo windowHi : Nat) (accepted : sourceNoSplitCheck roster phases lo hi = true) :
    (lo, hi) ∈ phases ∧ separated phases.reverse ∧
    ((∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support phases tick) ↔
     (∃ tick, windowLo ≤ tick ∧ tick ≤ windowHi ∧ support (sourceIntervals roster) tick)) ∧
    ¬ ∃ withdrawn, splits (supporterIds roster) lo hi withdrawn :=
  sourceNoSplitCheck_sound roster phases lo hi windowLo windowHi accepted

example : sourceNoSplitCheck [(0, 1, 5), (1, 5, 7)] [(1, 7)] 1 7 = true := by decide
example : sourceNoSplitCheck [(0, 1, 2), (1, 2, 4), (2, 4, 5)] [(1, 5)] 1 5 = false := by decide

#print axioms Pollenomics.SeadPhaseSplit.sourceNoSplitCheck_sound
