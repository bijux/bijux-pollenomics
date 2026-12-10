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

/-- Removing a present index preserves the remaining permutation constructively. -/
theorem perm_cons_erase_sound (a : Nat) : ∀ (xs : List Nat), a ∈ xs → xs.Perm (a :: xs.erase a)
  | [], member => by cases member
  | b :: tail, member => by
      by_cases equal : b = a
      · subst b
        simpa only [List.erase_cons_head] using (List.Perm.refl (a :: tail))
      · have tailMember : a ∈ tail := by
          rcases List.mem_cons.mp member with head | rest
          · exact False.elim (equal head.symm)
          · exact rest
        have unequal : ¬ (b == a) := by simpa using equal
        have moved : (b :: tail).Perm (a :: b :: tail.erase a) :=
          ((perm_cons_erase_sound a tail tailMember).cons b).trans (List.Perm.swap ..)
        simpa only [List.erase_cons_tail unequal] using moved

/-- A successful executable permutation check gives a permutation witness. -/
theorem isPerm_sound : ∀ (left right : List Nat), left.isPerm right = true → left.Perm right
  | [], [], _ => .nil
  | [], _ :: _, accepted => by simp [List.isPerm] at accepted
  | a :: left, right, accepted => by
      have parts : right.contains a = true ∧ left.isPerm (right.erase a) = true := by
        simpa [List.isPerm] using accepted
      have member : a ∈ right := List.contains_iff_mem.mp parts.1
      exact ((isPerm_sound left _ parts.2).cons a).trans (perm_cons_erase_sound a right member).symm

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
