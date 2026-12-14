import Pollenomics.Time.SeadCoverageCredit

open Pollenomics.SeadCoverageCredit
open Pollenomics.SeadClaimWithdrawal
open Pollenomics.SeadGapCardinality

example (roster : List (Nat × Nat × Nat)) (phases : List (Nat × Nat))
    (denom : Nat) (reported : List Nat) (accepted : sourceCreditCheck roster phases denom reported = true) :
    ∀ tick ∈ phaseTicks phases.reverse, ∀ weight : Nat → Nat,
      (∀ id ∈ roster.map (fun claim => claim.1), id ∉ supporterIds roster tick → weight id = 0) →
      (∀ a ∈ supporterIds roster tick, ∀ b ∈ supporterIds roster tick, weight a = weight b) →
      ((roster.map (fun claim => claim.1)).map weight).sum = denom →
      ∀ id ∈ supporterIds roster tick, weight id = denom / (supporterIds roster tick).length :=
  sourceCreditCheck_unique roster phases denom reported accepted

#print axioms Pollenomics.SeadCoverageCredit.sourceCreditCheck_unique
