import Pollenomics.Statistics.FiniteMedian

open Pollenomics.FiniteMedian

#print axioms Pollenomics.FiniteMedian.finite_median_minimizes

-- A one-count Bernoulli law with four zero outcomes and one one outcome.
example : slope 0 [0, 0, 0, 0, 1] ≥ 0 ∧ leftSlope 0 [0, 0, 0, 0, 1] ≥ 0 := by decide
example : loss 0 [0, 0, 0, 0, 5] < loss 1 [0, 0, 0, 0, 5] := by decide
-- Both endpoints minimize a balanced two-atom absolute loss.
example : loss 0 [0, 2] = loss 2 [0, 2] := by decide

example : check [0, 0, 0, 0, 5] 0 = true := by decide
example : check [0, 0, 0, 0, 5] 1 = false := by decide
example : check [] 0 = false := by decide
