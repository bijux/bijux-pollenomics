import Pollenomics.Data.Binary64

open Pollenomics.Binary64

set_option exponentiation.threshold 2048

example : check 0 0 1 = true := by decide
example : check (2 ^ 63) 0 1 = true := by decide
example : check (1023 * 2 ^ 52) 1 1 = true := by decide
example : check (2 ^ 63 + 1023 * 2 ^ 52) (-1) 1 = true := by decide
example : check (2047 * 2 ^ 52) 0 1 = false := by decide
example : check (2047 * 2 ^ 52 + 1) 0 1 = false := by decide
example : check (2 ^ 64) 0 1 = false := by decide
example : check (1023 * 2 ^ 52) 2 1 = false := by decide
example : check 1 1 (2 ^ 1074) = true := by decide

#print axioms Pollenomics.Binary64.check_sound
