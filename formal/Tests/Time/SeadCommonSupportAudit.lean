import Pollenomics.Time.SeadCommonSupport

open Pollenomics.SeadCommonSupport

example : intersectionCheck [(1, 2), (5, 7)] [(2, 5)] [(2, 2), (5, 5)] = true := by decide
example : intersectionCheck [(1, 2), (5, 7)] [(2, 5)] [(2, 5)] = false := by decide
example : intersectionCheck [(1, 2)] [(3, 4)] [] = true := by decide

#print axioms Pollenomics.SeadCommonSupport.intersectionCheck_sound
