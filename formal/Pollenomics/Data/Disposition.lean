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

namespace Pollenomics.Disposition

/-- A hypothetical policy that checks missing values first, then swaps the two
    early outside and excluded rules. Bucket numbers retain their meaning. -/
def swappedCategory (r : Record) : Nat :=
  if r.amount.isNone then 0 else if r.excluded then 2 else if r.outside then 1
  else if r.unmapped then 3 else if r.unparameterized then 4 else 5

def swappedMass (rows : List Record) (bucket : Nat) : Nat :=
  match rows with
  | [] => 0
  | r :: rs => (if swappedCategory r = bucket then weight r else 0) + swappedMass rs bucket

/-- Predicate totals may overlap and are not a partition. Missing values have zero represented mass. -/
def predicateMass (rows : List Record) (predicate : Record → Bool) : Nat :=
  (rows.map fun r => if predicate r then weight r else 0).sum

/-- Swapping two refusal priorities cannot change retention of a represented record. -/
theorem swapped_retention (r : Record) : category r = 5 ↔ swappedCategory r = 5 := by
  simp only [category, swappedCategory]
  split <;> simp_all
  all_goals split <;> simp_all
  all_goals split <;> simp_all
  all_goals split <;> simp_all
  all_goals split <;> simp_all

theorem swapped_category_bound (r : Record) : swappedCategory r < 6 := by
  simp only [swappedCategory]
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> omega

theorem swapped_mass_conservation (rows : List Record) :
    swappedMass rows 0 + swappedMass rows 1 + swappedMass rows 2 + swappedMass rows 3 + swappedMass rows 4 + swappedMass rows 5 =
      (rows.map weight).sum := by
  induction rows with
  | nil => simp [swappedMass]
  | cons r rs ih =>
    have bound := swapped_category_bound r
    generalize h : swappedCategory r = n at bound ⊢
    cases n with
    | zero => simp [swappedMass, h] at * <;> omega
    | succ n =>
      cases n with
      | zero => simp [swappedMass, h] at * <;> omega
      | succ n =>
        cases n with
        | zero => simp [swappedMass, h] at * <;> omega
        | succ n =>
          cases n with
          | zero => simp [swappedMass, h] at * <;> omega
          | succ n =>
            cases n with
            | zero => simp [swappedMass, h] at * <;> omega
            | succ n =>
              cases n with
              | zero => simp [swappedMass, h] at * <;> omega
              | succ n => omega


def swappedEntry (r : Record) : Entry := ⟨r.id, r.amount, swappedCategory r⟩

/-- The checker compares two labelled partitions and four independent predicate masses. -/
def priorityCheck (source : List Record) (observed swapped : List Entry) (claimed alternate overlap : List Nat) : Bool :=
  check source observed claimed && decide (source.map swappedEntry = swapped) &&
  decide (alternate = (List.range 6).map (swappedMass source)) &&
  decide (overlap = [predicateMass source Record.outside, predicateMass source Record.excluded,
    predicateMass source Record.unmapped, predicateMass source Record.unparameterized])

/-- An accepted comparison is tied to the same ordered represented roster. -/
theorem priorityCheck_sound (source : List Record) (observed : List Entry)
    (swapped : List Entry) (claimed alternate overlap : List Nat)
    (accepted : priorityCheck source observed swapped claimed alternate overlap = true) :
    ordered source = true ∧ source.map entry = observed ∧
    claimed = (List.range 6).map (mass source) ∧ source.map swappedEntry = swapped ∧
    alternate = (List.range 6).map (swappedMass source) ∧
    overlap = [predicateMass source Record.outside, predicateMass source Record.excluded,
      predicateMass source Record.unmapped, predicateMass source Record.unparameterized] := by
  simp only [priorityCheck, Bool.and_eq_true, decide_eq_true_eq] at accepted
  have base := check_sound source observed claimed accepted.1.1.1
  exact ⟨base.1, base.2.1, base.2.2, accepted.1.1.2, accepted.1.2, accepted.2⟩

end Pollenomics.Disposition
