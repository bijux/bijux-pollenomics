import Pollenomics.Time.SeadGroupedCredit
open Pollenomics.SeadGroupedCredit

example : groupedCount 2 [(2, (1, 3)), (1, (2, 4))] = 3 := by decide
example : groupedCount 4 [(2, (1, 3)), (1, (2, 4))] = 1 := by decide
example : groupedCount 5 [(2, (1, 3)), (1, (2, 4))] = 0 := by decide

#print axioms Pollenomics.SeadGroupedCredit.groupedCheck_sound
