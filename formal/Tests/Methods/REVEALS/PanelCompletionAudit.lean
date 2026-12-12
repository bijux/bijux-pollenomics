import Pollenomics.Methods.REVEALS.PanelCompletion

open Pollenomics

example : 4 * (4 + 1) < 4 * (4 + 3) :=
  selectedShare_decreases_with_omitted_weight 4 1 3 (by decide) (by decide)
example : ¬ (4 * (4 + 3) < 4 * (4 + 1)) := by decide

#print axioms Pollenomics.selectedShare_decreases_with_omitted_weight
