import Pollenomics.Time.SeadSingleSplit

open Pollenomics.SeadSingleSplit
open Pollenomics.SeadClaimWithdrawal

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (lo hi : Nat) (selected : List Nat) (accepted : singleRosterCheck roster phases lo hi selected = true) :
    ∀ claim ∈ roster, claim.1 ∈ selected ↔
      ∃ a t b, lo ≤ a ∧ a < t ∧ t < b ∧ b ≤ hi ∧
        survives (supporterIds roster a) [claim.1] = true ∧
        supporterIds roster t = [claim.1] ∧
        survives (supporterIds roster b) [claim.1] = true :=
  singleRosterCheck_sole roster phases lo hi selected accepted

example : singleRosterCheck [(0, 1, 2), (1, 2, 4), (2, 4, 5)] [(1, 5)] 1 5 [1] = true := by decide
example : singleRosterCheck [(0, 1, 2), (1, 2, 4), (2, 4, 5)] [(1, 5)] 1 5 [] = false := by decide
example : singleRosterCheck [(0, 1, 5), (1, 5, 7)] [(1, 7)] 1 7 [0] = false := by decide
example : singleRosterCheck [(0, 1, 5), (1, 5, 7)] [(1, 7)] 1 7 [] = true := by decide

#print axioms Pollenomics.SeadSingleSplit.singleRosterCheck_sole
