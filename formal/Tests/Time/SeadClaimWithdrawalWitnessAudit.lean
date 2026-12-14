import Pollenomics.Time.SeadClaimWithdrawal

open Pollenomics.SeadClaimWithdrawal

example (roster : List (Nat × Nat × Nat)) (tick budget : Nat)
    (accepted : resilienceCheck roster tick budget false = true) :
    ∃ withdrawn : List Nat, withdrawn.length ≤ budget ∧
      survives (supporterIds roster tick) withdrawn = false :=
  resilienceCheck_vulnerable_witness roster tick budget accepted

#print axioms Pollenomics.SeadClaimWithdrawal.resilienceCheck_vulnerable_witness
