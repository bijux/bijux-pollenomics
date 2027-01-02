import Pollenomics.Statistics.FiniteSensitivity

open Pollenomics.FiniteSensitivity

example : -boundSum [⟨-1, 2⟩, ⟨3, 3⟩] ≤ changeSum [⟨-1, 2⟩, ⟨3, 3⟩] ∧
    changeSum [⟨-1, 2⟩, ⟨3, 3⟩] ≤ boundSum [⟨-1, 2⟩, ⟨3, 3⟩] := by
  apply finite_change_bound
  simp [admitted]

#print axioms Pollenomics.FiniteSensitivity.finite_change_bound
