import Pollenomics.Methods.REVEALS.TwoTaxonRelabel

open Pollenomics.TwoTaxonRelabel

example : first [.youngerUp, .olderDown, .olderDown] = 1 := by decide
example : second [.youngerUp, .olderDown, .olderDown] = -2 := by decide
example : ([Edit.youngerUp, .olderDown, .olderDown]).length = 3 := by decide

#print axioms Pollenomics.TwoTaxonRelabel.no_shorter_sequence
