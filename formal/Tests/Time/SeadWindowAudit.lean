import Pollenomics.Time.SeadWindow

open Pollenomics.SeadWindow

example : check [(82, 83), (105, 107)] 84 104 [] = true := by decide
example : check [(82, 83), (105, 107)] 83 105 [(83, 83), (105, 105)] = true := by decide
example : check [(82, 83), (105, 107)] 83 105 [(83, 105)] = false := by decide
example : check [(82, 83), (105, 107)] (-58) (-57) [] = true := by decide
example : check [(82, 83)] 105 83 [] = false := by decide
example : check [(83, 82)] 0 100 [] = false := by decide
example : check [] (-58) (-57) [] = true := by decide

#print axioms Pollenomics.SeadWindow.check_sound
