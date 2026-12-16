import Pollenomics.Time.SeadJointCredit

open Pollenomics.SeadJointCredit

example : jointCheck [(0, 1, 1), (1, 1, 1)] [(1, 1)] 10 [5, 5] [[7, 3]] [7, 3] = true := by decide
example : jointCheck [(0, 1, 1), (1, 1, 1)] [(1, 1)] 10 [5, 5] [[7, 7]] [7, 7] = false := by decide
example : jointCheck [(0, 1, 2), (1, 1, 1)] [(1, 2)] 2 [3, 1] [[1, 1], [1, 1]] [2, 2] = false := by decide

#print axioms Pollenomics.SeadJointCredit.jointCheck_sound
