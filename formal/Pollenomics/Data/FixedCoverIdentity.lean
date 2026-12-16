import Lean

namespace Pollenomics.FixedCoverIdentity

structure Rational where
  numerator : Int
  denominator : Nat
  deriving Lean.FromJson, Repr, DecidableEq

structure InputKey where
  core : String
  site : Nat
  dataset : Nat
  unit : Nat
  window : List Int
  samples : List Nat
  counts : List Nat
  factors : List Rational
  ppe : List Rational
  deriving Lean.FromJson, Repr, DecidableEq

structure Entry where
  key : InputKey
  cover : List Rational
  deriving Lean.FromJson, Repr

def validRational (value : Rational) : Bool := decide (0 < value.denominator)

def valid (entry : Entry) : Bool :=
  decide (entry.key.core ≠ "" ∧ 0 < entry.key.site ∧ 0 < entry.key.dataset ∧
    0 < entry.key.unit ∧ entry.key.window.length = 2 ∧ entry.key.samples.Nodup ∧
    entry.key.counts.length = 2 ∧ entry.key.factors.length = 2 ∧
    entry.key.ppe.length = 2 ∧ entry.cover.length = 2) &&
  entry.key.factors.all validRational && entry.key.ppe.all validRational && entry.cover.all validRational

def compatible (left right : Entry) : Bool :=
  decide (left.key ≠ right.key ∨ left.cover = right.cover)

def check (entries : List Entry) : Bool :=
  decide (entries ≠ [] ∧ entries.length ≤ 128) && entries.all valid &&
    entries.all (fun left => entries.all (compatible left))

theorem check_sound (entries : List Entry) (accepted : check entries = true)
    (left right : Entry) (leftMember : left ∈ entries) (rightMember : right ∈ entries)
    (same : left.key = right.key) : left.cover = right.cover := by
  simp only [check, Bool.and_eq_true] at accepted
  have outer := (List.all_eq_true.mp accepted.2) left leftMember
  have inner := (List.all_eq_true.mp outer) right rightMember
  have h : left.key ≠ right.key ∨ left.cover = right.cover := of_decide_eq_true inner
  exact h.resolve_left (fun ne => ne same)

end Pollenomics.FixedCoverIdentity
