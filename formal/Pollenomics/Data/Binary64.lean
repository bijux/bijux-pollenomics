import Lean

set_option exponentiation.threshold 2048

namespace Pollenomics.Binary64

/-- The sign, exponent and trailing significand fields in a binary64 word. -/
structure Fields where
  sign : Bool
  exponent : Nat
  fraction : Nat
  deriving DecidableEq, Repr

/-- IEEE binary64 finite encodings have bounded fields and exclude exponent 2047. -/
def finite (value : Fields) : Prop :=
  value.exponent < 2047 ∧ value.fraction < 2 ^ 52

instance (value : Fields) : Decidable (finite value) := by
  unfold finite
  infer_instance

/-- A common denominator encodes every finite binary64 value without division. -/
def denominator : Nat := 2 ^ 1074

def magnitude (value : Fields) : Nat :=
  if value.exponent = 0 then value.fraction
  else (2 ^ 52 + value.fraction) * 2 ^ (value.exponent - 1)

def numerator (value : Fields) : Int :=
  if value.sign then -(Int.ofNat (magnitude value)) else Int.ofNat (magnitude value)

/-- Both signed zeros denote the same rational zero. -/
theorem signed_zero (negative : Bool) :
    numerator ⟨negative, 0, 0⟩ = 0 := by
  cases negative <;> simp [numerator, magnitude]

/-- The common denominator is strictly positive, including for subnormals. -/
theorem denominator_positive : 0 < denominator := by
  unfold denominator
  exact Nat.pow_pos (by decide)

/-- Decode exactly one 64-bit unsigned word into its three fields. -/
def decode (bits : Nat) : Fields :=
  ⟨bits / 2 ^ 63 = 1, (bits / 2 ^ 52) % 2 ^ 11, bits % 2 ^ 52⟩

/-- A represented rational agrees with the exact finite bit-field interpretation. -/
def Valid (bits : Nat) (suppliedNumerator : Int) (suppliedDenominator : Nat) : Prop :=
  bits < 2 ^ 64 ∧ finite (decode bits) ∧ 0 < suppliedDenominator ∧
  suppliedNumerator * Int.ofNat denominator = numerator (decode bits) * Int.ofNat suppliedDenominator

instance (bits : Nat) (n : Int) (d : Nat) : Decidable (Valid bits n d) := by
  unfold Valid
  infer_instance

def check (bits : Nat) (n : Int) (d : Nat) : Bool := decide (Valid bits n d)

theorem check_sound (bits : Nat) (n : Int) (d : Nat)
    (accepted : check bits n d = true) : Valid bits n d := by
  exact of_decide_eq_true accepted

theorem decoded_fraction_bound (bits : Nat) : (decode bits).fraction < 2 ^ 52 := by
  exact Nat.mod_lt _ (by decide)

theorem decoded_exponent_bound (bits : Nat) : (decode bits).exponent < 2 ^ 11 := by
  exact Nat.mod_lt _ (by decide)

theorem nonfinite_refused (bits : Nat) (n : Int) (d : Nat)
    (nonfinite : (decode bits).exponent = 2047) : check bits n d = false := by
  have invalid : ¬ Valid bits n d := by
    intro valid
    have bound := valid.2.1.1
    omega
  simp [check, invalid]

end Pollenomics.Binary64
