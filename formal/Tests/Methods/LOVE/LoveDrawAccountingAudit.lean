import Pollenomics.Methods.LOVE.DrawAccounting

open Pollenomics

example (statuses : List Nat) (supported : Bool) (attempted valid zero_count nonfinite failed : Nat)
    (accepted : loveDrawAccountingCheck statuses supported attempted valid zero_count nonfinite failed = true) :
    (supported = true ∧ statuses.all (fun s => s == 0 || s == 1) = true ∧
      attempted = statuses.length ∧ valid = statuses.count 0 ∧ zero_count = statuses.count 1 ∧
      0 < valid ∧ nonfinite = 0 ∧ failed = zero_count ∧ attempted = valid + failed) ∨
    (supported = false ∧ statuses.all (fun s => s == 2) = true ∧
      attempted = 0 ∧ valid = 0 ∧ zero_count = 0 ∧ nonfinite = 0 ∧ failed = 0) := by
  exact loveDrawAccountingCheck_sound statuses supported attempted valid zero_count nonfinite failed accepted

example : loveDrawAccountingCheck [0,1,1] true 3 1 2 0 2 = true := by decide
example : loveDrawAccountingCheck [2,2,2] false 0 0 0 0 0 = true := by decide
example : loveDrawAccountingCheck [0,1,1] true 3 2 1 0 1 = false := by decide
example : loveDrawAccountingCheck [0,3] true 2 1 0 1 1 = false := by decide
example : loveDrawAccountingCheck [1,1] true 2 0 2 0 2 = false := by decide
example : LoveDrawAccountingValid [] false 0 0 (zero := 0) 0 0 := by
  exact loveDrawAccountingCheck_sound [] false 0 0 (zero := 0) 0 0 (by decide)

#print axioms Pollenomics.loveDrawAccountingCheck_sound
