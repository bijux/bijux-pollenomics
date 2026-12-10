import Pollenomics.Pairing

open Pollenomics

theorem keyNodupDiagnostic (keys : List Key)
    (h : decide keys.Nodup = true) : keys.Nodup := by
  exact of_decide_eq_true h

theorem indexPermDiagnostic (left right : List Nat)
    (h : decide (left.Perm right) = true) : left.Perm right := by
  exact of_decide_eq_true h

theorem denominatorDiagnostic (keys : List Key)
    (h : decide (∀ key ∈ keys, 0 < key.denominator) = true) :
    ∀ key ∈ keys, 0 < key.denominator := by
  exact of_decide_eq_true h

theorem matchingDiagnostic (localKeys regionalKeys : List Key) (mapping : List Nat)
    (h : decide (∀ pair ∈ localKeys.zip mapping,
      regionalKeys[pair.2]? = some pair.1) = true) :
    ∀ pair ∈ localKeys.zip mapping, regionalKeys[pair.2]? = some pair.1 := by
  exact of_decide_eq_true h

#print axioms keyNodupDiagnostic
#print axioms indexPermDiagnostic
#print axioms denominatorDiagnostic
#print axioms matchingDiagnostic
