import Pollenomics.Time.SeadCoverageCredit

open Pollenomics.SeadCoverageCredit

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat)
    (accepted : sourceCreditCheck roster phases denom reported = true)
    (a b : Nat × Nat × Nat) (ha : a ∈ roster) (hb : b ∈ roster)
    (same : a.2 = b.2) :
    claimCredit a.1 (coverageRows roster phases denom) =
      claimCredit b.1 (coverageRows roster phases denom) :=
  sourceCreditCheck_coextensive roster phases denom reported accepted a b ha hb same

example : sourceCreditCheck [(0, 1, 2), (1, 1, 2)] [(1, 2)] 2 [2, 2] = true := by decide
example : sourceCreditCheck [(0, 1, 2), (0, 1, 2)] [(1, 2)] 2 [2, 2] = false := by decide

#print axioms Pollenomics.SeadCoverageCredit.sourceCreditCheck_coextensive
