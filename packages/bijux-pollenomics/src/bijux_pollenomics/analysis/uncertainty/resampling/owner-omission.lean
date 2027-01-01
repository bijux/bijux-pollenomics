import Std

-- Appending any admissible non-owner label multiplies the word count by m - 1.
theorem omission_recurrence (m n : Nat) : (m - 1) ^ (n + 1) = (m - 1) ^ n * (m - 1) := by
  simp [Nat.pow_succ]

example : 5 ^ 6 = 15625 := by decide
example : 6 ^ 6 = 46656 := by decide
