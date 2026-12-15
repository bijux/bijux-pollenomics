import Lean

namespace Pollenomics

/-- Integer numerator and natural denominator supplied by the adapter. -/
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

/-- Reduced keys have a positive denominator and coprime numerator magnitude. -/
def KeyCanonical (key : Key) : Prop :=
  0 < key.denominator ∧ Nat.gcd key.numerator.natAbs key.denominator = 1

/-- Cross multiplication compares the rational values of positive-denominator keys. -/
def KeyEquivalent (left right : Key) : Prop :=
  left.numerator * Int.ofNat right.denominator = right.numerator * Int.ofNat left.denominator

theorem canonical_key_unique (left right : Key)
    (leftCanonical : KeyCanonical left) (rightCanonical : KeyCanonical right)
    (equivalent : KeyEquivalent left right) : left = right := by
  have rightNonzero : right.denominator ≠ 0 := Nat.ne_of_gt rightCanonical.1
  have absEqual := congrArg Int.natAbs equivalent
  simp only [Int.natAbs_mul] at absEqual
  change left.numerator.natAbs * right.denominator = right.numerator.natAbs * left.denominator at absEqual
  have leftCoprime : Nat.Coprime left.denominator left.numerator.natAbs := by
    unfold Nat.Coprime
    rw [Nat.gcd_comm]
    exact leftCanonical.2
  have rightCoprime : Nat.Coprime right.denominator right.numerator.natAbs := by
    unfold Nat.Coprime
    rw [Nat.gcd_comm]
    exact rightCanonical.2
  have leftDivides : left.denominator ∣ left.numerator.natAbs * right.denominator := by
    rw [absEqual]
    exact Nat.dvd_mul_left _ _
  have rightDivides : right.denominator ∣ right.numerator.natAbs * left.denominator := by
    rw [← absEqual]
    exact Nat.dvd_mul_left _ _
  have denominatorEqual : left.denominator = right.denominator :=
    Nat.dvd_antisymm (leftCoprime.dvd_of_dvd_mul_left leftDivides)
      (rightCoprime.dvd_of_dvd_mul_left rightDivides)
  have factorNonzero : Int.ofNat right.denominator ≠ 0 := by exact Int.ofNat_ne_zero.mpr rightNonzero
  have numeratorEqual : left.numerator = right.numerator := by
    apply Int.eq_of_mul_eq_mul_right factorNonzero
    simpa [KeyEquivalent, denominatorEqual] using equivalent
  cases left
  cases right
  simp_all

/-- Reduced positive-denominator keys are equal exactly when their rationals agree. -/
theorem canonical_key_equivalence (left right : Key)
    (leftCanonical : KeyCanonical left) (rightCanonical : KeyCanonical right) :
    KeyEquivalent left right ↔ left = right := by
  constructor
  · exact canonical_key_unique left right leftCanonical rightCanonical
  · intro equal
    subst right
    rfl

instance (key : Key) : Decidable (KeyCanonical key) := by
  unfold KeyCanonical
  infer_instance

def canonicalKeyCheck (key : Key) : Bool := decide (KeyCanonical key)

theorem canonicalKeyCheck_sound (key : Key)
    (accepted : canonicalKeyCheck key = true) : KeyCanonical key := by
  exact of_decide_eq_true accepted


/-- Require the pairing and canonical form for both supplied key rosters. -/
def canonicalPairingCheck (localKeys regionalKeys : List Key) (mapping : List Nat) : Bool :=
  pairingCheck localKeys regionalKeys mapping &&
    localKeys.all canonicalKeyCheck && regionalKeys.all canonicalKeyCheck

/-- Accepted rosters are canonical and satisfy the existing pairing relation. -/
theorem canonicalPairingCheck_sound (localKeys regionalKeys : List Key) (mapping : List Nat)
    (accepted : canonicalPairingCheck localKeys regionalKeys mapping = true) :
    PairingValid localKeys regionalKeys mapping ∧
      (∀ key ∈ localKeys, KeyCanonical key) ∧ (∀ key ∈ regionalKeys, KeyCanonical key) := by
  have conditions := Bool.and_eq_true_iff.mp accepted
  have earlier := Bool.and_eq_true_iff.mp conditions.1
  refine ⟨pairingCheck_sound localKeys regionalKeys mapping earlier.1, ?_, ?_⟩
  · intro key member
    exact canonicalKeyCheck_sound key ((List.all_eq_true.mp earlier.2) key member)
  · intro key member
    exact canonicalKeyCheck_sound key ((List.all_eq_true.mp conditions.2) key member)


end Pollenomics
