import Pollenomics.Time.SeadClaimWithdrawal

open Pollenomics.SeadClaimWithdrawal

example (roster : List (Nat × Nat × Nat)) (tick budget : Nat) (robust : Bool)
    (accepted : resilienceCheck roster tick budget robust = true) :
    (robust = true ↔ ∀ withdrawn : List Nat, withdrawn.length ≤ budget →
      survives (supporterIds roster tick) withdrawn = true) :=
  resilienceCheck_sound roster tick budget robust accepted

example : resilienceCheck [(0, 1, 3), (1, 2, 4)] 2 1 true = true := by decide
example : resilienceCheck [(0, 1, 3), (1, 2, 4)] 1 1 true = false := by decide
example : resilienceCheck [(0, 1, 3), (0, 2, 4)] 2 1 true = false := by decide
example : resilienceCheck [] 0 0 false = true := by decide

#print axioms Pollenomics.SeadClaimWithdrawal.resilienceCheck_sound
