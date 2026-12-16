import Lean

namespace Pollenomics.CanonicalInteger

structure Witness where
  negative : Bool
  magnitude : Nat
  deriving Lean.FromJson, Repr, DecidableEq

def encode : Int → Witness
  | .ofNat n => ⟨false, n⟩
  | .negSucc n => ⟨true, n + 1⟩

def decode (w : Witness) : Int :=
  if w.negative then -(w.magnitude : Int) else (w.magnitude : Int)

def check (w : Witness) (value : Int) : Bool :=
  decide (encode value = w)

theorem decode_encode (value : Int) : decode (encode value) = value := by
  cases value with
  | ofNat n => simp [decode, encode]
  | negSucc n => rfl

theorem check_sound (w : Witness) (value : Int) (accepted : check w value = true) :
    decode w = value ∧ w = encode value := by
  have eq : encode value = w := of_decide_eq_true accepted
  subst w
  exact ⟨decode_encode value, rfl⟩

end Pollenomics.CanonicalInteger
