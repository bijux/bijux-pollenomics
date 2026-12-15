import Pollenomics.Data.Pairing

open Pollenomics

example (left right : Key) (leftCanonical : KeyCanonical left)
    (rightCanonical : KeyCanonical right) :
    (left.numerator * Int.ofNat right.denominator =
      right.numerator * Int.ofNat left.denominator) ↔ left = right :=
  canonical_key_equivalence left right leftCanonical rightCanonical

example : canonicalPairingCheck [{ numerator := 1, denominator := 3 }]
    [{ numerator := 1, denominator := 3 }] [0] = true := by decide
example : canonicalPairingCheck [{ numerator := 2, denominator := 6 }]
    [{ numerator := 2, denominator := 6 }] [0] = false := by decide
example : canonicalPairingCheck [{ numerator := 0, denominator := 2 }]
    [{ numerator := 0, denominator := 2 }] [0] = false := by decide
example : canonicalPairingCheck [{ numerator := -1, denominator := 3 }]
    [{ numerator := -1, denominator := 3 }] [0] = true := by decide

#print axioms Pollenomics.canonicalPairingCheck_sound
