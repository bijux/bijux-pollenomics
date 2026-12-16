import Pollenomics.Time.SeadJointCreditConservation

open Pollenomics.SeadJointCreditConservation

example : impossibleCheck [(0, 1, 1), (1, 1, 1)] [(1, 1)] 10 [5, 5] [7, 7] = true := by decide
example : impossibleCheck [(0, 1, 1), (1, 1, 1)] [(1, 1)] 10 [5, 5] [7, 3] = false := by decide
example : impossibleCheck [(0, 1, 1), (1, 1, 1)] [(1, 1)] 10 [5, 5] [7] = false := by decide

#print axioms Pollenomics.SeadJointCreditConservation.impossibleCheck_sound
