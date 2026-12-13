import Lean

namespace Pollenomics.OptionalAgeExtrema

/-- The output must be a present source value no greater than any present input. -/
def youngest (values : List (Option Int)) (result : Option Int) : Prop :=
  match result with
  | none => ∀ value ∈ values, value = none
  | some age => some age ∈ values ∧ ∀ value ∈ values, ∀ x, value = some x → age ≤ x

/-- The output must be a present source value no smaller than any present input. -/
def oldest (values : List (Option Int)) (result : Option Int) : Prop :=
  match result with
  | none => ∀ value ∈ values, value = none
  | some age => some age ∈ values ∧ ∀ value ∈ values, ∀ x, value = some x → x ≤ age

instance (values : List (Option Int)) (result : Option Int) : Decidable (youngest values result) := by
  unfold youngest
  split <;> infer_instance

instance (values : List (Option Int)) (result : Option Int) : Decidable (oldest values result) := by
  unfold oldest
  split <;> infer_instance

def check (young old : List (Option Int)) (resultYoung resultOld : Option Int) : Bool :=
  decide (youngest young resultYoung ∧ oldest old resultOld)

theorem check_sound (young old : List (Option Int)) (resultYoung resultOld : Option Int)
    (accepted : check young old resultYoung resultOld = true) :
    youngest young resultYoung ∧ oldest old resultOld := of_decide_eq_true accepted

/-- A present zero is the youngest exactly when no present input is negative. -/
theorem zero_youngest (values : List (Option Int)) (result : Option Int)
    (valid : youngest values result) (zeroPresent : some 0 ∈ values) :
    result = some 0 ↔ ∀ value ∈ values, ∀ x, value = some x → 0 ≤ x := by
  cases result with
  | none =>
    simp only [youngest] at valid
    have impossible := valid (some 0) zeroPresent
    simp at impossible
  | some age =>
    simp only [youngest] at valid
    constructor
    · intro h value member x equal
      cases h
      exact valid.2 value member x equal
    · intro nonnegative
      have atZero := valid.2 (some 0) zeroPresent 0 rfl
      have agePositive := nonnegative (some age) valid.1 age rfl
      have equal : age = 0 := by omega
      simp [equal]

end Pollenomics.OptionalAgeExtrema
