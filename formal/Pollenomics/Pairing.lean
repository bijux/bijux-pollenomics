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

/-- The executable check uses the list permutation algorithm directly. -/
def PairingCheckable (localKeys regionalKeys : List Key) (mapping : List Nat) : Prop :=
  localKeys.Nodup ∧ regionalKeys.Nodup ∧
    (∀ key ∈ localKeys, 0 < key.denominator) ∧
    (∀ key ∈ regionalKeys, 0 < key.denominator) ∧
    mapping.length = localKeys.length ∧
    mapping.isPerm (List.range regionalKeys.length) = true ∧
    (∀ pair ∈ localKeys.zip mapping, regionalKeys[pair.2]? = some pair.1)

instance (localKeys regionalKeys : List Key) (mapping : List Nat) :
    Decidable (PairingCheckable localKeys regionalKeys mapping) := by
  unfold PairingCheckable
  infer_instance

/-- A successful executable permutation check gives a permutation witness. -/
theorem isPerm_sound : ∀ (left right : List Nat), left.isPerm right = true → left.Perm right
  | [], [], _ => .nil
  | [], _ :: _, accepted => by simp [List.isPerm] at accepted
  | a :: left, right, accepted => by
      have parts : right.contains a = true ∧ left.isPerm (right.erase a) = true := by
        simpa [List.isPerm] using accepted
      have member : a ∈ right := List.contains_iff_mem.mp parts.1
      exact ((isPerm_sound left _ parts.2).cons a).trans (List.perm_cons_erase member).symm

/-- Decide the finite decoded-key pairing conditions. -/
def pairingCheck (localKeys regionalKeys : List Key) (mapping : List Nat) : Bool :=
  decide (PairingCheckable localKeys regionalKeys mapping)

/-- Acceptance implies the complete stated decoded-key pairing relation. -/
theorem pairingCheck_sound (localKeys regionalKeys : List Key) (mapping : List Nat)
    (accepted : pairingCheck localKeys regionalKeys mapping = true) :
    PairingValid localKeys regionalKeys mapping := by
  change decide (PairingCheckable localKeys regionalKeys mapping) = true at accepted
  have checked := of_decide_eq_true accepted
  rcases checked with ⟨distinctLocal, distinctRegional, positiveLocal, positiveRegional,
    lengthMatches, permutation, matching⟩
  exact ⟨distinctLocal, distinctRegional, positiveLocal, positiveRegional, lengthMatches,
    isPerm_sound mapping _ permutation, matching⟩

end Pollenomics
