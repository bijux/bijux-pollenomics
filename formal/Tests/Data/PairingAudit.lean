import Pollenomics.Data.Pairing

open Pollenomics

-- Restate the intended signature independently of the named predicate.
example (localKeys regionalKeys : List Key) (mapping : List Nat)
    (accepted : pairingCheck localKeys regionalKeys mapping = true) :
    localKeys.Nodup ∧ regionalKeys.Nodup ∧
      (∀ key ∈ localKeys, 0 < key.denominator) ∧
      (∀ key ∈ regionalKeys, 0 < key.denominator) ∧
      mapping.length = localKeys.length ∧
      mapping.Perm (List.range regionalKeys.length) ∧
      (∀ pair ∈ localKeys.zip mapping, regionalKeys[pair.2]? = some pair.1) := by
  exact pairingCheck_sound localKeys regionalKeys mapping accepted

example : pairingCheck [{ numerator := 1, denominator := 3 }]
    [{ numerator := 1, denominator := 3 }] [0] = true := by decide
example : pairingCheck [{ numerator := 1, denominator := 3 }]
    [{ numerator := 2, denominator := 3 }] [0] = false := by decide
example : pairingCheck [{ numerator := 1, denominator := 3 }]
    [{ numerator := 1, denominator := 3 }] [1] = false := by decide

#print axioms Pollenomics.pairingCheck_sound
