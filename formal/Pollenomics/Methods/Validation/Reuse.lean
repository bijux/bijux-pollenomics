import Lean

namespace Pollenomics.Validation.Reuse

/-- The constant predictor fitted to one binary outcome reproduces that outcome. -/
def error (prediction outcome : Bool) : Nat := if prediction == outcome then 0 else 1

theorem training_error_zero (y : Bool) : error y y = 0 := by
  cases y <;> decide

/-- Each of the four ordered pairs is equally likely only under independent fair draws. -/
theorem independent_fair_error_count :
    error false false + error false true + error true false + error true true = 2 := by
  decide

/-- For binary outcomes, squared error and zero-one error coincide. -/
def squaredError (prediction outcome : Bool) : Nat :=
  let p := if prediction then 1 else 0
  let y := if outcome then 1 else 0
  (p - y) ^ 2 + (y - p) ^ 2

theorem binary_squared_error (p y : Bool) : squaredError p y = error p y := by
  cases p <;> cases y <;> decide

end Pollenomics.Validation.Reuse
