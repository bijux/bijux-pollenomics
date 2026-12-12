import Lean

namespace Pollenomics.Disposition

/-- A source observation, with missing counts distinct from explicit zero. -/
structure Record where
  id : Nat
  amount : Option Nat
  outside : Bool
  excluded : Bool
  unmapped : Bool
  unparameterized : Bool
  deriving BEq, DecidableEq, Repr, Lean.FromJson

/-- Missing, outside, excluded, unmapped, unparameterized, then retained. -/
def category (r : Record) : Nat :=
  if r.amount.isNone then 0 else if r.outside then 1 else if r.excluded then 2
  else if r.unmapped then 3 else if r.unparameterized then 4 else 5

def weight (r : Record) : Nat := r.amount.getD 0

def mass (rows : List Record) (bucket : Nat) : Nat :=
  match rows with
  | [] => 0
  | r :: rs => (if category r = bucket then weight r else 0) + mass rs bucket

theorem category_bound (r : Record) : category r < 6 := by
  simp only [category]
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> omega

/-- Every finite record's mass belongs to exactly one first-failure bucket. -/
theorem mass_conservation (rows : List Record) :
    mass rows 0 + mass rows 1 + mass rows 2 + mass rows 3 + mass rows 4 + mass rows 5 =
      (rows.map weight).sum := by
  induction rows with
  | nil => simp [mass]
  | cons r rs ih =>
    have bound := category_bound r
    generalize h : category r = n at bound ⊢
    cases n with
    | zero => simp [mass, h] at * <;> omega
    | succ n =>
      cases n with
      | zero => simp [mass, h] at * <;> omega
      | succ n =>
        cases n with
        | zero => simp [mass, h] at * <;> omega
        | succ n =>
          cases n with
          | zero => simp [mass, h] at * <;> omega
          | succ n =>
            cases n with
            | zero => simp [mass, h] at * <;> omega
            | succ n =>
              cases n with
              | zero => simp [mass, h] at * <;> omega
              | succ n => omega

/-- Strict ordering authenticates uniqueness of the host-supplied numeric identities. -/
def ordered : List Record → Bool
  | [] => true
  | [_] => true
  | x :: y :: xs => x.id < y.id && ordered (y :: xs)

structure Entry where
  id : Nat
  amount : Option Nat
  category : Nat
  deriving BEq, DecidableEq, Repr, Lean.FromJson

def entry (r : Record) : Entry := ⟨r.id, r.amount, category r⟩

def check (source : List Record) (observed : List Entry) (claimed : List Nat) : Bool :=
  ordered source && decide (source.map entry = observed) &&
    decide (claimed = (List.range 6).map (mass source))

/-- Accepted ledgers match each supplied identity, amount and first-failure category. -/
theorem check_sound (source : List Record) (observed : List Entry) (claimed : List Nat)
    (accepted : check source observed claimed = true) :
    ordered source = true ∧ source.map entry = observed ∧
      claimed = (List.range 6).map (mass source) := by
  simp only [check, Bool.and_eq_true, decide_eq_true_eq] at accepted
  exact ⟨accepted.1.1, accepted.1.2, accepted.2⟩

end Pollenomics.Disposition
