import Pollenomics.Data.HydeTrajectories

open Pollenomics.HydeTrajectories

def equalRows : List (Row Int) := [⟨[1, 1, 1]⟩, ⟨[1, 1, 1]⟩, ⟨[1, 1, 1]⟩]
def switchedRows : List (Row Int) := [⟨[0, 2, 0]⟩, ⟨[10, 5, 10]⟩]
example : (solve [0, 1, 2] equalRows 0 2).score = 0 := by decide
example : (solve [0, 1, 2] switchedRows 0 1).score = 1 := by decide
example : traceSwitches [0, 1, 1, 2] = 2 := by decide
#print axioms Pollenomics.HydeTrajectories.solve_correct
