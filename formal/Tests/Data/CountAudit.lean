import Pollenomics.Data.Count

open Pollenomics

example (source observed : List Nat) (total : Nat)
    (accepted : countCheck source observed total = true) :
    source = observed ∧ source.sum = total ∧ observed.sum = total := by
  exact countCheck_sound source observed total accepted

example : countCheck [9007199254740994, 1] [9007199254740994, 1]
    9007199254740995 = true := by decide
example : countCheck [2, 1] [2, 2] 3 = false := by decide
example : countCheck [2, 1] [2, 1] 4 = false := by decide

#print axioms Pollenomics.countCheck_sound
