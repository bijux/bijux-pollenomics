import Pollenomics.Time.SeadCommonSupport

open Pollenomics.SeadCommonSupport

example : common [(0, 2)] [[(2, 4)], [(1, 2), (7, 8)]] = [(2, 2)] := by decide
example : common [(0, 1)] [[(1, 2)], [(0, 0), (2, 2)]] = [] := by decide

#print axioms Pollenomics.SeadCommonSupport.common_support
