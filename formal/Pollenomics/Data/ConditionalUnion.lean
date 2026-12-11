import Lean

namespace Pollenomics

/-- Bounds from the finite-set cardinality identity and intersection limits. -/
theorem conditionalUnion_bounds (a b intersection union : Nat)
    (ia : intersection ≤ a) (ib : intersection ≤ b)
    (cardinality : union + intersection = a + b) :
    a ≤ union ∧ b ≤ union ∧ union ≤ a + b := by
  exact ⟨by omega, by omega, by omega⟩

/-- A missing category admits arbitrarily large unions under disjointness. -/
theorem omittedCategory_unbounded (known cap : Nat) :
    ∃ missing union : Nat, known ≤ union ∧ cap < union ∧ union = known + missing := by
  exact ⟨cap + 1, known + cap + 1, by omega, by omega, by omega⟩

/-- Pointwise lower bounds on lists with the same owner axis. -/
inductive PointwiseLe : List Nat → List Nat → Prop
  | nil : PointwiseLe [] []
  | cons {a b : Nat} {left right : List Nat} :
      a ≤ b → PointwiseLe left right → PointwiseLe (a :: left) (b :: right)

/-- Pointwise lower bounds add when owner universes are disjoint. -/
theorem disjointOwner_lower_sum (bounds actual : List Nat)
    (pointwise : PointwiseLe bounds actual) : bounds.sum ≤ actual.sum := by
  induction pointwise with
  | nil => simp
  | cons head tail ih =>
    simp only [List.sum_cons]
    omega

end Pollenomics

namespace Pollenomics

structure ConditionalUnionRow where
  owner : Nat
  first : Option Nat
  second : Option Nat
  lower : Option Nat
  upper : Option Nat
  deriving Lean.FromJson

def cellLower (first second : Option Nat) : Option Nat :=
  match first, second with
  | none, none => none
  | some a, none => some a
  | none, some b => some b
  | some a, some b => some (max a b)

def cellUpper (first second : Option Nat) : Option Nat :=
  match first, second with
  | some a, some b => some (a + b)
  | _, _ => none

def rowMatches (row : ConditionalUnionRow) : Bool :=
  decide (0 < row.owner ∧ row.lower = cellLower row.first row.second ∧
    row.upper = cellUpper row.first row.second)

def aggregateLower (rows : List ConditionalUnionRow) : Option Nat :=
  if rows.any (fun row => row.lower.isSome) then
    some ((rows.map fun row => row.lower.getD 0).sum)
  else none

def aggregateUpper (rows : List ConditionalUnionRow) : Option Nat :=
  if rows.all (fun row => row.upper.isSome) then
    some ((rows.map fun row => row.upper.getD 0).sum)
  else none

/-- Check declared disjoint owners and omission-preserving union bounds. -/
def conditionalUnionCheck (rows : List ConditionalUnionRow) (disjoint : Bool)
    (lower upper : Option Nat) : Bool :=
  decide (rows ≠ [] ∧ (rows.map fun row => row.owner).Nodup ∧ disjoint = true ∧
    rows.all rowMatches = true ∧ lower = aggregateLower rows ∧ upper = aggregateUpper rows)

/-- Accepted records bind owner identity, declared assumption and computed bounds. -/
theorem conditionalUnionCheck_sound (rows : List ConditionalUnionRow) (disjoint : Bool)
    (lower upper : Option Nat)
    (accepted : conditionalUnionCheck rows disjoint lower upper = true) :
    rows ≠ [] ∧ (rows.map fun row => row.owner).Nodup ∧ disjoint = true ∧
      rows.all rowMatches = true ∧ lower = aggregateLower rows ∧ upper = aggregateUpper rows := by
  exact of_decide_eq_true accepted

end Pollenomics
