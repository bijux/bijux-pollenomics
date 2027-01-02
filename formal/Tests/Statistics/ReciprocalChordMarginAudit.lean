import Pollenomics.Statistics.FiniteSensitivity

example : 0 ≤ (3 : Int) * (4 - 3) := by
  exact Pollenomics.FiniteSensitivity.reciprocal_chord_margin 4 3 (by decide) (by decide)

#print axioms Pollenomics.FiniteSensitivity.reciprocal_chord_margin
