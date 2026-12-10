import Lean

namespace Pollenomics

/-- Exact integer pairs supplied by the adapter; rational canonicalization is outside this model. -/
structure Key where
  numerator : Int
  denominator : Nat
  deriving DecidableEq, Repr, Lean.FromJson

/-- A complete one-to-one index pairing of two distinct decoded-key lists. -/
def PairingValid (localKeys regionalKeys : List Key) (mapping : List Nat) : Prop :=
  localKeys.Nodup ∧ regionalKeys.Nodup ∧
    (∀ key ∈ localKeys, 0 < key.denominator) ∧
    (∀ key ∈ regionalKeys, 0 < key.denominator) ∧
    mapping.length = localKeys.length ∧
    mapping.Perm (List.range regionalKeys.length) ∧
    (∀ pair ∈ localKeys.zip mapping, regionalKeys[pair.2]? = some pair.1)

instance (localKeys regionalKeys : List Key) (mapping : List Nat) :
    Decidable (PairingValid localKeys regionalKeys mapping) := by
  unfold PairingValid
  infer_instance

/-- Decide the finite decoded-key pairing statement. -/
def pairingCheck (localKeys regionalKeys : List Key) (mapping : List Nat) : Bool :=
  decide (PairingValid localKeys regionalKeys mapping)

/-- Acceptance implies the complete stated decoded-key pairing relation. -/
theorem pairingCheck_sound (localKeys regionalKeys : List Key) (mapping : List Nat)
    (accepted : pairingCheck localKeys regionalKeys mapping = true) :
    PairingValid localKeys regionalKeys mapping := by
  change decide (PairingValid localKeys regionalKeys mapping) = true at accepted
  exact of_decide_eq_true accepted

end Pollenomics
