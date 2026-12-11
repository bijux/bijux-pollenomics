import Pollenomics.Methods.REVEALS.SharedPPEDirection

open Pollenomics

example : (3 * 5) * (6 * 5 + 2 * 7) < (6 * 5) * (3 * 5 + 2 * 7) := by
  exact (sharedPPEDirection 3 2 6 2 7 5 (by decide) (by decide)).2 (by decide)
example : ¬ ((3 * 5) * (3 * 5 + 2 * 7) < (3 * 5) * (3 * 5 + 2 * 7)) := by
  intro h
  have impossible := (sharedPPEDirection 3 2 3 2 7 5 (by decide) (by decide)).1 h
  omega
example : (0 * 5) * (1 * 5 + 2 * 7) < (1 * 5) * (0 * 5 + 2 * 7) := by
  exact (sharedPPEDirection 0 2 1 2 7 5 (by decide) (by decide)).2 (by decide)

#print axioms Pollenomics.sharedPPEDirection
