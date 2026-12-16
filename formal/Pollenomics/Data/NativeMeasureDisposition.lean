import Lean

namespace Pollenomics.NativeMeasureDisposition

/-- Host-encoded predicate truth values for one source observation. -/
structure Record where
  id : Nat
  element : Bool
  unit : Bool
  family : Bool
  reported : Bool
  count : Bool
  name : Bool
  deriving Lean.FromJson

/-- First failing predicate, followed by accepted observations. -/
def category (r : Record) : Nat :=
  if !r.element then 0 else if !r.unit then 1 else if !r.family then 2
  else if !r.reported then 3 else if !r.count then 4 else if !r.name then 5 else 6

def bucket (rows : List Record) (n : Nat) : Nat :=
  match rows with
  | [] => 0
  | row :: rest => (if category row = n then 1 else 0) + bucket rest n

theorem category_bound (r : Record) : category r < 7 := by
  simp only [category]
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> try omega
  split <;> omega

/-- Each represented observation occurs in exactly one first-failure bucket. -/
theorem count_conservation (rows : List Record) :
    bucket rows 0 + bucket rows 1 + bucket rows 2 + bucket rows 3 +
      bucket rows 4 + bucket rows 5 + bucket rows 6 = rows.length := by
  induction rows with
  | nil => simp [bucket]
  | cons r rs ih =>
    have bound := category_bound r
    generalize h : category r = n at bound ⊢
    cases n with
    | zero => simp [bucket, h] at * <;> omega
    | succ n =>
      cases n with
      | zero => simp [bucket, h] at * <;> omega
      | succ n =>
        cases n with
        | zero => simp [bucket, h] at * <;> omega
        | succ n =>
          cases n with
          | zero => simp [bucket, h] at * <;> omega
          | succ n =>
            cases n with
            | zero => simp [bucket, h] at * <;> omega
            | succ n =>
              cases n with
              | zero => simp [bucket, h] at * <;> omega
              | succ n =>
                cases n with
                | zero => simp [bucket, h] at * <;> omega
                | succ n => omega

def ordered : List Record → Bool
  | [] => true
  | [_] => true
  | x :: y :: rest => x.id < y.id && ordered (y :: rest)

/-- Bind the supplied ordered records to their category and bucket vectors. -/
def check (rows : List Record) (categories counts : List Nat) : Bool :=
  decide (rows ≠ [] ∧ rows.length ≤ 512 ∧ ordered rows = true ∧
    categories = rows.map category ∧ counts = (List.range 7).map (bucket rows))

/-- Accepted batches preserve first-failure categories and observation counts. -/
theorem check_sound (rows : List Record) (categories counts : List Nat)
    (accepted : check rows categories counts = true) :
    rows ≠ [] ∧ rows.length ≤ 512 ∧ ordered rows = true ∧
    categories = rows.map category ∧ counts = (List.range 7).map (bucket rows) ∧
    bucket rows 0 + bucket rows 1 + bucket rows 2 + bucket rows 3 +
      bucket rows 4 + bucket rows 5 + bucket rows 6 = rows.length := by
  have verified := of_decide_eq_true accepted
  exact ⟨verified.1, verified.2.1, verified.2.2.1, verified.2.2.2.1,
    verified.2.2.2.2, count_conservation rows⟩

end Pollenomics.NativeMeasureDisposition
